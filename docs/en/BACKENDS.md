[中文](../BACKENDS.md) | English

[← Back to the README](../../README.en.md)

# Models and services

The registry is the capability source of truth. A listed interface is not a promise that every remote model or local device was tested. Install only the models needed for the selected workflow.

## ASR, VAD and alignment

| Backend | Language / notes |
|---|---|
| anime-whisper | Japanese; recommended default. Fine-tuned on anime and game voices; cut with the ASMR VAD and timestamped by Qwen3 ForcedAligner. Model download installs all three |
| Parakeet via CrispASR | Japanese; lightweight, part of the Recommended tier and the default while anime-whisper is not installed. CTC 1.1B GAL quality baseline, 0.6B TDT/CTC lower-resource alternative |
| Qwen3-ASR | Japanese/English/Chinese; experimental. Alibaba model plus a community Japanese fine-tune; model download installs both, the aligner and the ASMR VAD |
| Kotoba-Whisper | Japanese; Model download prepares v2.2 only |
| Faster-Whisper | Japanese/English/Chinese with a suitable multilingual model; Model download prepares large-v2 |
| Cohere Transcribe 2.0 | Japanese/English/Chinese; fast and robust to noise, with its own timestamps and environment |
| MOSS-Transcribe-Diarize 0.9B | Japanese/English/Chinese with speaker labels; see [below](#moss-transcribe-diarize) |
| Generic ASR API | OpenAI-compatible `/v1/audio/transcriptions`; uploads audio |

Parakeet uses its own executable/models, not the main Torch runtime. Its chunk size defaults to 120 s and idle timeout to 600 s. Punctuation restoration is disabled by default. Kotoba defaults to 30 s chunks. Faster-Whisper generally uses float16/int8_float16 on GPU or int8 on CPU; device support depends on the installed runtime.

anime-whisper (`litagin/anime-whisper`, MIT) is the recommended recognizer for new projects. Japanese audio is cut by the ASMR VAD (neighbouring pieces are merged up to 8 s, longer ones are split at the quietest point), recognized piece by piece, and timestamped per character by Qwen3 ForcedAligner; a piece that cannot be aligned keeps its whole-piece span. Installing it adds the `asr-kotoba-whisper`, `asr-forced-aligner` and `asr-asmr-vad` dependency groups and downloads the pinned anime-whisper, aligner and VAD. All three have ModelScope packs, so there is no need to switch the download source. You can also put a pack built with `scripts/create-model-packs.py anime-whisper` into `model-packs`. The experimental Qwen3-ASR backend installs the same way and skips the fine-tune's roughly 8 GB of optimizer state.

**When it is not installed:** for a user who never saved settings, new projects use Parakeet until anime-whisper is complete. Saved settings and projects that name `parakeet_nemo` are never changed. Selecting anime-whisper by hand without installing it fails with a message pointing to **Settings → Models**; nothing is downloaded in the background.

Other registered Whisper weights such as large-v3 are not included automatically. Use the model's expected local snapshot layout and verify completeness before selecting it; a model ID alone is not an installation.

VAD and alignment are independent. Default VAD is off. Backend VAD is available only for compatible recognizers. The Japanese ASMR ONNX VAD needs its own model/runtime and does not modify the original recording. Qwen3 ForcedAligner locates recognized text and cannot establish text correctness.

Multi-model review operates on common audio clips and is **experimental, potentially worse than one model**. It does not call a translation LLM. [Review guide](USER_GUIDE.md#15-multi-model-review).

![Model management](../../assets/screenshots/en/models.png)

## Local TTS

IndexTTS2 and IndexTTS-2.5 have independent environments and checkpoints. Download them under **Settings → Models**, then choose one on the **Dubbing** step of a work. IndexTTS-2.5 is a separate opt-in download. Neither is installed into the main ASR venv.

Both expose speaker/emotion reference choices. IndexTTS-2.5 adds duration factor, language, normalization, BF16, sampling and emotion controls. CPU is supported by the integration but often very slow. Optional CUDA kernels/DeepSpeed/compilation must match the isolated environment; leave them off initially.

Check upstream model licenses; application MIT licensing does not relicense the weights or generated voice rights.

## TTS services

| Interface | Required server contract |
|---|---|
| IndexTTS2 API | `/v1/tts` multipart with reference audio; server owns model/runtime |
| Generic TTS API | OpenAI-compatible `/audio/speech`, text/model/voice; no reference cloning |
| Edge TTS | Online service via edge-tts; no API key, no cloning |
| MiMo | `mimo-v2.5-tts`, `-voiceclone` or `-voicedesign`; reference/voice/style depend on model |
| MiniMax | Text-to-audio API; account voice ID, speed, volume, pitch and optional emotion |
| GPT-SoVITS | Official `api_v2.py`; reference transcript plus a path accessible to the server |
| CosyVoice | Official FastAPI runtime; zero-shot audio+text or cross-lingual audio |
| Fish | Compatible `/v1/tts`; encoded reference audio and transcript |

Default local endpoints are examples, not automatically deployed servers. Remote servers cannot read arbitrary client-local paths. Check API key, region, endpoint version and model ID together.

HTTP concurrency defaults to 2 and is bounded. Responses are validated as audio before replacing caches. Output URL retrieval does not forward credentials and rejects redirects; current response ceiling is 256 MiB. Provider-specific JSON must not replace protected fields.

## Translation

LLMs: DeepSeek, Bailian, Doubao/Ark, SenseNova, OpenAI, Claude, Gemini and OpenAI-compatible. They preserve IDs through structured output and can assist untimed-script matching. Machine-translation APIs—DeepL, Google Basic v2 and Azure Translator—translate text but do not implement that matching contract.

Built-in endpoints/model names are presets; use IDs available to your account. Bailian region and key must agree with its endpoint. Doubao may use a deployment endpoint ID. SenseNova uses its compatibility gateway. Extra JSON can configure provider-specific inference controls without replacing model/messages/stream.

### Offline translation

Download a model from the **Translation** group under **Settings → Models**, then choose **Offline translation (on this computer)** as the translation service under **Settings → General** or on the **Translation** step of a work. There is no key to enter and no Ollama to install.

| Model | Download | Video memory | Notes |
|---|---|---|---|
| Index-Translate 9B | 5.8 GB | 7 GB | Open translation model from Bilibili, for Japanese, English and Chinese |

It is built in because it skipped and mistranslated the fewest lines when several models were compared blind on real lines from voice works. Larger models of around 30 billion parameters were too slow to use on a computer with 12 GB of video memory. On an RTX 5070 Ti laptop GPU (12 GB) it takes about half a second per line.

The app starts the model for a translation and stops it afterwards, so the video memory is free for dubbing. If there isn't enough video memory, part of the model goes into main memory; that works but is much slower, so close games first. NVIDIA, AMD and Intel GPUs all work. Without one it runs on the processor, which is very slow.

The text never leaves this computer. Shortening, revising and matching a script all work. The result is slightly behind DeepSeek overall: names, lyrics and wordplay are wrong more often and deserve a second look.

**Your own model**: if you already run Ollama, LM Studio or vLLM, choose the OpenAI-compatible service and enter its address and model name. For an address on this computer the app turns off the model's thinking, which would otherwise make every batch take far longer.

## Separation and RTF

Local audio-separator plus Replicate/custom HTTP adapters are optional and power the fully dubbed mix. Download/upload is explicit. RTF is local mix-time stereo processing, not another cloud service. [Parameters, contracts and limitations](USER_GUIDE.md#13-mixing-and-spatial-following).

A work's parameters save by themselves; the defaults for new works are separate. Keys are under **Settings → Online services**. [All fields](PARAMETERS.md) · [Configuration](USER_GUIDE.md#16-settings-and-storage).

## MOSS-Transcribe-Diarize

MOSS transcribes Japanese, English and Chinese and labels the speakers. Download it under **Settings → Models**, then choose it on the **Recognition** step. Its parameters are under **More → All parameters → MOSS parameters**; the [parameter reference](PARAMETERS.md) has their meanings and defaults.

- **Chunks and memory**: 300 seconds per chunk by default, tested with 12 GB of video memory. If memory runs out, use 120 or 60 seconds. Longer chunks keep more speaker context and need more memory.
- **Speakers**: the **Speaker** column shows labels such as `c0001:S01`. `c0001` is the chunk, and `S01` in different chunks is not necessarily the same person. Each speaker can have their own reference voice in the dub.
- **Times**: MOSS gives one time span per segment and ignores **Pause that ends a line** and **Longest line**. Split long lines in the table, or align them separately.
- **Names it gets wrong**: put character names that really occur in the audio into `asr_moss_hotwords`.
- **Attention**: SDPA by default. Flash Attention 2 needs a compatible `flash-attn` that you install yourself.
- **Long works**: the total timeout is 7200 seconds and can be raised to 86400.

It runs in its own Transformers 5 environment (`.asmr-dubber/runtimes/moss-transcribe-diarize`) and doesn't affect other models. The weights are pinned and every file is checked by SHA-256. It has been tested on Windows with a 12 GB NVIDIA GPU. Accuracy on Japanese whispers, Linux and CPU have not been tested, so it is not the default.
