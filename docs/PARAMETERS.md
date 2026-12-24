中文 | [English](en/PARAMETERS.md)

[← 回到 README](../README.md) · [设置在哪里改](USER_GUIDE.md#设置在哪里改)

# 完整参数参考

按当前 `services/parameters.py` 清单生成，**259 个字段全部列出**。这是 schema 默认值，不是已保存值。后端/语言可能带入不同模型、Prompt、设备或音色；操作讲解见对应功能章节。

项目字段出现在项目/新默认中；全局字段作用于全局/新项目/新队列。Always 表示无静态显示条件，高级分组仍需展开。选项可能随后端变化；校验还包括跨字段依赖、语言能力与 JSON 合同。

路径用 `<program>` 代替本机路径。空 Prompt 使用内置语言模板。迁移/旧复核字段也列出，但普通操作不应修改兼容计数器或旧复核 Prompt。

## 人声分离

| 键 / 界面名称 | 类型 / 范围归属 | 默认值 | 范围 / 可选值 | 显示条件 |
|---|---|---|---|---|
| `separation_enabled`<br>人声分离 | boolean<br>project | `false` | — | Always |
| `separation_backend`<br>分离方式 | string<br>project | `local` | local, replicate, http | Always |
| `separation_model`<br>模型 | string<br>project | `vocals_mel_band_roformer.ckpt` | — | Always |
| `separation_device`<br>运行在 | string<br>project | `cuda` | cuda, cpu | Always |
| `separation_chunk_seconds`<br>每块长度 | number<br>project | `30.0` | ≥5; ≤300 | Always |
| `separation_overlap_seconds`<br>前后多留 | number<br>project | `1.0` | ≥0; ≤3 | Always |
| `separation_timeout_seconds`<br>每块超时 | number<br>project | `1800.0` | ≥30; ≤14400 | Always |
| `separation_use_autocast`<br>自动精度 | boolean<br>project | `true` | — | Always |
| `separation_normalization`<br>归一化强度 | number<br>project | `1.0` | ≤1; >0 | Always |
| `separation_vocal_stem`<br>人声轨名称 | string<br>project | `Vocals` | — | Always |
| `separation_common_params`<br>通用高级参数（JSON） | string<br>project | `{"invert_using_spec":false,"use_torch_compile":false,"use_native_fp16":false,"amplification_threshold":0.0}` | — | Always |
| `separation_mdx_params`<br>MDX 参数 | string<br>project | `{"hop_length":1024,"segment_size":256,"overlap":0.25,"batch_size":1,"enable_denoise":false}` | — | Always |
| `separation_vr_params`<br>VR 参数 | string<br>project | `{"batch_size":1,"window_size":512,"aggression":5,"enable_tta":false,"enable_post_process":false,"post_process_threshold":0.2,"high_end_process":false}` | — | Always |
| `separation_demucs_params`<br>Demucs 参数 | string<br>project | `{"segment_size":"Default","shifts":2,"overlap":0.25,"segments_enabled":true}` | — | Always |
| `separation_mdxc_params`<br>Mel/BS-RoFormer 与 MDX23C 参数 | string<br>project | `{"segment_size":256,"override_model_segment_size":true,"batch_size":1,"overlap":4,"pitch_shift":0}` | — | Always |
| `separation_api_url`<br>接口地址 | string<br>project | 空 | — | Always |
| `separation_api_model`<br>模型版本 | string<br>project | 空 | — | Always |
| `separation_api_audio_field`<br>音频字段 | string<br>project | `audio` | — | Always |
| `separation_api_output_field`<br>人声字段 | string<br>project | `vocals` | — | Always |
| `separation_api_params`<br>附加请求参数 | string<br>project | `{}` | — | Always |
| `separation_cloud_consent`<br>同意上传音频 | boolean<br>project | `false` | — | Always |

## 识别与复核

| 键 / 界面名称 | 类型 / 范围归属 | 默认值 | 范围 / 可选值 | 显示条件 |
|---|---|---|---|---|
| `asr_backend`<br>识别模型 | string<br>project | `anime_whisper` | parakeet_nemo, cohere_transcribe_2, moss_transcribe_diarize, anime_whisper, kotoba_whisper, faster_whisper, qwen3_asr, generic_asr_api | Always |
| `asr_model`<br>版本 | string<br>project | `litagin/anime-whisper` | 随所选后端 | Always |
| `asr_batch_size`<br>批量大小 | integer<br>project | `1` | ≥1; ≤32 | asr_backend in ["parakeet_nemo","kotoba_whisper","faster_whisper","generic_asr_api","qwen3_asr","anime_whisper","cohere_transcribe_2"] |
| `asr_device`<br>运行在 | string<br>project | `cuda` | cuda, cpu | Always |
| `asr_compute_type`<br>精度 | string<br>project | `float16` | — | asr_backend in ["faster_whisper","kotoba_whisper"] |
| `asr_beam_size`<br>束搜索大小 | integer<br>project | `5` | ≥1; ≤100 | asr_backend in ["faster_whisper"] |
| `asr_vad_filter`<br>使用模型自带 VAD | boolean<br>project | `false` | — | asr_backend in ["parakeet_nemo","kotoba_whisper","faster_whisper","generic_asr_api","qwen3_asr","anime_whisper"] |
| `asr_vad_mode`<br>方式 | string<br>project | `off` | off, backend, asmr | Always |
| `asr_vad_min_silence_ms`<br>VAD 最短静音 | integer<br>project | `500` | ≥50; ≤10000 | asr_vad_mode in ["backend"] |
| `asr_asmr_vad_threshold`<br>ASMR VAD 语音阈值 | number<br>project | `0.35` | ≥0.05; ≤0.95 | Always AND (asr_vad_mode in ["asmr"] OR asr_backend in ["anime_whisper","qwen3_asr","cohere_transcribe_2"]) |
| `asr_asmr_vad_min_speech_ms`<br>ASMR VAD 最短语音 | integer<br>project | `150` | ≥20; ≤10000 | Always AND (asr_vad_mode in ["asmr"] OR asr_backend in ["anime_whisper","qwen3_asr","cohere_transcribe_2"]) |
| `asr_asmr_vad_min_silence_ms`<br>ASMR VAD 最短静音 | integer<br>project | `100` | ≥20; ≤10000 | Always AND (asr_vad_mode in ["asmr"] OR asr_backend in ["anime_whisper","qwen3_asr","cohere_transcribe_2"]) |
| `asr_asmr_vad_speech_pad_ms`<br>ASMR VAD 边界保留 | integer<br>project | `200` | ≥0; ≤5000 | Always AND (asr_vad_mode in ["asmr"] OR asr_backend in ["anime_whisper","qwen3_asr","cohere_transcribe_2"]) |
| `aligner_model`<br>时间对齐模型 | string<br>project | `Qwen/Qwen3-ForcedAligner-0.6B` | — | Always |
| `asr_forced_alignment_enabled`<br>Qwen3 时间对齐 | boolean<br>project | `false` | — | Always |
| `asr_diarize_speakers`<br>自动区分说话人 | boolean<br>project | `false` | — | Always |
| `asr_speaker_count`<br>说话人数量（0 为自动） | integer<br>project | `0` | ≥0; ≤12 | asr_diarize_speakers in [true] |
| `asr_condition_on_previous_text`<br>参考前面的文字 | boolean<br>project | `true` | — | asr_backend in ["faster_whisper"] |
| `asr_initial_prompt`<br>提示词 | string<br>project | 空 | — | asr_backend in ["faster_whisper"] |
| `asr_timeout_seconds`<br>Parakeet 连续无响应超时 | number<br>project | `600.0` | ≥10.0; ≤7200.0 | asr_backend in ["parakeet_nemo"] |
| `asr_api_base_url`<br>通用 ASR API（接口）基础地址 | string<br>project | `http://127.0.0.1:8000/v1` | — | asr_backend in ["generic_asr_api"] |
| `asr_api_extra_body`<br>通用 ASR API 附加请求参数（JSON） | string<br>project | `{}` | — | asr_backend in ["generic_asr_api"] |
| `asr_parakeet_decoder`<br>解码方式 | string<br>project | `tdt` | tdt, ctc | asr_backend in ["parakeet_nemo"] |
| `asr_chunk_seconds`<br>分块长度 | number<br>project | `120.0` | ≥15.0; ≤600.0 | asr_backend in ["parakeet_nemo"] |
| `asr_kotoba_chunk_seconds`<br>分块长度 | number<br>project | `30.0` | ≥5.0; ≤120.0 | asr_backend in ["kotoba_whisper"] |
| `asr_moss_chunk_seconds`<br>分块长度 | number<br>project | `300.0` | ≥15; ≤5400 | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_dtype`<br>计算精度 | string<br>project | `auto` | auto, bfloat16, float16, float32 | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_attention`<br>注意力实现 | string<br>project | `sdpa` | sdpa, flash_attention_2, eager | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_max_new_tokens`<br>输出 Token 上限 | integer<br>project | `16384` | ≥128; ≤65536 | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_max_context`<br>上下文 Token 上限 | integer<br>project | `131072` | ≥1024; ≤131072 | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_do_sample`<br>随机采样 | boolean<br>project | `false` | — | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_temperature`<br>采样温度 | number<br>project | `1.0` | ≤2; >0 | asr_backend in ["moss_transcribe_diarize"] AND asr_moss_do_sample in [true] |
| `asr_moss_top_p`<br>Top P | number<br>project | `1.0` | ≤1; >0 | asr_backend in ["moss_transcribe_diarize"] AND asr_moss_do_sample in [true] |
| `asr_moss_top_k`<br>Top K | integer<br>project | `50` | ≥0; ≤1000 | asr_backend in ["moss_transcribe_diarize"] AND asr_moss_do_sample in [true] |
| `asr_moss_num_beams`<br>搜索束数 | integer<br>project | `1` | ≥1; ≤16 | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_repetition_penalty`<br>重复惩罚 | number<br>project | `1.0` | ≥0.1; ≤3 | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_use_cache`<br>KV 缓存 | boolean<br>project | `true` | — | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_seed`<br>随机种子 | integer<br>project | `0` | ≥0; ≤4294967295 | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_prompt`<br>转写指令 | string<br>project | `请将音频转写为文本，每一段需以起始时间戳和说话人编号（[S01]、[S02]、[S03]…）开头，正文为对应的语音内容，并在段末标注结束时间戳，以清晰标明该段语音范围。` | — | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_hotwords`<br>热词提示 | string<br>project | 空 | — | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_generation_params`<br>其他生成参数（JSON） | string<br>project | `{}` | — | asr_backend in ["moss_transcribe_diarize"] |
| `asr_moss_timeout_seconds`<br>整次推理超时 | number<br>project | `7200.0` | ≥30; ≤86400 | asr_backend in ["moss_transcribe_diarize"] |
| `asr_cohere_transcript_mode`<br>转写风格 | string<br>project | `verbatim` | verbatim, clean | asr_backend in ["cohere_transcribe_2"] |
| `asr_cohere_dtype`<br>计算精度 | string<br>project | `auto` | auto, bfloat16, float16, float32 | asr_backend in ["cohere_transcribe_2"] |
| `asr_cohere_chunk_seconds`<br>最长分段时长 | number<br>project | `15.0` | ≥5.0; ≤35.0 | asr_backend in ["cohere_transcribe_2"] |
| `asr_cohere_timeout_seconds`<br>整次推理超时 | number<br>project | `3600.0` | ≥30.0; ≤86400.0 | asr_backend in ["cohere_transcribe_2"] |
| `asr_review_enabled`<br>多模型复核 | boolean<br>project | `false` | — | Always |
| `asr_review_mode`<br>复核方式 | string<br>project | `suggest` | suggest, conservative | asr_review_enabled in [true] |
| `asr_review_window_seconds`<br>每段长度 | number<br>project | `30.0` | ≥10.0; ≤90.0 | asr_review_enabled in [true] |
| `asr_review_context_seconds`<br>前后多听 | number<br>project | `0.5` | ≥0.0; ≤3.0 | asr_review_enabled in [true] |
| `asr_review_models`<br>复核模型 | array<br>project | `["parakeet_nemo&#124;grider-transwithai/parakeet-ctc-1.1b-ja::parakeet-ja-gal.nemo","kotoba_whisper&#124;kotoba-tech/kotoba-whisper-v2.2"]` | max items 6; cohere_transcribe_2&#124;CohereLabs/cohere-transcribe-2.0, moss_transcribe_diarize&#124;OpenMOSS-Team/MOSS-Transcribe-Diarize, parakeet_nemo&#124;grider-transwithai/parakeet-ctc-1.1b-ja::parakeet-ja-gal.nemo, parakeet_nemo&#124;nvidia/parakeet-tdt_ctc-0.6b-ja, qwen3_asr&#124;Qwen/Qwen3-ASR-1.7B, qwen3_asr&#124;jaykwok/Qwen3-ASR-1.7B-JA-Anime-Galgame, anime_whisper&#124;litagin/anime-whisper, kotoba_whisper&#124;kotoba-tech/kotoba-whisper-v2.2, kotoba_whisper&#124;kotoba-tech/kotoba-whisper-v2.1, kotoba_whisper&#124;kotoba-tech/kotoba-whisper-v2.0, faster_whisper&#124;large-v2, faster_whisper&#124;kotoba-tech/kotoba-whisper-v2.0-faster, faster_whisper&#124;distil-large-v2, faster_whisper&#124;large-v3, faster_whisper&#124;large-v3-turbo, faster_whisper&#124;medium, faster_whisper&#124;small | asr_review_enabled in [true] |
| `asr_review_text_priority_model`<br>文字优先 | string<br>project | `parakeet_nemo&#124;grider-transwithai/parakeet-ctc-1.1b-ja::parakeet-ja-gal.nemo` | — | asr_review_enabled in [true] |
| `asr_review_timestamp_priority_model`<br>时间优先 | string<br>project | `qwen_forced_aligner&#124;Qwen/Qwen3-ForcedAligner-0.6B` | — | asr_review_enabled in [true] |
| `asr_review_background`<br>背景说明 | string<br>project | 空 | — | asr_review_enabled in [true] |
| `asr_review_prompt`<br>复核 Prompt | string<br>project | 内置模板，见[内置提示词](ARCHITECTURE.md#内置提示词) | — | asr_review_enabled in [true] |
| `asr_review_max_drift_seconds`<br>最大时间偏差 | number<br>project | `1.5` | ≥0.1; ≤10.0 | asr_review_enabled in [true] |
| `pause_split_seconds`<br>停顿多久算一句结束 | number<br>project | `0.55` | ≥0.1; ≤5.0 | asr_backend in ["parakeet_nemo","kotoba_whisper","faster_whisper","generic_asr_api","qwen3_asr","anime_whisper","cohere_transcribe_2"] |
| `max_sentence_seconds`<br>单句最长 | number<br>project | `15.0` | ≥2.0; ≤60.0 | asr_backend in ["parakeet_nemo","kotoba_whisper","faster_whisper","generic_asr_api","qwen3_asr","anime_whisper","cohere_transcribe_2"] |
| `default_source_language`<br>原声语言 | string<br>global | `ja` | ja, en, zh | Always |

## 翻译

| 键 / 界面名称 | 类型 / 范围归属 | 默认值 | 范围 / 可选值 | 显示条件 |
|---|---|---|---|---|
| `translation_provider`<br>翻译服务 | string<br>project | `deepseek` | deepseek, local_llm, bailian, doubao, openai, anthropic, gemini, openai_compatible, sensenova, deepl, google_translate, microsoft_translate | Always |
| `translation_model`<br>模型 | string<br>project | `deepseek-flash` | 随所选后端 | Always |
| `translation_base_url`<br>接口地址 | string<br>project | 空 | — | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","deepl","google_translate","microsoft_translate"] |
| `translation_prompt`<br>翻译 Prompt | string<br>project | 空 | — | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_temperature`<br>Temperature | number<br>project | `0.1` | ≥0.0; ≤2.0 | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_top_p`<br>Top P | number<br>project | `1.0` | ≤1.0; >0.0 | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_max_output_tokens`<br>单次最多输出 | integer<br>project | `16384` | ≥1024; ≤131072 | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_send_context`<br>带上前后文 | boolean<br>project | `true` | — | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_context_sentences`<br>前后各带 | integer<br>project | `24` | ≥0; ≤200 | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_memory_sentences`<br>记住前面已翻译的 | integer<br>project | `50` | ≥0; ≤500 | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_deepl_formality`<br>正式程度 | string<br>project | `default` | — | translation_provider in ["deepl"] |
| `translation_microsoft_region`<br>区域 | string<br>project | 空 | — | translation_provider in ["microsoft_translate"] |
| `translation_extra_body`<br>附加请求参数 | string<br>project | `{}` | — | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_sound_policy`<br>拟声词和无实义声音 | string<br>project | `skip` | skip, romaji, keep_source | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_length_budget`<br>按原句时长给译文定字数上限 | boolean<br>project | `true` | — | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_chars_per_second`<br>按每秒多少字估算 | number<br>project | `4.5` | ≥2.0; ≤12.0 | translation_length_budget in [true] |
| `translation_prompt_ja`<br>translation_prompt_ja | string<br>global | 空 | — | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_prompt_en`<br>translation_prompt_en | string<br>global | 空 | — | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |
| `translation_prompt_zh`<br>translation_prompt_zh | string<br>global | 空 | — | translation_provider in ["deepseek","bailian","doubao","openai","anthropic","gemini","openai_compatible","sensenova","local_llm"] |

## 配音

| 键 / 界面名称 | 类型 / 范围归属 | 默认值 | 范围 / 可选值 | 显示条件 |
|---|---|---|---|---|
| `reference_audio_mode`<br>参考音频质量 | string<br>project | `legacy` | legacy, fullband, fullband_vocals | Always |
| `tts_target_language`<br>配音语言 | string<br>project | `zh` | zh, en | Always |
| `tts_backend`<br>配音模型 | string<br>project | `indextts2` | indextts2, indextts2_5, edge_tts, indextts2_api, gpt_sovits, cosyvoice, mimo_tts, minimax, fish_speech, generic_tts_api | Always |
| `tts_model`<br>模型 | string<br>project | `IndexTTS2` | 随所选后端 | Always |
| `tts_device`<br>运行在 | string<br>project | `cuda` | cuda, cpu | tts_backend in ["indextts2","indextts2_5"] |
| `tts_reference_source`<br>参考来自 | string<br>project | `project_sentence` | project_sentence, external | Always |
| `tts_external_reference_audio`<br>外部参考音频 | string<br>project | 空 | — | Always AND (tts_reference_source in ["external"] AND tts_backend in ["gpt_sovits","cosyvoice","fish_speech","mimo_tts","generic_tts_api"] OR tts_index_speaker_source in ["external"] AND tts_backend in ["indextts2","indextts2_api","indextts2_5"]) |
| `tts_external_reference_text`<br>参考文字 | string<br>project | 空 | — | tts_backend in ["gpt_sovits","fish_speech"] AND tts_reference_source in ["external"] |
| `tts_external_reference_language`<br>参考语言 | string<br>project | `auto` | auto, ja, en, zh | tts_backend in ["gpt_sovits"] AND tts_reference_source in ["external"] |
| `tts_api_base_url`<br>接口地址 | string<br>project | `http://127.0.0.1:9880` | — | tts_backend in ["indextts2_api","gpt_sovits","cosyvoice","mimo_tts","minimax","fish_speech"] |
| `tts_api_extra_body`<br>附加请求参数 | string<br>project | `{}` | — | tts_backend in ["indextts2_api","gpt_sovits","cosyvoice","mimo_tts","minimax","fish_speech"] |
| `tts_timeout_seconds`<br>单句超时 | number<br>project | `600.0` | ≥10.0; ≤7200.0 | Always |
| `tts_request_concurrency`<br>同时请求 | integer<br>project | `2` | ≥1; ≤8 | tts_backend in ["indextts2_api","gpt_sovits","cosyvoice","mimo_tts","minimax","fish_speech"] |
| `tts_model_path`<br>模型权重目录 | string<br>project | `<program>\.asmr-dubber\runtimes\index-tts\checkpoints` | — | tts_backend in ["indextts2"] |
| `tts_config_path`<br>配置文件 | string<br>project | `<program>\.asmr-dubber\runtimes\index-tts\checkpoints\config.yaml` | — | tts_backend in ["indextts2"] |
| `tts_executable`<br>Python 程序 | string<br>project | 空 | — | tts_backend in ["indextts2","indextts2_5"] |
| `tts_speed`<br>语速 | number<br>project | `1.0` | ≥0.25; ≤4.0 | Always |
| `tts_voice`<br>音色 | string<br>project | 空 | 随所选后端 | tts_backend in ["edge_tts","mimo_tts","minimax","fish_speech","generic_tts_api"] |
| `tts_volume`<br>音量 | number<br>project | `1.0` | ≥0.1; ≤10.0 | tts_backend in ["edge_tts","minimax"] |
| `tts_pitch`<br>音调 | integer<br>project | `0` | ≥-12; ≤12 | tts_backend in ["minimax"] |
| `tts_emotion`<br>情绪 | string<br>project | `auto` | — | tts_backend in ["minimax"] |
| `tts_style_prompt`<br>语气与风格说明 | string<br>project | 空 | — | tts_backend in ["mimo_tts"] |
| `tts_temperature`<br>Temperature | number<br>project | `0.8` | ≥0.0; ≤2.0 | Always |
| `tts_top_p`<br>Top P | number<br>project | `0.9` | ≤1.0; >0.0 | Always |
| `tts_index_use_fp16`<br>FP16 | boolean<br>project | `true` | — | tts_backend in ["indextts2","indextts2_api","indextts2_5"] |
| `tts_index_emo_alpha`<br>情绪强度 | number<br>project | `0.45` | ≥0.0; ≤1.0 | tts_backend in ["indextts2","indextts2_api","indextts2_5"] |
| `tts_index_speaker_source`<br>音色来自 | string<br>project | `project_reference` | project_reference, sentence_reference, external | tts_backend in ["indextts2","indextts2_api","indextts2_5"] |
| `tts_index_emotion_source`<br>情绪来自 | string<br>project | `sentence_reference` | sentence_reference, project_reference, speaker_reference, external, text, vector | tts_backend in ["indextts2","indextts2_api","indextts2_5"] |
| `tts_index_external_emotion_audio`<br>情绪参考音频 | string<br>project | 空 | — | tts_backend in ["indextts2","indextts2_api","indextts2_5"] AND tts_index_emotion_source in ["external"] |
| `tts_index_emo_text`<br>情绪文字 | string<br>project | 空 | — | tts_backend in ["indextts2","indextts2_api","indextts2_5"] AND tts_index_emotion_source in ["text"] |
| `tts_index25_model_path`<br>模型权重目录 | string<br>project | `<program>\.asmr-dubber\runtimes\index-tts-2.5\checkpoints` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_config_path`<br>配置文件 | string<br>project | `<program>\.asmr-dubber\runtimes\index-tts-2.5\checkpoints\config.yaml` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_language`<br>语言 | string<br>project | `zh` | zh, en, ja, es, ar | tts_backend in ["indextts2_5"] |
| `tts_index25_use_bf16`<br>BF16 | boolean<br>project | `true` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_use_cuda_kernel`<br>CUDA Kernel | boolean<br>project | `false` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_use_deepspeed`<br>DeepSpeed | boolean<br>project | `false` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_use_accel`<br>加速 | boolean<br>project | `false` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_use_torch_compile`<br>torch.compile | boolean<br>project | `false` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_emotion_vector`<br>情绪向量 | array<br>project | `[0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0]` | min items 8; max items 8 | tts_backend in ["indextts2_5"] |
| `tts_index25_use_random`<br>随机选择情绪和音色条件 | boolean<br>project | `false` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_interval_silence_ms`<br>内部切段间隔 | integer<br>project | `200` | ≥0; ≤2000 | tts_backend in ["indextts2_5"] |
| `tts_index25_max_text_tokens`<br>单段最大文本 | integer<br>project | `120` | ≥20; ≤600 | tts_backend in ["indextts2_5"] |
| `tts_index25_duration_factor`<br>时长系数 | number<br>project | `1.0` | ≥0.5; ≤2.0 | tts_backend in ["indextts2_5"] |
| `tts_index25_text_normalization`<br>文本规范化 | boolean<br>project | `true` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_do_sample`<br>启用采样 | boolean<br>project | `true` | — | tts_backend in ["indextts2_5"] |
| `tts_index25_temperature`<br>Temperature | number<br>project | `0.8` | ≤2.0; >0.0 | tts_backend in ["indextts2_5"] |
| `tts_index25_top_p`<br>Top P | number<br>project | `0.8` | ≤1.0; >0.0 | tts_backend in ["indextts2_5"] |
| `tts_index25_top_k`<br>Top K | integer<br>project | `30` | ≥0; ≤100 | tts_backend in ["indextts2_5"] |
| `tts_index25_num_beams`<br>束搜索数量 | integer<br>project | `3` | ≥1; ≤10 | tts_backend in ["indextts2_5"] |
| `tts_index25_repetition_penalty`<br>重复惩罚 | number<br>project | `10.0` | ≥0.1; ≤20.0 | tts_backend in ["indextts2_5"] |
| `tts_index25_length_penalty`<br>长度惩罚 | number<br>project | `0.0` | ≥-2.0; ≤2.0 | tts_backend in ["indextts2_5"] |
| `tts_index25_max_mel_tokens`<br>最大声学 Token | integer<br>project | `1500` | ≥100; ≤1815 | tts_backend in ["indextts2_5"] |
| `tts_gpt_top_k`<br>Top K | integer<br>project | `15` | ≥1; ≤100 | tts_backend in ["gpt_sovits"] |
| `tts_gpt_text_split_method`<br>文本切分方法 | string<br>project | `cut5` | — | tts_backend in ["gpt_sovits"] |
| `tts_gpt_sample_steps`<br>采样步数 | integer<br>project | `32` | ≥1; ≤64 | tts_backend in ["gpt_sovits"] |
| `tts_cosyvoice_mode`<br>模式 | string<br>project | `zero_shot` | zero_shot, cross_lingual | tts_backend in ["cosyvoice"] |
| `tts_normalize_pauses`<br>配音前把省略号等长停顿改成逗号 | boolean<br>project | `true` | — | Always |
| `tts_spoken_normalization`<br>配音前把数字和百分比转成中文读法 | boolean<br>project | `true` | — | tts_target_language in ["zh"] |
| `tts_pronunciation_glossary`<br>读音词典 | string<br>project | 空 | — | Always |
| `tts_quality_check`<br>自动检查配音，坏的换种子重做 | boolean<br>project | `true` | — | Always |
| `tts_asr_quality_check`<br>用语音识别复听检查配音读音 | boolean<br>project | `true` | — | Always |
| `tts_fit_source_duration`<br>配音生成时直接贴合原句时长 | boolean<br>project | `true` | — | tts_backend in ["indextts2","indextts2_5"] |
| `tts_dual_voice_anchor`<br>耳语句自动切换气声参考锚点 | boolean<br>project | `true` | — | tts_backend in ["indextts2","indextts2_5"] |
| `tts_clone_mode`<br>模仿方式 | string<br>project | `stable_reference` | stable_reference, reference_only | Always |
| `tts_reference_sentence_id`<br>项目统一参考句 ID | string / nullable<br>project | `null` | — | Always |
| `tts_whisper_reference_sentence_id`<br>项目耳语参考句 ID | string / nullable<br>project | `null` | — | Always |
| `skip_japanese_fillers`<br>跳过纯语气词 | boolean<br>project | `true` | — | Always |
| `reference_padding_seconds`<br>参考音频边缘扩展 | number<br>project | `0.0` | ≥0.0; ≤2.0 | Always |
| `random_seed`<br>随机种子 | integer<br>project | `20260722` | ≥0 | Always |
| `tts_device_selection_version`<br>tts_device_selection_version | integer<br>global | `0` | ≥0 | Always |

## 混音与空间跟随

| 键 / 界面名称 | 类型 / 范围归属 | 默认值 | 范围 / 可选值 | 显示条件 |
|---|---|---|---|---|
| `separation_mix_mode`<br>成品 | string<br>project | `bilingual` | bilingual, replace | Always |
| `separation_keep_original`<br>回填哪些 | string<br>project | `none` | none, unvoiced, manual | separation_mix_mode in ["replace"] |
| `separation_keep_ids`<br>句子编号 | string<br>project | 空 | — | separation_mix_mode in ["replace"] |
| `separation_keep_padding_ms`<br>前后多留 | number<br>project | `40.0` | ≥0; ≤500 | separation_mix_mode in ["replace"] |
| `spatial_rtf_enabled`<br>空间跟随 | boolean<br>project | `true` | — | Always |
| `spatial_rtf_strength`<br>强度 | number<br>project | `1.0` | ≥0; ≤1 | spatial_rtf_enabled in [true] |
| `spatial_rtf_level_strength`<br>远近变化强度 | number<br>project | `0.7` | ≥0; ≤1 | spatial_rtf_enabled in [true] |
| `spatial_rtf_color_strength`<br>音色染色强度 | number<br>project | `0.35` | ≥0; ≤1 | spatial_rtf_enabled in [true] |
| `spatial_rtf_fft_size`<br>FFT 窗口 | integer<br>project | `0` | 0, 1024, 2048, 4096, 8192 | spatial_rtf_enabled in [true] |
| `spatial_rtf_hop_divisor`<br>FFT 步长除数 | integer<br>project | `8` | 4, 8, 16 | spatial_rtf_enabled in [true] |
| `spatial_rtf_block_seconds`<br>内存分块 | number<br>project | `10.0` | ≥1; ≤30 | spatial_rtf_enabled in [true] |
| `spatial_rtf_vocal_weighting`<br>空间线索只参考人声（需开启人声分离） | boolean<br>project | `true` | — | spatial_rtf_enabled in [true] |
| `chinese_dubbing_offset_ms`<br>整体偏移 | integer<br>project | `500` | ≥-30000; ≤30000 | Always |
| `chinese_max_auto_speed`<br>最多加速到 | number<br>project | `1.4` | ≥1.0; ≤4.0 | Always |
| `chinese_dubbing_timing_mode`<br>配音比原句长时 | string<br>project | `fit_then_shift` | fit_window, sequential, fit_then_shift | Always |
| `chinese_gain_db`<br>处理后整体微调 | number<br>project | `0.0` | ≥-40.0; ≤20.0 | Always |
| `normalize_chinese_loudness`<br>音量处理方式 | boolean<br>project | `true` | — | Always |
| `match_source_loudness`<br>跟随对应原声 | boolean<br>project | `true` | — | Always |
| `chinese_relative_loudness_db`<br>相对原声 | number<br>project | `-4.0` | ≥-24.0; ≤24.0 | Always |
| `chinese_min_active_rms_dbfs`<br>最安静不低于 | number<br>project | `-42.0` | ≥-60.0; ≤-20.0 | Always |
| `chinese_target_active_rms_dbfs`<br>最响不超过 / 统一到 | number<br>project | `-30.0` | ≥-50.0; ≤-16.0 | Always |
| `chinese_max_loudness_boost_db`<br>每句最多提升 | number<br>project | `12.0` | ≥0.0; ≤30.0 | Always |
| `chinese_line_peak_dbfs`<br>单句峰值上限 | number<br>project | `-6.0` | ≥-20.0; ≤-1.0 | Always |
| `chinese_stem_peak_dbfs`<br>配音轨峰值上限 | number<br>project | `-3.0` | ≥-12.0; ≤-0.1 | Always |
| `chinese_fade_ms`<br>句首句尾淡入淡出 | number<br>project | `8.0` | ≥0.0; ≤100.0 | Always |
| `replacement_chinese_gain_db`<br>完全配音版额外增益 | number<br>project | `0.0` | ≥-40.0; ≤20.0 | separation_mix_mode in ["replace"] |
| `replacement_normalize_chinese_loudness`<br>完全配音版音量处理 | boolean<br>project | `true` | — | separation_mix_mode in ["replace"] |
| `replacement_match_source_loudness`<br>跟随对应原声 | boolean<br>project | `true` | — | Always |
| `replacement_chinese_relative_loudness_db`<br>完全配音版相对原声 | number<br>project | `0.0` | ≥-24.0; ≤24.0 | separation_mix_mode in ["replace"] |
| `replacement_chinese_min_active_rms_dbfs`<br>最安静不低于 | number<br>project | `-42.0` | ≥-60.0; ≤-20.0 | Always |
| `replacement_chinese_target_active_rms_dbfs`<br>最响不超过 / 统一到 | number<br>project | `-20.0` | ≥-50.0; ≤-16.0 | Always |
| `replacement_chinese_max_loudness_boost_db`<br>每句最多提升 | number<br>project | `12.0` | ≥0.0; ≤30.0 | Always |
| `replacement_chinese_line_peak_dbfs`<br>单句峰值上限 | number<br>project | `-6.0` | ≥-20.0; ≤-1.0 | Always |
| `replacement_chinese_stem_peak_dbfs`<br>配音轨峰值上限 | number<br>project | `-3.0` | ≥-12.0; ≤-0.1 | Always |
| `replacement_chinese_fade_ms`<br>句首句尾淡入淡出 | number<br>project | `8.0` | ≥0.0; ≤100.0 | Always |
| `replacement_scope`<br>原人声去除范围 | string<br>project | `dubbed_speech` | dubbed_speech, all_vocals | separation_mix_mode in ["replace"] |
| `replacement_dubbing_offset_ms`<br>完全配音版的配音偏移（毫秒） | integer<br>project | `0` | ≥-30000; ≤30000 | separation_mix_mode in ["replace"] |
| `replacement_max_auto_speed`<br>完全配音版的最大自动加速 | number<br>project | `1.25` | ≥1.0; ≤4.0 | separation_mix_mode in ["replace"] |
| `replacement_timing_mode`<br>完全配音版：配音比原句长时 | string<br>project | `fit_then_shift` | fit_then_shift, fit_window, sequential | separation_mix_mode in ["replace"] |
| `replacement_shorten_long_lines`<br>配音太长时先缩短译文，再重配 | boolean<br>project | `true` | — | separation_mix_mode in ["replace"] |
| `replacement_voice_match_strength`<br>配音音色贴合原声的强度 | number<br>project | `0.85` | ≥0.0; ≤1.0 | separation_mix_mode in ["replace"] |
| `replacement_bandwidth_extension`<br>补全配音缺少的高频（气声、齿音） | boolean<br>project | `true` | — | separation_mix_mode in ["replace"] |
| `replacement_noise_fill`<br>替换处补回原录音的底噪 | boolean<br>project | `true` | — | separation_mix_mode in ["replace"] |
| `replacement_residual_suppression`<br>替换窗口内高人声频段残差抑制强度 | number<br>project | `0.0` | ≥0.0; ≤1.0 | separation_mix_mode in ["replace"] |
| `replacement_residual_asr_check`<br>混音后用识别模型检查残留原声 | boolean<br>project | `false` | — | separation_mix_mode in ["replace"] |
| `replacement_whisper_match`<br>原声是耳语时把配音转成气声（实验） | number<br>project | `0.65` | ≥0.0; ≤1.0 | separation_mix_mode in ["replace"] |
| `chinese_channel_routing`<br>多声道时配音放在 | string<br>project | `auto` | auto, all | Always |
| `mix_peak_protection`<br>成品峰值保护 | boolean<br>project | `true` | — | Always |
| `mix_peak_limit_dbfs`<br>峰值上限 | number<br>project | `-1.0` | ≥-6.0; ≤-0.1 | Always |
| `mix_output_mode`<br>保存哪些音频 | string<br>project | `both` | both, mixed, stem | Always |
| `export_audio`<br>导出内容 | boolean<br>project | `true` | — | Always |
| `export_subtitles`<br>字幕 | string<br>project | `bilingual` | bilingual, zh, source, none | Always |

## 字幕

| 键 / 界面名称 | 类型 / 范围归属 | 默认值 | 范围 / 可选值 | 显示条件 |
|---|---|---|---|---|
| `subtitle_timeline`<br>时间 | string<br>project | `source` | source, dubbing | Always |
| `subtitle_max_chars_per_line`<br>每行最多 | integer<br>project | `22` | ≥8; ≤500 | Always |
| `subtitle_min_duration_seconds`<br>最短显示 | number<br>project | `1.0` | ≥0.2; ≤10.0 | Always |
| `subtitle_max_cps`<br>每秒最多 | number<br>project | `18.0` | ≥5.0; ≤40.0 | Always |

## 通用

| 键 / 界面名称 | 类型 / 范围归属 | 默认值 | 范围 / 可选值 | 显示条件 |
|---|---|---|---|---|
| `projects_root`<br>作品文件夹 | string<br>global | 空 | — | Always |
| `huggingface_endpoint`<br>Hugging Face 端点 | string<br>global | 空 | — | Always |
| `pypi_index_url`<br>Python 软件源 | string<br>global | 空 | — | Always |
| `ui_language`<br>界面语言 | string<br>global | `zh` | ^(zh&#124;en)$; zh, en | Always |
| `ui_mode`<br>界面显示在 | string<br>global | `window` | ^(window&#124;browser)$; window, browser | Always |
| `ui_theme`<br>主题 | string<br>global | `system` | ^(system&#124;light&#124;dark)$; system, light, dark | Always |
| `ui_notifications`<br>完成时通知 | boolean<br>global | `true` | — | Always |
| `default_stop_after`<br>停在 | string<br>global | `translate` | ^(analyze&#124;translate&#124;export)$; analyze, translate, export | Always |
| `open_browser`<br>启动时自动打开浏览器 | boolean<br>global | `true` | — | ui_mode in ["browser"] |
| `download_source`<br>下载来源 | string<br>global | `modelscope` | ^(modelscope&#124;original)$; modelscope, original | Always |
| `onboarding_completed`<br>onboarding_completed | boolean<br>global | `false` | — | Always |
| `asr_upgrade_prompt_dismissed`<br>asr_upgrade_prompt_dismissed | boolean<br>global | `false` | — | Always |

## 批量

| 键 / 界面名称 | 类型 / 范围归属 | 默认值 | 范围 / 可选值 | 显示条件 |
|---|---|---|---|---|
| `autoflow_output_folder_name`<br>成品文件夹名称 | string<br>global | `AutoFlow输出` | — | Always |
| `autoflow_default_mode`<br>默认格式 | string<br>global | `video_normal` | audio, video_normal, video_harmonized | Always |
| `autoflow_default_layout`<br>默认多轨方式 | string<br>global | `merged` | merged, separate, both | Always |
| `autoflow_default_content`<br>默认成品 | string<br>global | `both` | both, dubbing, replacement, source_subtitles, subtitles | Always |
| `autoflow_include_bonus`<br>包含特典、样本和 Free Talk | boolean<br>global | `false` | — | Always |
| `autoflow_background_policy`<br>默认视频画面 | string<br>global | `auto` | auto, black | Always |
| `autoflow_embed_subtitles`<br>默认把字幕烧进视频 | boolean<br>global | `true` | — | Always |
| `autoflow_subtitle_language`<br>默认字幕语言 | string<br>global | `bilingual` | bilingual, source, zh | Always |
| `autoflow_subtitle_naming`<br>文件命名 | string<br>global | `original` | original, standard, custom | Always |
| `autoflow_subtitle_custom_name`<br>自定义名称 | string<br>global | `字幕` | — | Always |
| `autoflow_original_hard_subtitles`<br>原声视频也烧字幕 | boolean<br>global | `false` | — | Always |
| `autoflow_timestamp_footer_position`<br>附加文字位置 | string<br>global | `after` | before, after | Always |
| `autoflow_translate_work_title`<br>翻译作品文件夹名称 | boolean<br>global | `true` | — | Always |
| `autoflow_translate_track_titles`<br>翻译音轨标题 | boolean<br>global | `true` | — | Always |
| `autoflow_reference_wait_enabled`<br>选音色参考时等我确认 | boolean<br>global | `true` | — | Always |
| `autoflow_reference_wait_seconds`<br>最多等 | integer<br>global | `60` | ≥1; ≤3600 | Always |
| `autoflow_preferred_audio_formats`<br>有多种音频格式时 | string<br>global | `wav,flac,ape,m4a,mp3` | — | Always |
| `autoflow_harmonized_volume_reduction_db`<br>原声降低 | number<br>global | `10.0` | ≥0.0; ≤60.0 | Always |
| `autoflow_harmonized_delay_minutes`<br>原声、配音和字幕整体延后 | number<br>global | `20.0` | ≥0.0; ≤1440.0 | Always |
| `autoflow_timestamp_footer`<br>附加文字 | string<br>global | `双语音声制作器：BV1f43G6YEov<br>内嵌字幕和配音为本地 AI 生成，内容仅供参考。<br>仅供日语学习，有能力请购买正版支持。` | — | Always |
| `batch_failure_budget_count`<br>单个作品最多允许失败句数（下限） | integer<br>global | `3` | ≥0; ≤1000 | Always |
| `batch_failure_budget_percent`<br>单个作品允许失败的比例 | number<br>global | `2.0` | ≥0.0; ≤100.0 | Always |

