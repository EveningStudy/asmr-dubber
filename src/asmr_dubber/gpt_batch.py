"""Decode the speech tokens of several lines at once inside an IndexTTS worker.

IndexTTS spends most of its time in a one-token-at-a-time GPT loop whose cost hardly depends
on how many lines it carries. ``infer`` is first run up to that loop for each line of a group,
the loop then runs once for the whole group, and ``infer`` finally finishes every line with its
precomputed tokens. Nothing else in the model is touched, so IndexTTS2 and IndexTTS-2.5 share
this code. The workers load it by path, so it may only use what their runtimes provide.
"""

from __future__ import annotations

import hashlib
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, NamedTuple

# Speech tokens per second of audio, and a generous guess of spoken seconds per character.
_CODES_PER_SECOND = 50
_SECONDS_PER_CHARACTER = 0.25
_MAX_LINES = 8
_WINDOW_LINES = 48
_KEPT_VOICES = 24
_CACHE_BLOCK = 256
_SAMPLING_KEYS = (
    "do_sample",
    "top_p",
    "top_k",
    "temperature",
    "length_penalty",
    "num_beams",
    "repetition_penalty",
    "max_mel_tokens",
)
_VOICE_FIELDS = ("cache_spk_cond", "cache_s2mel_style", "cache_s2mel_prompt", "cache_mel")


class _Prompt(NamedTuple):
    """One line, ready for the GPT loop."""

    line_id: str
    characters: int
    inputs: Any
    embeds: Any
    options: dict[str, Any]

    @property
    def expected_codes(self) -> int:
        return int(self.characters * _SECONDS_PER_CHARACTER * _CODES_PER_SECOND) + 60


class _Captured(Exception):
    def __init__(self, inputs: Any, options: dict[str, Any]) -> None:
        super().__init__("captured")
        self.inputs = inputs
        self.options = options


def _file_key(path: str) -> tuple[str, int, int]:
    stat = Path(path).stat()
    return path, stat.st_mtime_ns, stat.st_size


def steady_cache(tokens: int) -> Any:
    """Attention cache that starts with room for ``tokens`` and is updated in place.

    The stock cache reallocates every layer for each token, which is slow and leaves video
    memory so fragmented that a group of lines can take several times what it needs.
    """
    import torch
    from transformers.cache_utils import DynamicCache

    class SteadyCache(DynamicCache):
        def __init__(self) -> None:
            super().__init__()
            self.blocks: list[Any] = []  # per layer: [key/value, line, head, token, width]
            self.used: list[int] = []
            self.spare: Any = None

        def __len__(self) -> int:
            return len(self.blocks)

        def update(self, key: Any, value: Any, layer_idx: int, cache_kwargs: Any = None) -> Any:
            if layer_idx == len(self.blocks):
                self.blocks.append(key.new_empty((2, *key.shape[:2], 0, key.shape[-1])))
                self.used.append(0)
            block, start = self.blocks[layer_idx], self.used[layer_idx]
            end = start + key.shape[-2]
            if end > block.shape[3]:
                size = (max(tokens, end) // _CACHE_BLOCK + 1) * _CACHE_BLOCK
                grown = block.new_empty((*block.shape[:3], size, block.shape[4]))
                grown[:, :, :, :start] = block[:, :, :, :start]
                self.blocks[layer_idx] = block = grown
            block[0, :, :, start:end] = key
            block[1, :, :, start:end] = value
            self.used[layer_idx] = end
            return block[0, :, :, :end], block[1, :, :, :end]

        def get_seq_length(self, layer_idx: int | None = 0) -> int:
            return self.used[layer_idx or 0] if self.used else 0

        def reorder_cache(self, beam_idx: Any) -> None:
            if torch.equal(beam_idx, torch.arange(len(beam_idx), device=beam_idx.device)):
                return
            for index, (block, used) in enumerate(zip(self.blocks, self.used, strict=True)):
                if self.spare is None or self.spare.shape != block.shape:
                    self.spare = torch.empty_like(block)
                self.spare[:, :, :, :used] = block[:, :, :, :used].index_select(1, beam_idx)
                self.blocks[index], self.spare = self.spare, block

    return SteadyCache()


def batch_windows(costs: list[int], keys: list[Any], limit: int) -> Iterator[list[int]]:
    """Group line indexes: same sampling settings, similar length, roughly in script order."""
    if limit < 2:
        yield from ([index] for index in range(len(costs)))
        return
    for start in range(0, len(costs), _WINDOW_LINES):
        by_key: dict[Any, list[int]] = {}
        for index in range(start, min(len(costs), start + _WINDOW_LINES)):
            by_key.setdefault(keys[index], []).append(index)
        for members in by_key.values():
            members.sort(key=lambda index: (costs[index], index))
            for offset in range(0, len(members), limit):
                yield members[offset : offset + limit]


class GptBatcher:
    def __init__(self, model: Any, *, max_lines: int = _MAX_LINES) -> None:
        self.model = model
        self.max_lines = max(1, max_lines)
        self._collecting = False
        self._current: tuple[int, Any] | None = None
        self._ready: dict[str, tuple[int, Any]] = {}
        self._voices: dict[tuple[str, int, int], tuple[Any, ...]] = {}
        self._emotions: dict[tuple[str, int, int], Any] = {}
        loop: Any = getattr(model.gpt, "inference_model", None)
        self._loop: Any = loop
        # The optional acceleration engine has its own loop and never calls ``generate``.
        self.available = False
        if loop is not None and getattr(model.gpt, "accel_engine", None) is None:
            self.available = True
            self._generate = loop.generate
            loop.generate = self._generate_or_reuse
            # The wrapper class predates cache objects, but the GPT inside it takes them.
            loop._supports_cache_class = True

    def _generate_or_reuse(self, inputs: Any, **options: Any) -> Any:
        import torch

        if self._collecting:
            raise _Captured(inputs, options)
        current, self._current = self._current, None
        if current is not None and current[0] == inputs.shape[1]:
            return torch.cat([inputs, current[1].unsqueeze(0)], dim=1)
        return self._generate(inputs, **options)

    # Voice features -----------------------------------------------------------------

    def use_voice(self, kwargs: dict[str, Any]) -> None:
        """Put already computed reference features back, so alternating voices stay cheap."""
        model = self.model
        voice = kwargs["spk_audio_prompt"]
        emotion = kwargs.get("emo_audio_prompt")
        if kwargs.get("emo_vector") is not None or not emotion:
            emotion = voice
        saved = self._voices.get(_file_key(voice))
        if saved is not None:
            for name, value in zip(_VOICE_FIELDS, saved, strict=True):
                setattr(model, name, value)
            model.cache_spk_audio_prompt = voice
        saved_emotion = self._emotions.get(_file_key(emotion))
        if saved_emotion is not None:
            model.cache_emo_cond = saved_emotion
            model.cache_emo_audio_prompt = emotion

    def _keep_voice(self) -> None:
        model = self.model
        if model.cache_spk_audio_prompt and model.cache_spk_cond is not None:
            self._voices[_file_key(model.cache_spk_audio_prompt)] = tuple(
                getattr(model, name) for name in _VOICE_FIELDS
            )
        if model.cache_emo_audio_prompt and model.cache_emo_cond is not None:
            self._emotions[_file_key(model.cache_emo_audio_prompt)] = model.cache_emo_cond
        for store in (self._voices, self._emotions):
            while len(store) > _KEPT_VOICES:
                store.pop(next(iter(store)))

    # Batching -----------------------------------------------------------------------

    def plan(self, kwargs_by_task: list[dict[str, Any]]) -> list[list[int]]:
        costs = [len(str(kwargs["text"])) for kwargs in kwargs_by_task]
        keys = [tuple(kwargs[name] for name in _SAMPLING_KEYS) for kwargs in kwargs_by_task]
        return list(batch_windows(costs, keys, self.max_lines if self.available else 1))

    def prefetch(
        self,
        lines: list[tuple[str, dict[str, Any]]],
        *,
        infer: Callable[[dict[str, Any]], Any],
        seed: Callable[[int], None],
        seed_text: str,
    ) -> None:
        """Decode ``lines`` together. Any line left out is simply generated on its own later."""
        self._ready.clear()
        if not self.available or self.max_lines < 2 or len(lines) < 2:
            return
        prompts: list[_Prompt] = []
        self._collecting = True
        try:
            for line_id, kwargs in lines:
                if kwargs["use_random"]:  # its emotion would differ between the two passes
                    continue
                try:
                    self.use_voice(kwargs)
                    infer(kwargs)
                except _Captured as found:
                    prompts.append(
                        _Prompt(
                            line_id,
                            len(str(kwargs["text"])),
                            found.inputs,
                            self._loop.cached_mel_emb,
                            found.options,
                        )
                    )
                    self._keep_voice()
                except Exception as exc:  # reported when the line is generated on its own
                    print(f"INFO: {line_id} not batched: {exc}", file=sys.stderr, flush=True)
        finally:
            self._collecting = False
        seed(int.from_bytes(hashlib.sha256(seed_text.encode("utf-8")).digest()[:4], "big"))
        self._decode_within_memory(prompts)

    def select(self, line_id: str) -> None:
        self._current = self._ready.pop(line_id, None)

    def _decode_within_memory(self, prompts: list[_Prompt]) -> None:
        import torch

        while len(prompts) >= 2:
            size = min(len(prompts), self._lines_that_fit(prompts))
            if size < 2:
                return
            try:
                self._decode(prompts[:size])
            except torch.OutOfMemoryError:
                self.max_lines = max(1, size // 2)
                print(
                    f"INFO: not enough video memory for {size} lines at once; "
                    f"continuing with {self.max_lines}",
                    flush=True,
                )
                torch.cuda.empty_cache()
                if self.max_lines < 2:
                    return
                continue
            prompts = prompts[size:]

    def _lines_that_fit(self, prompts: list[_Prompt]) -> int:
        import torch

        device = prompts[0].inputs.device
        if device.type != "cuda":
            return self.max_lines
        gpt = self.model.gpt
        width = next(gpt.gpt.parameters()).element_size()
        longest = max(p.inputs.shape[1] + p.expected_codes for p in prompts)
        beams = max(int(p.options.get("num_beams", 1)) for p in prompts)
        per_line = 2 * gpt.layers * gpt.model_dim * width * longest * beams
        free = torch.cuda.mem_get_info(device)[0]
        free += torch.cuda.memory_reserved(device) - torch.cuda.memory_allocated(device)
        # Growing the cache briefly needs a second copy; keep room for the acoustic stage too.
        budget = max(0, free - 768 * 1024**2) / 1.5
        return max(1, min(self.max_lines, int(budget // per_line)))

    def _decode(self, prompts: list[_Prompt]) -> None:
        import torch
        from torch.nn.functional import pad

        width = max(p.inputs.shape[1] for p in prompts)
        gaps = [width - p.inputs.shape[1] for p in prompts]
        options = dict(prompts[0].options)
        stop = options["eos_token_id"]
        # A line that rambles on is cut here and generated on its own instead.
        expected = max(p.expected_codes for p in prompts)
        limit = min(options["max_length"] - prompts[0].inputs.shape[1], 3 * expected)
        options["max_length"] = width + limit
        # Same layout as the model's own batching: padding goes to the left and is masked out.
        options["attention_mask"] = torch.cat(
            [
                pad(p.options["attention_mask"], (gap, 0), value=0)
                for p, gap in zip(prompts, gaps, strict=True)
            ]
        )
        inputs = torch.cat(
            [pad(p.inputs, (gap, 0), value=1) for p, gap in zip(prompts, gaps, strict=True)]
        )
        embeds = torch.cat(
            [pad(p.embeds, (0, 0, gap, 0)) for p, gap in zip(prompts, gaps, strict=True)]
        )
        dtype = getattr(self.model, "dtype", None)
        self._loop.store_mel_emb(embeds)
        with (
            torch.no_grad(),
            torch.amp.autocast(inputs.device.type, enabled=dtype is not None, dtype=dtype),
        ):
            output = self._generate(
                inputs, past_key_values=steady_cache(width + expected), **options
            )[:, width:]
        for prompt, codes in zip(prompts, output, strict=True):
            ends = (codes == stop).nonzero()
            if len(ends) and int(ends[0][0]) > 0:
                self._ready[prompt.line_id] = (
                    prompt.inputs.shape[1],
                    codes[: int(ends[0][0]) + 1],
                )


# Shared by both workers -------------------------------------------------------------


def line_seed(task: dict[str, Any]) -> int:
    seed_key = str(task.get("sentence_id") or task["id"])
    identity = int.from_bytes(hashlib.sha256(seed_key.encode("utf-8")).digest()[:4], "big")
    return (int(task.get("seed", 0)) + identity) % (2**32)


def _resolve_emotion(model: Any, kwargs: dict[str, Any]) -> None:
    """Turn emotion text into its vector once, since batching runs ``infer`` twice."""
    if kwargs["emo_vector"] is not None:
        kwargs["emo_vector"] = model.normalize_emo_vec(kwargs["emo_vector"])
    elif kwargs["use_emo_text"]:
        text = kwargs["emo_text"] or kwargs["text"]
        kwargs["emo_vector"] = list(model.qwen_emo.inference(text).values())
        kwargs["use_emo_text"] = False


def batched_order(
    batcher: GptBatcher,
    hook_state: dict[str, Any],
    tasks: list[dict[str, Any]],
    kwargs_by_task: list[dict[str, Any]],
    seed: Callable[[int], None],
) -> Iterator[tuple[int, Exception | None]]:
    """Yield task indexes, decoding each upcoming group of lines together first."""

    def infer(kwargs: dict[str, Any]) -> Any:
        call = {key: value for key, value in kwargs.items() if not key.startswith("_")}
        hook_state["do_sample"] = bool(call.pop("do_sample"))
        return batcher.model.infer(**call)

    for group in batcher.plan(kwargs_by_task):
        problems: dict[int, Exception] = {}
        for index in group:
            try:
                _resolve_emotion(batcher.model, kwargs_by_task[index])
            except Exception as exc:
                problems[index] = exc
        usable = [index for index in group if index not in problems]
        batcher.prefetch(
            [(str(tasks[index]["id"]), kwargs_by_task[index]) for index in usable],
            infer=infer,
            seed=seed,
            seed_text="|".join(f"{tasks[i]['id']}:{line_seed(tasks[i])}" for i in usable),
        )
        for index in group:
            yield index, problems.get(index)
