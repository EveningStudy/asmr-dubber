中文 | [English](CHANGELOG.en.md)

# 更新日志

ASMR Dubber 各版本的重要变更记录在此文件中。

## [3.0.4] - 2026-12-15

### MOSS 运行状态与生成速率可观测性
- **MOSS 显存与速率诊断输出**（`moss_worker.py`、`asr_moss_runner.py`、`controls.en.json`）：模型加载完成后在界面进度与应用日志中报告实际运行设备（真实 GPU 型号与初始显存占用，或 CPU），每生成 64 个 Token 附带近期解码速率（`tok/s`，排除 Prefill 耗时），推理结束后将加载显存、峰值显存、Token 总数与耗时写入主日志以便事后排查；每个分块结束后及时释放中间张量。

## [3.0.3] - 2026-12-07

### 新增 Cohere Transcribe 2.0 识别后端、字幕换行与图标更新
- **新增 Cohere Transcribe 2.0（日/英/中）独立识别后端**（`cohere_transcribe.py`、`cohere_manifest.json`、`cohere_worker.py`、`asr_cohere_runner.py`、`model_registry.py`、`runtime_installers.py`）：
  - 在独立 Transformers 5 运行环境中运行 2.15B 模型（Apache 2.0），与主环境完全隔离；模型页支持一键下载与连同独立环境卸载，优先从 ModelScope 拉取固定 SHA-256 快照与预构建纯 Python `transformers` wheel，失败自动回退官方源。
  - 修复上游 `CohereAsrV2Processor._split_words` 对 CJK UTF-8 byte-fallback 汉字逐字节解码导致的 10ms 时间戳丢字问题，无需额外加载 Qwen3-ForcedAligner；日语自动结合 ASMR VAD（默认 15s 分组）、轻声提拉与纯吐息段保留，并在单段出现重复循环时自动重试抑制解码。
- **中文字幕数字不断行**：中文字幕换行时尽量保持能放入一行的小数和科学计数法完整；超出行宽的数字仍按原规则断开。
- **应用图标与 README 视觉更新**：替换为新版「丝绒晚樱」图标（含 Windows 启动器图标与全套中英文截图）。

## [3.0.2] - 2026-11-22

### 自动音色参考与完全配音音质修复
- **自动参考选句防气声摇篮曲 / 拖长音误选**（`voice_reference.py`、`separation.py`、`pipeline.py`、`tts.py`、`services/project_audio.py`）：`pick_reference_sentence` 扩大初选范围至 48 句、收敛理想时长至 `5.5–9.5 s`，新增语速密度与拖长符号（`・`/`ー`/`…`）评分、`500–2500 Hz` 声带闭合共振峰丰富度评分（按有声度门控）以及有声度 `0.65–0.93` 平台惩罚，避免把贴麦纯气声哼唱或摇篮曲当成主参考导致整片配音沙哑发虚；开启人声分离且已有 `vocals.wav` 缓存时同步按人声纯净度打分，并让多说话人选句对齐语速密度评分。
- **完全配音版耳语转气声增加原声门限**（`audio_dsp.py`、`stem_cache.py`）：`_VoiceMatcher.apply` 为 `replacement_whisper_match` 新增平滑原声耳语门限（`voiced_ratio < 0.45` 起生效、`<= 0.20` 满强度），不再因中文配音实声比例略高于正常日语对话而向普通台词注入随机相位嘶哑噪声；递增 `stem_cache` 版本至 `6`。

## [3.0.1] - 2026-11-21

### 8 GB 显存配音优化与故障提示
- **IndexTTS2 低显存启动与自动 CPU 卸载**（`indextts2_worker.py`）：按需懒加载 `QwenEmotion`（约 1.11 GiB）、GPT 在 CPU 先转半精度后再入 GPU，并在 `<= 9.5 GiB` 总显存或 `<= 7.0 GiB` 可用显存设备上自动将 `w2v-bert-2.0`（约 2.16 GiB）放至 CPU 推理，初始显存占用降至约 `2.89 GiB`。
- **Windows 显存分配与弹窗收敛**：Windows 下自动设置 `PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:128`；批处理初始化失败且零产出时抛出单次明确诊断并附 Windows 页面文件检查建议，不再误标全部句子；前端 `.toast` 限制最大高度并支持内部滚动。

### 安装体验、8 GB 转录进度与首页管理
- **Windows 进阶依赖包导入**：跳过重复 2.9 GiB 压缩包 SHA-256 校验、优先同盘移动合并、开启无缓冲输出与阶段进度提示，并在进入导入/校验阶段时重置进度条，解决 UI 停在 `100%` 假死的问题。
- **8 GB 转录卡 `0%` 修复**：为分析音轨提取、Whisper / Anime-Whisper / Kotoba / 对齐器加载及 MOSS 分块补全心跳与 `local_files_only` 离线报错，新增低显存识别批大小限制。
- **首页「打开项目文件夹」**：首页「最近」旁新增按钮（目录未创建时自动新建），明确提示直接删除对应项目文件夹即可完整删项而不影响原音视频。

### 多说话人第一阶段（双耳声像与分角色选音色）
- **双耳声像特征与基础人数设置**：`diarization.py` 新增左右声道 ILD 与一致度特征以提升左右耳双人音声分离效果，同时保持单人左右耳移动不断裂；第 1 步基础面板直接露出 `asr_speaker_count`。
- **独立「说话人」列、筛选与第 3 步音色卡片**：句子表将 `说话人` 拆成独立列并提供行内下拉切换、`+ 新增…`、筛选与可撤销批量设定；第 3 步新增「按说话人指定参考音色」面板与 `/api/projects/speaker-reference` 接口，可分别为每个角色试听、固定项目句或绑定外部参考音频。
- **README**：更新中英文 README 素材 3 的双语版与完全替换版试听视频。

## [3.0.0] - 2026-11-20

### 完全配音版 3.0 与音频引擎
- **完全配音版推荐 IndexTTS-2.5，自有 IndexTTS2 Worker**：“完全配音版”预设在已安装 IndexTTS-2.5 时自动切换到它（未安装则提示）。新增独立 `indextts2_worker.py` 并升级 `indextts25_worker.py`，支持原生 S2Mel 目标时长控制（`tts_fit_source_duration`）、`--daemon` 常驻 JSONL 协议与多候选可复现种子。在 7 段评测素材上，起点偏差中位数降至 `38.0 ms`（`p95 = 107.6 ms`），需加速超过 `1.1×` 的句子降至 `8%`。
- **变速仍用 FFmpeg `atempo`，并支持放慢**：生成时贴合原句时长后，需要变速的句子已很少；剩下的用 `atempo` 处理（`0.90×` 放慢至 `1.25×` 加速）。盲听中它比内置相位锁定声码器更干净。
- **正常/耳语双音色锚点与声学贴合**：项目自动分别挑选正常发声和耳语参考锚点（`tts_dual_voice_anchor`）；音色匹配（`voice_match.py`）合并为单次 STFT 处理，含仅针对有声谐波的气声化转换（`replacement_whisper_match = 0.65`）与 `60–260 Hz` 近讲低频贴合。
- **读音复听与残留识别质检闭环**：新增可选的目标语语音识别复听检查（`tts_asr_quality_check`，含普通话音节近似容错与自动重做退避；两次重试仍不达标时保留字错率最低的一版），以及混音后替换窗口内的日语残留识别（`replacement_residual_asr_check`）与人声频段维纳残差抑制（`replacement_residual_suppression`）。
- **双语版空间一致性提升**：多片段空间参考估计与双耳功率响度对齐使双语版耳间声级误差（`ild_error_db`）从 `15.53 dB` 降至 `3.39 dB`，双耳时间差误差从 `0.72 ms` 降至 `0.22 ms`。
- **音色克隆参考改回 16 kHz，消除破音**：全带宽参考会把原声里的气声和口水音带进 IndexTTS，盲听中出现破音、电音；新项目默认 `reference_audio_mode = "legacy"`（16 kHz 单声道）。这样合成的配音 8 kHz 以上是空的，“补全高频”的重建增益提高 2 dB（抵消双耳渲染削掉的高频），评测中 8–12 kHz 与原声相差从 −2.1 dB 缩小到 −0.1 dB。已有项目保留原设置。
- **完全配音版响度按单声道功率对齐**：此前按左右声道功率之和计算原句响度，替换后的配音整体比原声响约 3 dB；现在逐句与原声持平。

### 多说话人区分与分角色配音
- **本地多说话人分割（`asr_diarize_speakers`）**：新增 CPU 端纯 PyTorch `CAMPPlus` 说话人嵌入提取（`campplus.py`，不占显卡显存）与轮廓系数引导的层次余弦聚类（`diarization.py`），支持 MOSS 跨分块说话人拼接。
- **分角色音色克隆与界面微调**：多人项目自动为每位说话人（`S01`、`S02` 等）分别挑选正常与耳语锚点，并在翻译上下文中附带说话人标记；表格内可逐句修改说话人编号。

### 句子编辑器、翻译预算与桌面体验
- **虚拟滚动句子表与交互式迷你波形**：用虚拟滚动取代每页 50 行翻页（上千句流畅滚动），新增逐行独立的原声片段（`▶`）与配音（`▶`）一键试听、带起止拖拽手柄的迷你波形、键盘工作流（`↑/↓` 选句、空格试听、回车编辑）以及 `Ctrl+Z` / `Ctrl+Y` 撤销重做。
- **时长预算翻译、压缩、按要求改译与读音词典**：新增按句时长预算（`translation_length_budget`）、自动与一键压缩过长译文、按要求改译提议审阅、单句多候选配音（`+3`），以及项目级读音词典与中文数字/百分比读法展开（`tts_pronunciation_glossary`、`tts_spoken_normalization`）。
- **本机大文件免复制与程序生命周期**：新增仅限本机访问的原生文件选择（`files/media`）与同盘视频文件的硬链接建项（音频仍复制一份，原文件被标签软件改动也不影响项目）、增量任务轮询（`tasks/poll`）、单行保存 I/O 加速、首次启动向导、质量与成品类型预设、全局任务面板，以及左下角“退出程序”按钮。
- **存储占用一目了然、缺 DLL 直接点名**：“设置 → 存储”按大小列出项目、模型、各后端运行环境（此前未计入，常有几十 GB）、程序主环境、缓存和离线模型包，每项可直接打开文件夹；在“模型”页删除 IndexTTS 会连同它约 9 GB 的运行环境一起删除；“检查运行环境”会读取后端文件的依赖，写出具体缺哪个 DLL 及补法（VC++ 运行库、Windows 媒体功能、NVIDIA 驱动）。识别按钮首次显示“开始识别”，重新识别前先确认；翻译步骤可一键去导出字幕、不配音。

### 批量引擎、数据模型 v4 与国内镜像
- **批量进程内执行与常驻模型池**：AutoFlow 批量队列在进程内直接调用流水线函数（`inprocess_pipeline.py`），配合常驻识别会话与常驻 IndexTTS 守护进程池（`tts_daemon.py`），识别和配音模型在整个队列只加载一次（实测 10 个作品时加载约占总时长 10%–14%）；移除 `autoflow/` 中所有交互式 `input()` 与裸 `print()`。批量输出文件夹统一命名为 `完全配音版`（已有的旧 `替换配音版` 成品仍兼容续跑与复用）。
- **项目文件 Schema v4 与代码模块化**：项目清单升级为 `PROJECT_SCHEMA_VERSION = 4`（`Sentence.target_text` 保留 `zh_text` 兼容属性、`SentenceStatus` 枚举、结构化 `error_code` 与解决提示、`ProjectSettings` 分组子模型）；全部源码文件拆分至 `<= 800` 行（`frontend/*.js` 与 `services/*.py` `<= 500` 行）。
- **升级识别模型提醒**：从 2.x 升级且全局日语识别模型仍为 Faster-Whisper / Parakeet / Kotoba-Whisper 时，启动会弹出一次提示，可一键切换到 `anime-whisper`（未安装时自动跳转下载）或保持原设置不再提示。
- **ModelScope 国内镜像扩充**：新增 `anime-whisper`、`qwen3-asr-1.7b` 与 `qwen3-asr-1.7b-ja-anime-galgame` 离线模型包国内镜像。

### 处理速度参考（RTX 5070 Ti Laptop GPU，12 GB 显存）
实测“处理耗时 / 源音频时长”（越小越快）：
- **10 个作品无人值守批量**（共约 9 分钟音频，完全配音版，IndexTTS2）：约 19 分钟，整体约 `2.1×`；10 个作品全部完成。识别和配音模型在整个队列只加载一次，模型加载约占总时长 `10%–14%`（人声分离仍按作品各加载一次）。
- **人声分离**（`Mel-Band RoFormer`）：首次约 `0.25×`；同一项目再次导出时复用。
- **语音识别**（`Faster-Whisper large-v2`）：约 `0.25×`。
- **音色克隆配音**：约为配音句总时长的 `2×`，IndexTTS2 与 IndexTTS-2.5 相近；常驻进程首次加载约 30 秒。
- 翻译取决于所选服务商，混音与音色贴合只占几秒。

### 从 2.2.x / 2.3 升级与旧项目兼容
- `2.2.x` 与 `2.3` 生成的项目（`schema_version = 3`）可直接在 `3.0.0` 中打开、继续翻译、混音和导出；回归测试用的是 2.2.1 原版代码生成的项目。
- 首次保存时自动在项目 `backups/` 下写入原文件备份（`project-schema-v3-*.json`），并升级为 `schema_version = 4`（句子的 `zh_text` 改名为 `target_text`）。升级后的项目不能再用 2.x 打开；要退回旧版，请用这份备份。
- 旧项目自动保留原有的参考音频与停顿/数字处理设置（`reference_audio_mode = "legacy"`、`tts_normalize_pauses = false`、`tts_fit_source_duration = false`、`tts_dual_voice_anchor = false`、`tts_spoken_normalization = false`），**已有配音缓存 100% 继续有效，不会被迫重新合成**。

## [2.2.1] - 上一正式版
- 见 [v2.2.1 发布说明](https://github.com/EveningStudy/asmr-dubber/releases/tag/v2.2.1)；更早的版本见 GitHub Releases。
