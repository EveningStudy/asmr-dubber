English | [中文](../PARAMETERS.md)

[← Back to the README](../../README.en.md) · [Where to change settings](USER_GUIDE.md#where-to-change-settings)

# Complete parameter reference

Generated from `services/parameters.py`: **259 fields**. Schema defaults differ from saved values. Backend/language choices can set effective models, prompts, devices and voices; see the feature chapters.

Project fields appear in project panels/new defaults; global fields affect future projects/queue entries. Always means no static visibility condition; expand advanced groups. Options can depend on backend. Validation also checks cross-field dependencies, language and JSON contracts.

Paths use `<program>` instead of this checkout. Empty prompts use built-in language templates. Legacy fields are listed for completeness; do not edit migration counters or obsolete review prompts for ordinary operations.

## Separation

| Key / label | Type / scope | Default | Range / options | Display condition |
|---|---|---|---|---|
| `separation_enabled`<br>Vocal separation | boolean<br>project | `false` | — | Always |
| `separation_backend`<br>Method | string<br>project | `local` | local, replicate, http | Always |
| `separation_model`<br>Model | string<br>project | `vocals_mel_band_roformer.ckpt` | — | Always |
| `separation_device`<br>Device | string<br>project | `cuda` | cuda, cpu | Always |
| `separation_chunk_seconds`<br>Outer chunk duration | number<br>project | `30.0` | ≥5; ≤300 | Always |
| `separation_overlap_seconds`<br>Retention edge padding | number<br>project | `1.0` | ≥0; ≤3 | Always |
| `separation_timeout_seconds`<br>Timeout per chunk | number<br>project | `1800.0` | ≥30; ≤14400 | Always |
| `separation_use_autocast`<br>Automatic mixed precision | boolean<br>project | `true` | — | Always |
| `separation_normalization`<br>Separation normalization peak | number<br>project | `1.0` | ≤1; >0 | Always |
| `separation_vocal_stem`<br>Output stem used as vocals | string<br>project | `Vocals` | — | Always |
| `separation_common_params`<br>Common advanced parameters (JSON) | string<br>project | `{"invert_using_spec":false,"use_torch_compile":false,"use_native_fp16":false,"amplification_threshold":0.0}` | — | Always |
| `separation_mdx_params`<br>MDX parameters | string<br>project | `{"hop_length":1024,"segment_size":256,"overlap":0.25,"batch_size":1,"enable_denoise":false}` | — | Always |
| `separation_vr_params`<br>VR parameters | string<br>project | `{"batch_size":1,"window_size":512,"aggression":5,"enable_tta":false,"enable_post_process":false,"post_process_threshold":0.2,"high_end_process":false}` | — | Always |
| `separation_demucs_params`<br>Demucs parameters | string<br>project | `{"segment_size":"Default","shifts":2,"overlap":0.25,"segments_enabled":true}` | — | Always |
| `separation_mdxc_params`<br>Mel/BS-RoFormer & MDX23C parameters | string<br>project | `{"segment_size":256,"override_model_segment_size":true,"batch_size":1,"overlap":4,"pitch_shift":0}` | — | Always |
| `separation_api_url`<br>API address | string<br>project | Empty | — | Always |
| `separation_api_model`<br>Cloud model / pinned version ID | string<br>project | Empty | — | Always |
| `separation_api_audio_field`<br>Input audio field name | string<br>project | `audio` | — | Always |
| `separation_api_output_field`<br>Vocal URL JSON field path | string<br>project | `vocals` | — | Always |
| `separation_api_params`<br>TTS API extra parameters (JSON, optional) | string<br>project | `{}` | — | Always |
| `separation_cloud_consent`<br>Consent to audio upload to the selected separation service (experimental; not recommended) | boolean<br>project | `false` | — | Always |

## Recognition and review

| Key / label | Type / scope | Default | Range / options | Display condition |
|---|---|---|---|---|
| `asr_backend`<br>Recognition model | string<br>project | `anime_whisper` | parakeet_nemo, cohere_transcribe_2, moss_transcribe_diarize, anime_whisper, kotoba_whisper, faster_whisper, qwen3_asr, generic_asr_api | Always |
| `asr_model`<br>Version | string<br>project | `litagin/anime-whisper` | Backend-dependent | Always |
| `asr_batch_size`<br>Batch size | integer<br>project | `1` | ≥1; ≤32 | asr_backend in ["parakeet_nemo","kotoba_whisper","faster_whisper","generic_asr_api","qwen3_asr","anime_whisper","cohere_transcribe_2"] |
| `asr_device`<br>Device | string<br>project | `cuda` | cuda, cpu | Always |
| `asr_compute_type`<br>Compute precision | string<br>project | `float16` | — | asr_backend in ["faster_whisper","kotoba_whisper"] |
| `asr_beam_size`<br>Beam size | integer<br>project | `5` | ≥1; ≤100 | asr_backend in ["faster_whisper"] |
| `asr_vad_filter`<br>Use native VAD | boolean<br>project | `false` | — | asr_backend in ["parakeet_nemo","kotoba_whisper","faster_whisper","generic_asr_api","qwen3_asr","anime_whisper"] |
| `asr_vad_mode`<br>Mode | string<br>project | `off` | off, backend, asmr | Always |
| `asr_vad_min_silence_ms`<br>VAD minimum silence | integer<br>project | `500` | ≥50; ≤10000 | asr_vad_mode in ["backend"] |
| `asr_asmr_vad_threshold`<br>ASMR VAD speech threshold | number<br>project | `0.35` | ≥0.05; ≤0.95 | Always AND (asr_vad_mode in ["asmr"] OR asr_backend in ["anime_whisper","qwen3_asr","cohere_transcribe_2"]) |
| `asr_asmr_vad_min_speech_ms`<br>ASMR VAD minimum speech | integer<br>project | `150` | ≥20; ≤10000 | Always AND (asr_vad_mode in ["asmr"] OR asr_backend in ["anime_whisper","qwen3_asr","cohere_transcribe_2"]) |
| `asr_asmr_vad_min_silence_ms`<br>ASMR VAD minimum silence | integer<br>project | `100` | ≥20; ≤10000 | Always AND (asr_vad_mode in ["asmr"] OR asr_backend in ["anime_whisper","qwen3_asr","cohere_transcribe_2"]) |
| `asr_asmr_vad_speech_pad_ms`<br>ASMR VAD boundary padding | integer<br>project | `200` | ≥0; ≤5000 | Always AND (asr_vad_mode in ["asmr"] OR asr_backend in ["anime_whisper","qwen3_asr","cohere_transcribe_2"]) |
| `aligner_model`<br>Alignment model | string<br>project | `Qwen/Qwen3-ForcedAligner-0.6B` | — | Always |
| `asr_forced_alignment_enabled`<br>Qwen3 alignment | boolean<br>project | `false` | — | Always |
| `asr_diarize_speakers`<br>Automatically separate speakers | boolean<br>project | `false` | — | Always |
| `asr_speaker_count`<br>Speaker count (0 = auto) | integer<br>project | `0` | ≥0; ≤12 | asr_diarize_speakers in [true] |
| `asr_condition_on_previous_text`<br>Condition recognition on previous text | boolean<br>project | `true` | — | asr_backend in ["faster_whisper"] |
| `asr_initial_prompt`<br>Prompt | string<br>project | Empty | — | asr_backend in ["faster_whisper"] |
| `asr_timeout_seconds`<br>Parakeet idle timeout | number<br>project | `600.0` | ≥10.0; ≤7200.0 | asr_backend in ["parakeet_nemo"] |
| `asr_api_base_url`<br>ASR API base URL | string<br>project | `http://127.0.0.1:8000/v1` | — | asr_backend in ["generic_asr_api"] |
| `asr_api_extra_body`<br>ASR API extra parameters (JSON) | string<br>project | `{}` | — | asr_backend in ["generic_asr_api"] |
| `asr_parakeet_decoder`<br>Parakeet decoder head | string<br>project | `tdt` | tdt, ctc | asr_backend in ["parakeet_nemo"] |
| `asr_chunk_seconds`<br>Chunk length | number<br>project | `120.0` | ≥15.0; ≤600.0 | asr_backend in ["parakeet_nemo"] |
| `asr_kotoba_chunk_seconds`<br>Chunk length | number<br>project | `30.0` | ≥5.0; ≤120.0 | asr_backend in ["kotoba_whisper"] |
| `asr_moss_chunk_seconds`<br>Chunk length | number<br>project | `300.0` | ≥15; ≤5400 | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_dtype`<br>Precision | string<br>project | `auto` | auto, bfloat16, float16, float32 | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_attention`<br>Attention implementation | string<br>project | `sdpa` | sdpa, flash_attention_2, eager | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_max_new_tokens`<br>Maximum output tokens | integer<br>project | `16384` | ≥128; ≤65536 | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_max_context`<br>Context token limit | integer<br>project | `131072` | ≥1024; ≤131072 | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_do_sample`<br>Sampling | boolean<br>project | `false` | — | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_temperature`<br>Sampling temperature | number<br>project | `1.0` | ≤2; >0 | asr_backend in ["moss_transcribe_diarize"] AND asr_moss_do_sample in [true] |
| `asr_moss_top_p`<br>Top P | number<br>project | `1.0` | ≤1; >0 | asr_backend in ["moss_transcribe_diarize"] AND asr_moss_do_sample in [true] |
| `asr_moss_top_k`<br>Top K | integer<br>project | `50` | ≥0; ≤1000 | asr_backend in ["moss_transcribe_diarize"] AND asr_moss_do_sample in [true] |
| `asr_moss_num_beams`<br>Beam count | integer<br>project | `1` | ≥1; ≤16 | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_repetition_penalty`<br>Repetition penalty | number<br>project | `1.0` | ≥0.1; ≤3 | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_use_cache`<br>KV cache | boolean<br>project | `true` | — | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_seed`<br>Random seed | integer<br>project | `0` | ≥0; ≤4294967295 | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_prompt`<br>Transcription instruction | string<br>project | `请将音频转写为文本，每一段需以起始时间戳和说话人编号（[S01]、[S02]、[S03]…）开头，正文为对应的语音内容，并在段末标注结束时间戳，以清晰标明该段语音范围。` | — | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_hotwords`<br>Hotwords | string<br>project | Empty | — | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_generation_params`<br>Additional generation parameters (JSON) | string<br>project | `{}` | — | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_timeout_seconds`<br>Inference timeout | number<br>project | `7200.0` | ≥30; ≤86400 | asr_backend in ["moss_transcribe_diarize"] |
| `asr_cohere_transcript_mode`<br>Transcript style | string<br>project | `verbatim` | verbatim, clean | asr_backend in ["cohere_transcribe_2"] |
| `asr_cohere_dtype`<br>Precision | string<br>project | `auto` | auto, bfloat16, float16, float32 | asr_backend in ["cohere_transcribe_2"] |
| `asr_cohere_chunk_seconds`<br>Max segment length | number<br>project | `15.0` | ≥5.0; ≤35.0 | asr_backend in ["cohere_transcribe_2"] |
| `asr_cohere_timeout_seconds`<br>Inference timeout | number<br>project | `3600.0` | ≥30.0; ≤86400.0 | asr_backend in ["cohere_transcribe_2"] |
| `asr_review_enabled`<br>Multi-model review | boolean<br>project | `false` | — | Always |
| `asr_review_mode`<br>Review handling | string<br>project | `suggest` | suggest, conservative | asr_review_enabled in [true] |
| `asr_review_window_seconds`<br>Common review clip target | number<br>project | `30.0` | ≥10.0; ≤90.0 | asr_review_enabled in [true] |
| `asr_review_context_seconds`<br>Review context | number<br>project | `0.5` | ≥0.0; ≤3.0 | asr_review_enabled in [true] |
| `asr_review_models`<br>Review models | array<br>project | `["parakeet_nemo&#124;grider-transwithai/parakeet-ctc-1.1b-ja::parakeet-ja-gal.nemo","kotoba_whisper&#124;kotoba-tech/kotoba-whisper-v2.2"]` | max items 6; cohere_transcribe_2&#124;CohereLabs/cohere-transcribe-2.0, moss_transcribe_diarize&#124;OpenMOSS-Team/MOSS-Transcribe-Diarize, parakeet_nemo&#124;grider-transwithai/parakeet-ctc-1.1b-ja::parakeet-ja-gal.nemo, parakeet_nemo&#124;nvidia/parakeet-tdt_ctc-0.6b-ja, qwen3_asr&#124;Qwen/Qwen3-ASR-1.7B, qwen3_asr&#124;jaykwok/Qwen3-ASR-1.7B-JA-Anime-Galgame, anime_whisper&#124;litagin/anime-whisper, kotoba_whisper&#124;kotoba-tech/kotoba-whisper-v2.2, kotoba_whisper&#124;kotoba-tech/kotoba-whisper-v2.1, kotoba_whisper&#124;kotoba-tech/kotoba-whisper-v2.0, faster_whisper&#124;large-v2, faster_whisper&#124;kotoba-tech/kotoba-whisper-v2.0-faster, faster_whisper&#124;distil-large-v2, faster_whisper&#124;large-v3, faster_whisper&#124;large-v3-turbo, faster_whisper&#124;medium, faster_whisper&#124;small | asr_review_enabled in [true] |
| `asr_review_text_priority_model`<br>Primary transcript source | string<br>project | `parakeet_nemo&#124;grider-transwithai/parakeet-ctc-1.1b-ja::parakeet-ja-gal.nemo` | — | asr_review_enabled in [true] |
| `asr_review_timestamp_priority_model`<br>Final timestamp source | string<br>project | `qwen_forced_aligner&#124;Qwen/Qwen3-ForcedAligner-0.6B` | — | asr_review_enabled in [true] |
| `asr_review_background`<br>Work, characters & scene context | string<br>project | Empty | — | asr_review_enabled in [true] |
| `asr_review_prompt`<br>ASR review prompt | string<br>project | Built-in template; see [Built-in prompts](ARCHITECTURE.md#built-in-prompts) | — | asr_review_enabled in [true] |
| `asr_review_max_drift_seconds`<br>Allowed timestamp drift | number<br>project | `1.5` | ≥0.1; ≤10.0 | asr_review_enabled in [true] |
| `pause_split_seconds`<br>Pause ends a sentence after | number<br>project | `0.55` | ≥0.1; ≤5.0 | asr_backend in ["parakeet_nemo","kotoba_whisper","faster_whisper","generic_asr_api","qwen3_asr","anime_whisper","cohere_transcribe_2"] |
| `max_sentence_seconds`<br>Longest line | number<br>project | `15.0` | ≥2.0; ≤60.0 | asr_backend in ["parakeet_nemo","kotoba_whisper","faster_whisper","generic_asr_api","qwen3_asr","anime_whisper","cohere_transcribe_2"] |
| `default_source_language`<br>Spoken language | string<br>global | `ja` | ja, en, zh | Always |

## Translation

| Key / label | Type / scope | Default | Range / options | Display condition |
|---|---|---|---|---|
| `translation_provider`<br>Translation service | string<br>project | `deepseek` | deepseek, local_llm, bailian, doubao, openai, anthropic, gemini, openai_compatible, sensenova, deepl, google_translate, microsoft_translate | Always |
| `translation_model`<br>Model | string<br>project | `deepseek-flash` | Backend-dependent | Always |
| `translation_base_url`<br>API address | string<br>project | Empty | — | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","deepl","google_translate","microsoft_translate"] |
| `translation_prompt`<br>Translation prompt | string<br>project | Empty | — | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_temperature`<br>Temperature | number<br>project | `0.1` | ≥0.0; ≤2.0 | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_top_p`<br>Top P | number<br>project | `1.0` | ≤1.0; >0.0 | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_max_output_tokens`<br>Maximum output | integer<br>project | `16384` | ≥1024; ≤131072 | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_send_context`<br>Send context | boolean<br>project | `true` | — | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_context_sentences`<br>Context on each side | integer<br>project | `24` | ≥0; ≤200 | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_memory_sentences`<br>Translation memory | integer<br>project | `50` | ≥0; ≤500 | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_deepl_formality`<br>DeepL formality | string<br>project | `default` | — | translation_provider in ["deepl"] |
| `translation_microsoft_region`<br>Azure Translator region | string<br>project | Empty | — | translation_provider in ["microsoft_translate"] |
| `translation_extra_body`<br>TTS API extra parameters (JSON, optional) | string<br>project | `{}` | — | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_sound_policy`<br>Sound effects and nonverbal sounds | string<br>project | `skip` | skip, romaji, keep_source | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_length_budget`<br>Limit each translation's length by its line's duration | boolean<br>project | `true` | — | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_chars_per_second`<br>Characters per second | number<br>project | `4.5` | ≥2.0; ≤12.0 | translation_length_budget in [true] |
| `translation_prompt_ja`<br>translation_prompt_ja | string<br>global | Empty | — | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_prompt_en`<br>translation_prompt_en | string<br>global | Empty | — | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_prompt_zh`<br>translation_prompt_zh | string<br>global | Empty | — | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |

## Synthesis

| Key / label | Type / scope | Default | Range / options | Display condition |
|---|---|---|---|---|
| `reference_audio_mode`<br>Reference audio quality | string<br>project | `legacy` | legacy, fullband, fullband_vocals | Always |
| `tts_target_language`<br>Dub language | string<br>project | `zh` | zh, en | Always |
| `tts_backend`<br>Voice model | string<br>project | `indextts2` | indextts2, indextts2_5, edge_tts, indextts2_api, gpt_sovits, cosyvoice, mimo_tts, minimax, fish_speech, generic_tts_api | Always |
| `tts_model`<br>Model | string<br>project | `IndexTTS2` | Backend-dependent | Always |
| `tts_device`<br>Device | string<br>project | `cuda` | cuda, cpu | tts_backend in ["indextts2","indextts2_5"] |
| `tts_reference_source`<br>Reference source | string<br>project | `project_sentence` | project_sentence, external | Always |
| `tts_external_reference_audio`<br>External reference audio | string<br>project | Empty | — | Always AND (tts_reference_source in ["external"] AND tts_backend in ["gpt_sovits","cosyvoice","fish_speech","mimo_tts","generic_tts_api"] OR tts_index_speaker_source in ["external"] AND tts_backend in ["indextts2","indextts2_api","indextts2_5"]) |
| `tts_external_reference_text`<br>Reference text | string<br>project | Empty | — | tts_backend in ["gpt_sovits","fish_speech"] AND tts_reference_source in ["external"] |
| `tts_external_reference_language`<br>Reference audio language | string<br>project | `auto` | auto, ja, en, zh | tts_backend in ["gpt_sovits"] AND tts_reference_source in ["external"] |
| `tts_api_base_url`<br>API address | string<br>project | `http://127.0.0.1:9880` | — | tts_backend in ["indextts2_api","gpt_sovits","cosyvoice","mimo_tts","minimax","fish_speech"] |
| `tts_api_extra_body`<br>TTS API extra parameters (JSON, optional) | string<br>project | `{}` | — | tts_backend in ["indextts2_api","gpt_sovits","cosyvoice","mimo_tts","minimax","fish_speech"] |
| `tts_timeout_seconds`<br>Per-sentence timeout | number<br>project | `600.0` | ≥10.0; ≤7200.0 | Always |
| `tts_request_concurrency`<br>External API concurrency | integer<br>project | `2` | ≥1; ≤8 | tts_backend in ["indextts2_api","gpt_sovits","cosyvoice","mimo_tts","minimax","fish_speech"] |
| `tts_model_path`<br>Model weights directory (checkpoints) | string<br>project | `<program>\.asmr-dubber\runtimes\index-tts\checkpoints` | — | tts_backend in ["indextts2"] |
| `tts_config_path`<br>Configuration file (config.yaml) | string<br>project | `<program>\.asmr-dubber\runtimes\index-tts\checkpoints\config.yaml` | — | tts_backend in ["indextts2"] |
| `tts_executable`<br>Python program | string<br>project | Empty | — | tts_backend in ["indextts2","indextts2_5"] |
| `tts_speed`<br>Speech rate | number<br>project | `1.0` | ≥0.25; ≤4.0 | Always |
| `tts_voice`<br>Voice ID | string<br>project | Empty | Backend-dependent | tts_backend in ["edge_tts","mimo_tts","minimax","fish_speech","generic_tts_api"] |
| `tts_volume`<br>Volume | number<br>project | `1.0` | ≥0.1; ≤10.0 | tts_backend in ["edge_tts","minimax"] |
| `tts_pitch`<br>Pitch | integer<br>project | `0` | ≥-12; ≤12 | tts_backend in ["minimax"] |
| `tts_emotion`<br>Emotion | string<br>project | `auto` | — | tts_backend in ["minimax"] |
| `tts_style_prompt`<br>MiMo delivery/style instructions (optional) | string<br>project | Empty | — | tts_backend in ["mimo_tts"] |
| `tts_temperature`<br>Temperature | number<br>project | `0.8` | ≥0.0; ≤2.0 | Always |
| `tts_top_p`<br>Top P | number<br>project | `0.9` | ≤1.0; >0.0 | Always |
| `tts_index_use_fp16`<br>Use FP16 | boolean<br>project | `true` | — | tts_backend in ["indextts2","indextts2_api","indextts2_5"] |
| `tts_index_emo_alpha`<br>Emotion weight | number<br>project | `0.45` | ≥0.0; ≤1.0 | tts_backend in ["indextts2","indextts2_api","indextts2_5"] |
| `tts_index_speaker_source`<br>Speaker reference source | string<br>project | `project_reference` | project_reference, sentence_reference, external | tts_backend in ["indextts2","indextts2_api","indextts2_5"] |
| `tts_index_emotion_source`<br>Emotion reference source | string<br>project | `sentence_reference` | sentence_reference, project_reference, speaker_reference, external, text, vector | tts_backend in ["indextts2","indextts2_api","indextts2_5"] |
| `tts_index_external_emotion_audio`<br>Emotion reference audio | string<br>project | Empty | — | tts_backend in ["indextts2","indextts2_api","indextts2_5"] AND tts_index_emotion_source in ["external"] |
| `tts_index_emo_text`<br>Emotion description | string<br>project | Empty | — | tts_backend in ["indextts2","indextts2_api","indextts2_5"] AND tts_index_emotion_source in ["text"] |
| `tts_index25_model_path`<br>Model weights directory (checkpoints) | string<br>project | `<program>\.asmr-dubber\runtimes\index-tts-2.5\checkpoints` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_config_path`<br>Configuration file (config.yaml) | string<br>project | `<program>\.asmr-dubber\runtimes\index-tts-2.5\checkpoints\config.yaml` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_language`<br>Language | string<br>project | `zh` | zh, en, ja, es, ar | tts_backend in ["indextts2_5"] |
| `tts_index25_use_bf16`<br>Use BF16 | boolean<br>project | `true` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_use_cuda_kernel`<br>BigVGAN CUDA kernel | boolean<br>project | `false` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_use_deepspeed`<br>DeepSpeed | boolean<br>project | `false` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_use_accel`<br>GPT acceleration engine | boolean<br>project | `false` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_use_torch_compile`<br>torch.compile | boolean<br>project | `false` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_emotion_vector`<br>Emotion vector | array<br>project | `[0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0]` | min items 8; max items 8 | tts_backend in ["indextts2_5"] |
| `tts_index25_use_random`<br>Randomize emotion / speaker conditions | boolean<br>project | `false` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_interval_silence_ms`<br>Internal segment gap | integer<br>project | `200` | ≥0; ≤2000 | tts_backend in ["indextts2_5"] |
| `tts_index25_max_text_tokens`<br>Maximum text per segment | integer<br>project | `120` | ≥20; ≤600 | tts_backend in ["indextts2_5"] |
| `tts_index25_duration_factor`<br>Duration factor | number<br>project | `1.0` | ≥0.5; ≤2.0 | tts_backend in ["indextts2_5"] |
| `tts_index25_text_normalization`<br>Text normalization | boolean<br>project | `true` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_do_sample`<br>Enable sampling | boolean<br>project | `true` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_temperature`<br>Temperature | number<br>project | `0.8` | ≤2.0; >0.0 | tts_backend in ["indextts2_5"] |
| `tts_index25_top_p`<br>Top P | number<br>project | `0.8` | ≤1.0; >0.0 | tts_backend in ["indextts2_5"] |
| `tts_index25_top_k`<br>Top K | integer<br>project | `30` | ≥0; ≤100 | tts_backend in ["indextts2_5"] |
| `tts_index25_num_beams`<br>Beams | integer<br>project | `3` | ≥1; ≤10 | tts_backend in ["indextts2_5"] |
| `tts_index25_repetition_penalty`<br>Repetition penalty | number<br>project | `10.0` | ≥0.1; ≤20.0 | tts_backend in ["indextts2_5"] |
| `tts_index25_length_penalty`<br>Length penalty | number<br>project | `0.0` | ≥-2.0; ≤2.0 | tts_backend in ["indextts2_5"] |
| `tts_index25_max_mel_tokens`<br>Maximum acoustic tokens | integer<br>project | `1500` | ≥100; ≤1815 | tts_backend in ["indextts2_5"] |
| `tts_gpt_top_k`<br>Top K | integer<br>project | `15` | ≥1; ≤100 | tts_backend in ["gpt_sovits"] |
| `tts_gpt_text_split_method`<br>Text splitting method | string<br>project | `cut5` | — | tts_backend in ["gpt_sovits"] |
| `tts_gpt_sample_steps`<br>Sampling steps | integer<br>project | `32` | ≥1; ≤64 | tts_backend in ["gpt_sovits"] |
| `tts_cosyvoice_mode`<br>CosyVoice mode | string<br>project | `zero_shot` | zero_shot, cross_lingual | tts_backend in ["cosyvoice"] |
| `tts_normalize_pauses`<br>Turn ellipses and other long pauses into commas before dubbing | boolean<br>project | `true` | — | Always |
| `tts_spoken_normalization`<br>Expand numbers and percentages into spoken Chinese before dubbing | boolean<br>project | `true` | — | tts_target_language in ["zh"] |
| `tts_pronunciation_glossary`<br>Pronunciation glossary | string<br>project | Empty | — | Always |
| `tts_quality_check`<br>Check every dub and regenerate broken ones with a new seed | boolean<br>project | `true` | — | Always |
| `tts_asr_quality_check`<br>Verify dubbed pronunciation with speech recognition | boolean<br>project | `true` | — | Always |
| `tts_fit_source_duration`<br>Match source line duration natively during synthesis | boolean<br>project | `true` | — | tts_backend in ["indextts2","indextts2_5"] |
| `tts_dual_voice_anchor`<br>Switch to a whispered voice anchor on whispered lines | boolean<br>project | `true` | — | tts_backend in ["indextts2","indextts2_5"] |
| `tts_clone_mode`<br>Reference strategy | string<br>project | `stable_reference` | stable_reference, reference_only | Always |
| `tts_reference_sentence_id`<br>Shared reference sentence ID | string / nullable<br>project | `null` | — | Always |
| `tts_whisper_reference_sentence_id`<br>Project whisper reference line ID | string / nullable<br>project | `null` | — | Always |
| `skip_japanese_fillers`<br>Skip fillers | boolean<br>project | `true` | — | Always |
| `reference_padding_seconds`<br>Reference edge padding | number<br>project | `0.0` | ≥0.0; ≤2.0 | Always |
| `random_seed`<br>Random seed | integer<br>project | `20260722` | ≥0 | Always |
| `tts_device_selection_version`<br>tts_device_selection_version | integer<br>global | `0` | ≥0 | Always |

## Mixing and spatial follow

| Key / label | Type / scope | Default | Range / options | Display condition |
|---|---|---|---|---|
| `separation_mix_mode`<br>Output | string<br>project | `bilingual` | bilingual, replace | Always |
| `separation_keep_original`<br>Original-vocal retention in replacement mode | string<br>project | `none` | none, unvoiced, manual | separation_mix_mode in ["replace"] |
| `separation_keep_ids`<br>Sentence IDs for original-vocal retention | string<br>project | Empty | — | separation_mix_mode in ["replace"] |
| `separation_keep_padding_ms`<br>Retention edge padding | number<br>project | `40.0` | ≥0; ≤500 | separation_mix_mode in ["replace"] |
| `spatial_rtf_enabled`<br>Spatial following | boolean<br>project | `true` | — | Always |
| `spatial_rtf_strength`<br>Strength | number<br>project | `1.0` | ≥0; ≤1 | spatial_rtf_enabled in [true] |
| `spatial_rtf_level_strength`<br>Distance strength | number<br>project | `0.7` | ≥0; ≤1 | spatial_rtf_enabled in [true] |
| `spatial_rtf_color_strength`<br>Tone coloration strength | number<br>project | `0.35` | ≥0; ≤1 | spatial_rtf_enabled in [true] |
| `spatial_rtf_fft_size`<br>FFT window | integer<br>project | `0` | 0, 1024, 2048, 4096, 8192 | spatial_rtf_enabled in [true] |
| `spatial_rtf_hop_divisor`<br>FFT hop divisor | integer<br>project | `8` | 4, 8, 16 | spatial_rtf_enabled in [true] |
| `spatial_rtf_block_seconds`<br>Processing block | number<br>project | `10.0` | ≥1; ≤30 | spatial_rtf_enabled in [true] |
| `spatial_rtf_vocal_weighting`<br>Spatial cues from vocals only (requires vocal separation) | boolean<br>project | `true` | — | spatial_rtf_enabled in [true] |
| `chinese_dubbing_offset_ms`<br>Dub offset | integer<br>project | `500` | ≥-30000; ≤30000 | Always |
| `chinese_max_auto_speed`<br>Max speed-up | number<br>project | `1.4` | ≥1.0; ≤4.0 | Always |
| `chinese_dubbing_timing_mode`<br>If dub is longer | string<br>project | `fit_then_shift` | fit_window, sequential, fit_then_shift | Always |
| `chinese_gain_db`<br>Final gain adjustment | number<br>project | `0.0` | ≥-40.0; ≤20.0 | Always |
| `normalize_chinese_loudness`<br>Volume processing | boolean<br>project | `true` | — | Always |
| `match_source_loudness`<br>Match corresponding original | boolean<br>project | `true` | — | Always |
| `chinese_relative_loudness_db`<br>Relative to original | number<br>project | `-4.0` | ≥-24.0; ≤24.0 | Always |
| `chinese_min_active_rms_dbfs`<br>Minimum loudness | number<br>project | `-42.0` | ≥-60.0; ≤-20.0 | Always |
| `chinese_target_active_rms_dbfs`<br>Maximum loudness / uniform target | number<br>project | `-30.0` | ≥-50.0; ≤-16.0 | Always |
| `chinese_max_loudness_boost_db`<br>Maximum boost per sentence | number<br>project | `12.0` | ≥0.0; ≤30.0 | Always |
| `chinese_line_peak_dbfs`<br>Sentence peak ceiling | number<br>project | `-6.0` | ≥-20.0; ≤-1.0 | Always |
| `chinese_stem_peak_dbfs`<br>Dubbing track peak ceiling | number<br>project | `-3.0` | ≥-12.0; ≤-0.1 | Always |
| `chinese_fade_ms`<br>Sentence fade in and out | number<br>project | `8.0` | ≥0.0; ≤100.0 | Always |
| `replacement_chinese_gain_db`<br>Fully dubbed additional gain | number<br>project | `0.0` | ≥-40.0; ≤20.0 | separation_mix_mode in ["replace"] |
| `replacement_normalize_chinese_loudness`<br>Fully dubbed loudness mode | boolean<br>project | `true` | — | separation_mix_mode in ["replace"] |
| `replacement_match_source_loudness`<br>Match corresponding original | boolean<br>project | `true` | — | Always |
| `replacement_chinese_relative_loudness_db`<br>Fully dubbed relative to source | number<br>project | `0.0` | ≥-24.0; ≤24.0 | separation_mix_mode in ["replace"] |
| `replacement_chinese_min_active_rms_dbfs`<br>Minimum loudness | number<br>project | `-42.0` | ≥-60.0; ≤-20.0 | Always |
| `replacement_chinese_target_active_rms_dbfs`<br>Maximum loudness / uniform target | number<br>project | `-20.0` | ≥-50.0; ≤-16.0 | Always |
| `replacement_chinese_max_loudness_boost_db`<br>Maximum boost per sentence | number<br>project | `12.0` | ≥0.0; ≤30.0 | Always |
| `replacement_chinese_line_peak_dbfs`<br>Sentence peak ceiling | number<br>project | `-6.0` | ≥-20.0; ≤-1.0 | Always |
| `replacement_chinese_stem_peak_dbfs`<br>Dubbing track peak ceiling | number<br>project | `-3.0` | ≥-12.0; ≤-0.1 | Always |
| `replacement_chinese_fade_ms`<br>Sentence fade in and out | number<br>project | `8.0` | ≥0.0; ≤100.0 | Always |
| `replacement_scope`<br>Original-vocal removal scope | string<br>project | `dubbed_speech` | dubbed_speech, all_vocals | separation_mix_mode in ["replace"] |
| `replacement_dubbing_offset_ms`<br>Fully dubbed dub offset (ms) | integer<br>project | `0` | ≥-30000; ≤30000 | separation_mix_mode in ["replace"] |
| `replacement_max_auto_speed`<br>Fully dubbed maximum auto speed-up | number<br>project | `1.25` | ≥1.0; ≤4.0 | separation_mix_mode in ["replace"] |
| `replacement_timing_mode`<br>Fully dubbed: when a dub is longer than its line | string<br>project | `fit_then_shift` | fit_then_shift, fit_window, sequential | separation_mix_mode in ["replace"] |
| `replacement_shorten_long_lines`<br>Shorten the translation and dub again when a line is too long | boolean<br>project | `true` | — | separation_mix_mode in ["replace"] |
| `replacement_voice_match_strength`<br>Match dub timbre to the original voice | number<br>project | `0.85` | ≥0.0; ≤1.0 | separation_mix_mode in ["replace"] |
| `replacement_bandwidth_extension`<br>Restore missing dub highs (breath, sibilance) | boolean<br>project | `true` | — | separation_mix_mode in ["replace"] |
| `replacement_noise_fill`<br>Refill the recording's noise floor where voice is replaced | boolean<br>project | `true` | — | separation_mix_mode in ["replace"] |
| `replacement_residual_suppression`<br>Vocal-band residual suppression strength inside replaced windows | number<br>project | `0.0` | ≥0.0; ≤1.0 | separation_mix_mode in ["replace"] |
| `replacement_residual_asr_check`<br>Scan replaced windows for leftover source speech | boolean<br>project | `false` | — | separation_mix_mode in ["replace"] |
| `replacement_whisper_match`<br>Turn the dub breathy where the original whispers (experimental) | number<br>project | `0.65` | ≥0.0; ≤1.0 | separation_mix_mode in ["replace"] |
| `chinese_channel_routing`<br>Multichannel routing | string<br>project | `auto` | auto, all | Always |
| `mix_peak_protection`<br>Final mix peak protection | boolean<br>project | `true` | — | Always |
| `mix_peak_limit_dbfs`<br>Final peak ceiling | number<br>project | `-1.0` | ≥-6.0; ≤-0.1 | Always |
| `mix_output_mode`<br>Audio output layout | string<br>project | `both` | both, mixed, stem | Always |
| `export_audio`<br>Output | boolean<br>project | `true` | — | Always |
| `export_subtitles`<br>Subtitles | string<br>project | `bilingual` | bilingual, zh, source, none | Always |

## Subtitles

| Key / label | Type / scope | Default | Range / options | Display condition |
|---|---|---|---|---|
| `subtitle_timeline`<br>Time | string<br>project | `source` | source, dubbing | Always |
| `subtitle_max_chars_per_line`<br>Maximum per line | integer<br>project | `22` | ≥8; ≤500 | Always |
| `subtitle_min_duration_seconds`<br>Minimum display duration | number<br>project | `1.0` | ≥0.2; ≤10.0 | Always |
| `subtitle_max_cps`<br>Maximum per second | number<br>project | `18.0` | ≥5.0; ≤40.0 | Always |

## General

| Key / label | Type / scope | Default | Range / options | Display condition |
|---|---|---|---|---|
| `projects_root`<br>Works folder | string<br>global | Empty | — | Always |
| `huggingface_endpoint`<br>Hugging Face endpoint | string<br>global | Empty | — | Always |
| `pypi_index_url`<br>Python package index | string<br>global | Empty | — | Always |
| `ui_language`<br>Interface language | string<br>global | `zh` | ^(zh&#124;en)$; zh, en | Always |
| `ui_mode`<br>Show the interface in | string<br>global | `window` | ^(window&#124;browser)$; window, browser | Always |
| `ui_theme`<br>Theme | string<br>global | `system` | ^(system&#124;light&#124;dark)$; system, light, dark | Always |
| `ui_notifications`<br>Notify when done | boolean<br>global | `true` | — | Always |
| `default_stop_after`<br>Stop after | string<br>global | `translate` | ^(analyze&#124;translate&#124;export)$; analyze, translate, export | Always |
| `open_browser`<br>Open browser on startup | boolean<br>global | `true` | — | ui_mode in ["browser"] |
| `download_source`<br>Download source | string<br>global | `modelscope` | ^(modelscope&#124;original)$; modelscope, original | Always |
| `onboarding_completed`<br>onboarding_completed | boolean<br>global | `false` | — | Always |
| `asr_upgrade_prompt_dismissed`<br>asr_upgrade_prompt_dismissed | boolean<br>global | `false` | — | Always |

## Batch

| Key / label | Type / scope | Default | Range / options | Display condition |
|---|---|---|---|---|
| `autoflow_output_folder_name`<br>Output folder name | string<br>global | `AutoFlow输出` | — | Always |
| `autoflow_default_mode`<br>Default output type | string<br>global | `video_normal` | audio, video_normal, video_harmonized | Always |
| `autoflow_default_layout`<br>Default output layout | string<br>global | `merged` | merged, separate, both | Always |
| `autoflow_default_content`<br>Default outputs | string<br>global | `both` | both, dubbing, replacement, source_subtitles, subtitles | Always |
| `autoflow_include_bonus`<br>Include extra tracks by default | boolean<br>global | `false` | — | Always |
| `autoflow_background_policy`<br>Default video background | string<br>global | `auto` | auto, black | Always |
| `autoflow_embed_subtitles`<br>Embed video subtitles by default | boolean<br>global | `true` | — | Always |
| `autoflow_subtitle_language`<br>Default subtitle language | string<br>global | `bilingual` | bilingual, source, zh | Always |
| `autoflow_subtitle_naming`<br>Subtitle naming (subtitle-only mode) | string<br>global | `original` | original, standard, custom | Always |
| `autoflow_subtitle_custom_name`<br>Custom subtitle name (without extension) | string<br>global | `字幕` | — | Always |
| `autoflow_original_hard_subtitles`<br>Burn subtitles into the original-audio video too | boolean<br>global | `false` | — | Always |
| `autoflow_timestamp_footer_position`<br>Extra text position in timestamp document | string<br>global | `after` | before, after | Always |
| `autoflow_translate_work_title`<br>Translate work folder names | boolean<br>global | `true` | — | Always |
| `autoflow_translate_track_titles`<br>Translate track titles | boolean<br>global | `true` | — | Always |
| `autoflow_reference_wait_enabled`<br>Wait for manual reference selection | boolean<br>global | `true` | — | Always |
| `autoflow_reference_wait_seconds`<br>Maximum wait per work | integer<br>global | `60` | ≥1; ≤3600 | Always |
| `autoflow_preferred_audio_formats`<br>Audio format preference order | string<br>global | `wav,flac,ape,m4a,mp3` | — | Always |
| `autoflow_harmonized_volume_reduction_db`<br>Original attenuation | number<br>global | `10.0` | ≥0.0; ≤60.0 | Always |
| `autoflow_harmonized_delay_minutes`<br>Delay original, dubbing & subtitles | number<br>global | `20.0` | ≥0.0; ≤1440.0 | Always |
| `autoflow_timestamp_footer`<br>Timestamp document footer | string<br>global | `双语音声制作器：BV1f43G6YEov<br>内嵌字幕和配音为本地 AI 生成，内容仅供参考。<br>仅供日语学习，有能力请购买正版支持。` | — | Always |
| `batch_failure_budget_count`<br>Sentences a work may lose (minimum) | integer<br>global | `3` | ≥0; ≤1000 | Always |
| `batch_failure_budget_percent`<br>Share of sentences a work may lose | number<br>global | `2.0` | ≥0.0; ≤100.0 | Always |

