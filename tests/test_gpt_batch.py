"""Batched speech-token decoding for the IndexTTS workers, with a numpy stand-in for torch."""

from __future__ import annotations

import sys
from contextlib import nullcontext
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import numpy as np
import pytest

from asmr_dubber import gpt_batch
from asmr_dubber.gpt_batch import GptBatcher, batch_windows

STOP = 99
START = 98


class _Tensor(np.ndarray):
    device = SimpleNamespace(type="cpu")

    def unsqueeze(self, axis: int) -> Any:
        return np.expand_dims(self, axis).view(_Tensor)

    def nonzero(self) -> Any:
        return np.argwhere(np.asarray(self))


def _tensor(values: Any) -> Any:
    return np.asarray(values).view(_Tensor)


def _pad(tensor: Any, amounts: tuple[int, ...], value: int = 0) -> Any:
    widths = [(0, 0)] * tensor.ndim
    for axis in range(len(amounts) // 2):
        widths[-1 - axis] = (amounts[2 * axis], amounts[2 * axis + 1])
    return np.pad(tensor, widths, constant_values=value).view(_Tensor)


@pytest.fixture(autouse=True)
def fake_torch(monkeypatch: pytest.MonkeyPatch) -> None:
    torch = ModuleType("torch")
    functional = ModuleType("torch.nn.functional")
    vars(functional)["pad"] = _pad
    vars(torch).update(
        cat=lambda items, dim=0: np.concatenate(items, axis=dim).view(_Tensor),
        no_grad=nullcontext,
        amp=SimpleNamespace(autocast=lambda *a, **k: nullcontext()),
        OutOfMemoryError=type("OutOfMemoryError", (RuntimeError,), {}),
        cuda=SimpleNamespace(empty_cache=lambda: None),
    )
    monkeypatch.setattr(gpt_batch, "steady_cache", lambda tokens: None)
    monkeypatch.setitem(sys.modules, "torch", torch)
    monkeypatch.setitem(sys.modules, "torch.nn", ModuleType("torch.nn"))
    monkeypatch.setitem(sys.modules, "torch.nn.functional", functional)


class _Loop:
    """Speaks each character as one code; the prompt embedding carries the characters."""

    def __init__(self, capacity: int = 99) -> None:
        self.calls: list[int] = []
        self.capacity = capacity
        self.cached_mel_emb: Any = None

    def store_mel_emb(self, value: Any) -> None:
        self.cached_mel_emb = value

    def generate(self, inputs: Any, **options: Any) -> Any:
        rows = len(inputs)
        if rows > self.capacity:
            raise sys.modules["torch"].OutOfMemoryError  # type: ignore[attr-defined]
        self.calls.append(rows)
        assert options["attention_mask"].shape == inputs.shape
        assert self.cached_mel_emb.shape[1] == inputs.shape[1] - 1
        lines = [
            [int(v) for v, m in zip(row[:, 0], mask, strict=False) if m]
            for row, mask in zip(self.cached_mel_emb, options["attention_mask"], strict=True)
        ]
        longest = max(len(line) for line in lines) + 1
        codes = [line + [STOP] * (longest - len(line)) for line in lines]
        return np.concatenate([inputs, _tensor(codes)], axis=1).view(_Tensor)


class _Model:
    def __init__(self, capacity: int = 99) -> None:
        self.loop = _Loop(capacity)
        self.gpt = SimpleNamespace(inference_model=self.loop, accel_engine=None)
        self.cache_spk_cond: Any = None
        self.cache_s2mel_style = self.cache_s2mel_prompt = self.cache_mel = None
        self.cache_spk_audio_prompt: str | None = None
        self.cache_emo_cond: Any = None
        self.cache_emo_audio_prompt: str | None = None
        self.voices_computed: list[str] = []

    def infer(self, kwargs: dict[str, Any]) -> list[int]:
        voice = kwargs["spk_audio_prompt"]
        if self.cache_spk_audio_prompt != voice:
            self.voices_computed.append(voice)
            self.cache_spk_audio_prompt = self.cache_emo_audio_prompt = voice
            self.cache_spk_cond = self.cache_emo_cond = f"features of {voice}"
        line = [ord(c) - ord("a") + 1 for c in kwargs["text"]]
        self.loop.store_mel_emb(_tensor([[[v] for v in line]]))
        inputs = _tensor([[1] * len(line) + [START]])
        output = self.loop.generate(
            inputs,
            attention_mask=_tensor([[1] * inputs.shape[1]]),
            max_length=inputs.shape[1] + 1500,
            eos_token_id=STOP,
            num_beams=3,
        )[0, inputs.shape[1] :]
        return [int(v) for v in output if v != STOP]


def _kwargs(text: str, voice: Path, **extra: Any) -> dict[str, Any]:
    sampling = dict(do_sample=True, top_p=0.8, top_k=30, temperature=0.8, length_penalty=0.0)
    sampling.update(num_beams=3, repetition_penalty=10.0, max_mel_tokens=1500)
    return {
        "text": text,
        "spk_audio_prompt": str(voice),
        "emo_audio_prompt": None,
        "emo_vector": None,
        "use_random": False,
        **sampling,
        **extra,
    }


def _speak(model: _Model, batcher: GptBatcher, lines: list[dict[str, Any]]) -> dict[int, list[int]]:
    spoken = {}
    for group in batcher.plan(lines):
        batcher.prefetch(
            [(str(i), lines[i]) for i in group],
            infer=model.infer,
            seed=lambda _: None,
            seed_text="",
        )
        for index in group:
            batcher.use_voice(lines[index])
            batcher.select(str(index))
            spoken[index] = model.infer(lines[index])
    return spoken


@pytest.fixture
def voices(tmp_path: Path) -> list[Path]:
    paths = [tmp_path / "normal.wav", tmp_path / "whisper.wav"]
    for path in paths:
        path.write_bytes(path.name.encode())
    return paths


def test_lines_are_decoded_together_with_the_same_result(voices: list[Path]) -> None:
    texts = ["abc", "hello", "a", "sleepwell", "ok", "goodnight"]
    lines = [_kwargs(text, voices[i % 2]) for i, text in enumerate(texts)]
    plain = _Model()
    expected = {i: plain.infer(line) for i, line in enumerate(lines)}

    model = _Model()
    assert _speak(model, GptBatcher(model), lines) == expected
    assert model.loop.calls == [6]
    # Alternating reference voices are analysed once each.
    assert sorted(model.voices_computed) == sorted(str(path) for path in voices)


def test_running_out_of_memory_falls_back_to_smaller_groups(voices: list[Path]) -> None:
    lines = [_kwargs("x" * n, voices[0]) for n in range(1, 9)]
    model = _Model(capacity=3)
    batcher = GptBatcher(model)
    assert [len(v) for _, v in sorted(_speak(model, batcher, lines).items())] == list(range(1, 9))
    assert batcher.max_lines == 2
    assert max(model.loop.calls) == 2


def test_unsuitable_lines_are_generated_on_their_own(voices: list[Path]) -> None:
    lines = [_kwargs("abc", voices[0], use_random=True), _kwargs("de", voices[0])]
    model = _Model()
    assert _speak(model, GptBatcher(model), lines) == {0: [1, 2, 3], 1: [4, 5]}
    assert model.loop.calls == [1, 1]

    accelerated = _Model()
    accelerated.gpt.accel_engine = object()
    batcher = GptBatcher(accelerated)
    assert not batcher.available
    assert batcher.plan(lines) == [[0], [1]]


def test_groups_share_sampling_settings_and_stay_near_script_order() -> None:
    costs = [30, 2, 28, 3] + [5] * 60
    keys = ["a", "a", "b", "a"] + ["a"] * 60
    groups = list(batch_windows(costs, keys, 8))
    assert sorted(i for group in groups for i in group) == list(range(64))
    assert all(len({keys[i] for i in group}) == 1 for group in groups)
    assert max(max(group) for group in groups[:3]) < 48
    assert list(batch_windows([5, 1, 3], ["a"] * 3, 1)) == [[0], [1], [2]]
