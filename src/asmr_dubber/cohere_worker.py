"""Standalone worker: runs only inside the Cohere Transcribe 2.0 Transformers 5 environment."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

_BYTE_TOKEN_RE = re.compile(r"^<0x[0-9A-Fa-f]{2}>$")
_REPETITION_LOOP_RE = re.compile(r"(.{1,8}?)\1{10,}")


def report(message: str) -> None:
    print(json.dumps({"progress": message}, ensure_ascii=False), flush=True)


def has_repetition_loop(text: str) -> bool:
    return bool(_REPETITION_LOOP_RE.search(text))


def patch_cjk_byte_split_words(processor) -> None:
    """Group consecutive UTF-8 byte-fallback tokens before CJK forced alignment.

    Upstream CohereAsrV2Processor._split_words converts each token individually,
    turning multi-byte kanji fallback tokens (<0x..>) into U+FFFD so they get
    silently dropped from word timestamps.
    """
    original = processor._split_words

    def _fixed_split_words(text: str, no_space: bool) -> list[str]:
        if not no_space:
            return original(text, no_space)
        raw_tokens = processor.tokenizer.tokenize(text)
        pieces: list[str] = []
        byte_buffer: list[str] = []

        def flush_bytes() -> None:
            if byte_buffer:
                decoded = processor.tokenizer.convert_tokens_to_string(byte_buffer)
                pieces.extend(list(decoded))
                byte_buffer.clear()

        for token in raw_tokens:
            if _BYTE_TOKEN_RE.match(token):
                byte_buffer.append(token)
            else:
                flush_bytes()
                decoded = processor.tokenizer.convert_tokens_to_string([token])
                if decoded:
                    pieces.append(decoded)
        flush_bytes()
        return pieces

    processor._split_words = _fixed_split_words


def _level_whisper_clip(clip, sample_rate: int):
    import numpy as np

    samples = np.asarray(clip, dtype=np.float64)
    if samples.size < max(64, sample_rate // 20):
        return clip
    hop = max(1, sample_rate // 50)
    count = samples.size // hop
    if count < 2:
        return clip
    rms = np.sqrt(np.mean(samples[: count * hop].reshape(count, hop) ** 2, axis=1))
    peak_rms = float(rms.max(initial=0.0))
    if peak_rms <= 1e-6:
        return clip
    active_rms = float(np.sqrt(np.mean(rms[rms >= peak_rms * 0.2] ** 2)))
    target = 10 ** (-20.0 / 20.0)
    if active_rms >= target * 0.8:
        return clip
    gain = min(target / max(active_rms, 1e-6), 12.0)
    return (np.tanh(samples * gain * 1.05) / 1.05).astype(np.float32)


def _align_single_fallback(
    processor,
    texts: list[str],
    alignment_logits,
    attention_mask,
    language: str,
    audio_chunk_index,
) -> list[dict]:
    try:
        return processor.align_word_timestamps(
            texts,
            alignment_logits,
            attention_mask,
            language=language,
            audio_chunk_index=audio_chunk_index,
        )
    except Exception:
        return [{"text": text, "chunks": []} for text in texts]


def run(request: dict) -> dict:
    import numpy as np
    import soundfile as sf
    import soxr
    import torch
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

    settings = request["settings"]
    device = settings["asr_device"]
    if device.startswith("cuda") and not torch.cuda.is_available():
        raise ValueError("Cohere Transcribe 2.0 未检测到 CUDA，请选择 CPU 或修复独立环境。")
    precision = settings.get("asr_cohere_dtype", "auto")
    if precision == "auto":
        precision = (
            "bfloat16"
            if device.startswith("cuda") and torch.cuda.is_bf16_supported()
            else "float16"
            if device.startswith("cuda")
            else "float32"
        )
    dtype = getattr(torch, precision)
    if device == "cpu" and dtype != torch.float32:
        raise ValueError("Cohere Transcribe 2.0 CPU 推理请使用 auto 或 float32 精度。")

    report(f"Cohere Transcribe 2.0 加载模型（{device}, {precision}）")
    processor = AutoProcessor.from_pretrained(request["model"], local_files_only=True)
    patch_cjk_byte_split_words(processor)
    model = (
        AutoModelForSpeechSeq2Seq.from_pretrained(
            request["model"],
            local_files_only=True,
            dtype=dtype,
            use_kernels=False,
        )
        .to(device)
        .eval()
    )

    language = request["language"]
    transcript_mode = settings.get("asr_cohere_transcript_mode", "verbatim")
    batch_size = max(1, int(settings.get("asr_batch_size", 1))) * 2
    if device.startswith("cuda"):
        try:
            free_bytes, _ = torch.cuda.mem_get_info()
            if free_bytes < 2.5 * 1024**3:
                batch_size = 1
            elif free_bytes < 5.0 * 1024**3:
                batch_size = min(batch_size, 2)
        except Exception:
            pass
    elif device == "cpu":
        batch_size = 1

    clips_meta = request["clips"]
    audio_path = request["audio"]
    source_rate = int(request["sample_rate"])
    results: list[dict] = []

    with sf.SoundFile(audio_path) as audio_file:
        total = len(clips_meta)
        for batch_start in range(0, total, batch_size):
            batch_items = clips_meta[batch_start : batch_start + batch_size]
            done = min(batch_start + len(batch_items), total)
            report(f"Cohere Transcribe 2.0 识别分块 {done}/{total}")
            waveforms = []
            valid_indices = []
            for offset_idx, meta in enumerate(batch_items):
                start_sample = int(meta["start"])
                end_sample = int(meta["end"])
                if end_sample <= start_sample:
                    continue
                audio_file.seek(start_sample)
                raw = audio_file.read(end_sample - start_sample, dtype="float32", always_2d=True)
                mono = raw.mean(axis=1)
                if not np.any(mono):
                    continue
                if source_rate != 16000:
                    mono = soxr.resample(mono, source_rate, 16000, quality="HQ").astype(np.float32)
                if meta.get("level_whisper", True):
                    mono = _level_whisper_clip(mono, 16000)
                waveforms.append(mono)
                valid_indices.append(offset_idx)

            batch_outputs: dict[int, dict] = {}
            if waveforms:
                max_dur = max(len(w) / 16000.0 for w in waveforms)
                max_new_tokens = max(128, min(512, int(max_dur * 16) + 64))
                inputs = processor.apply_transcription_request(
                    waveforms,
                    language=language,
                    transcript_mode=transcript_mode,
                ).to(device, dtype=dtype)
                with torch.inference_mode():
                    outputs = model.generate(
                        **inputs,
                        return_alignment_logits=True,
                        max_new_tokens=max_new_tokens,
                    )
                seq = outputs.sequences
                chunk_texts = processor.decode(seq, skip_special_tokens=True)
                full_texts = processor.decode(
                    seq,
                    skip_special_tokens=True,
                    audio_chunk_index=inputs["audio_chunk_index"],
                )
                aligned_list = _align_single_fallback(
                    processor,
                    chunk_texts,
                    outputs.alignment_logits,
                    inputs["attention_mask"],
                    language,
                    inputs["audio_chunk_index"],
                )
                prompt_len = inputs["decoder_input_ids"].shape[-1]
                generated_lens = (seq[:, prompt_len:] != processor.tokenizer.pad_token_id).sum(
                    dim=-1
                )

                for local_idx, offset_idx in enumerate(valid_indices):
                    text = (full_texts[local_idx] or "").strip()
                    chunks = aligned_list[local_idx].get("chunks", [])
                    hit_limit = (
                        local_idx < len(generated_lens)
                        and int(generated_lens[local_idx]) >= max_new_tokens - 2
                    )
                    if text and (hit_limit or has_repetition_loop(text)):
                        retry_inputs = processor.apply_transcription_request(
                            waveforms[local_idx],
                            language=language,
                            transcript_mode=transcript_mode,
                        ).to(device, dtype=dtype)
                        with torch.inference_mode():
                            retry_out = model.generate(
                                **retry_inputs,
                                return_alignment_logits=True,
                                max_new_tokens=max_new_tokens,
                                repetition_penalty=1.08,
                                no_repeat_ngram_size=6,
                            )
                        r_chunk_texts = processor.decode(
                            retry_out.sequences, skip_special_tokens=True
                        )
                        text = (
                            processor.decode(
                                retry_out.sequences,
                                skip_special_tokens=True,
                                audio_chunk_index=retry_inputs["audio_chunk_index"],
                            )[0]
                            or ""
                        ).strip()
                        r_aligned = _align_single_fallback(
                            processor,
                            r_chunk_texts,
                            retry_out.alignment_logits,
                            retry_inputs["attention_mask"],
                            language,
                            retry_inputs["audio_chunk_index"],
                        )
                        chunks = r_aligned[0].get("chunks", [])

                    tokens = [
                        {
                            "text": item["text"],
                            "start": float(item["timestamp"][0]),
                            "end": float(item["timestamp"][1]),
                        }
                        for item in chunks
                        if item.get("text") and item.get("timestamp")
                    ]
                    batch_outputs[offset_idx] = {"text": text, "tokens": tokens}

            for offset_idx, meta in enumerate(batch_items):
                entry = batch_outputs.get(offset_idx, {"text": "", "tokens": []})
                results.append(
                    {
                        "index": batch_start + offset_idx,
                        "start": int(meta["start"]),
                        "end": int(meta["end"]),
                        "text": entry["text"],
                        "tokens": entry["tokens"],
                    }
                )

    return {"clips": results, "language": language}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        result = run(json.loads(Path(args.request).read_text(encoding="utf-8")))
        path = Path(args.output)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        temporary.replace(path)
    except Exception as exc:
        print(f"Cohere Transcribe 2.0 {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
