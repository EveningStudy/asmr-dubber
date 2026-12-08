from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ModelKind = Literal["asr", "tts"]
RuntimeKind = Literal["builtin", "optional_python", "http", "command"]
InstallerKind = Literal["python-extra", "isolated"]
SupportLevel = Literal["verified", "supported", "experimental", "community"]
DeviceKind = Literal["cpu", "cuda", "rocm", "mps"]
BatchStrategy = Literal["none", "native_list", "internal_chunks", "request_concurrency"]
ProgressStrategy = Literal["none", "per_item", "streamed_process"]


SUPPORT_LEVEL_LABELS: dict[SupportLevel, str] = {
    "verified": "已验证",
    "supported": "支持",
    "experimental": "实验性",
    "community": "社区适配",
}

CLONE_MODE_LABELS: dict[str, str] = {
    "stable_reference": "统一声纹，仅音色参考（推荐）",
    "reference_only": "逐句参考",
}


@dataclass(frozen=True)
class ExecutionCapabilities:
    """Performance/lifecycle contract used by adapters and the settings UI."""

    batch_strategy: BatchStrategy = "none"
    quality_sensitive_batch: bool = False
    reusable_reference_conditioning: bool = False
    progress_strategy: ProgressStrategy = "per_item"
    persistent_session: bool = False


@dataclass(frozen=True)
class ModelBackend:
    id: str
    label: str
    kind: ModelKind
    runtime: RuntimeKind
    default_model: str
    models: tuple[str, ...]
    help: str
    setup: str
    default_voice: str = ""
    voices: tuple[str, ...] = ()
    reference_audio: bool = False
    reference_text: Literal["unused", "optional", "required"] = "unused"
    style_reference: bool = False
    clone_modes: tuple[str, ...] = ("stable_reference", "reference_only")
    api_key: bool = False
    tested_default: bool = False
    support_level: SupportLevel = "experimental"
    platforms: tuple[str, ...] = ("windows", "linux")
    devices: tuple[DeviceKind, ...] = ("cpu", "cuda")
    minimum_vram_gb: float | None = None
    recommended_vram_gb: float | None = None
    disk_gb: float | None = None
    installer: InstallerKind | None = None
    python_extra: str | None = None
    homepage: str = ""
    execution: ExecutionCapabilities = ExecutionCapabilities()

    @property
    def support_label(self) -> str:
        return SUPPORT_LEVEL_LABELS[self.support_level]

    @property
    def execution_label(self) -> str:
        batch_labels = {
            "none": "逐项",
            "native_list": "原生批处理",
            "internal_chunks": "内部切块批处理",
            "request_concurrency": "服务请求并发",
        }
        parts = [batch_labels[self.execution.batch_strategy]]
        if self.execution.quality_sensitive_batch:
            parts.append("增大批量可能产生细微结果差异")
        if self.execution.reusable_reference_conditioning:
            parts.append("可复用声纹条件")
        if self.execution.persistent_session:
            parts.append("支持常驻会话扩展")
        return "；".join(parts)


ASR_BACKENDS: dict[str, ModelBackend] = {
    "cohere_transcribe_2": ModelBackend(
        id="cohere_transcribe_2",
        label="Cohere Transcribe 2.0（日/英/中）",
        kind="asr",
        runtime="command",
        default_model="CohereLabs/cohere-transcribe-2.0",
        models=("CohereLabs/cohere-transcribe-2.0",),
        help=(
            "Cohere 2B 多语言语音识别与 10ms 词级对齐模型（Apache 2.0），"
            "独立 Transformers 5 环境；日语自动搭配 ASMR VAD 与轻声提拉，速度快、抗噪强。"
        ),
        setup="在模型页下载；优先 ModelScope，失败后回退官方固定快照。",
        installer="isolated",
        support_level="experimental",
        devices=("cpu", "cuda"),
        minimum_vram_gb=5,
        recommended_vram_gb=6,
        disk_gb=8,
        homepage="https://huggingface.co/CohereLabs/cohere-transcribe-2.0",
        execution=ExecutionCapabilities(
            batch_strategy="internal_chunks", progress_strategy="streamed_process"
        ),
    ),
    "moss_transcribe_diarize": ModelBackend(
        id="moss_transcribe_diarize",
        label="MOSS-Transcribe-Diarize 0.9B（日/英/中）",
        kind="asr",
        runtime="command",
        default_model="OpenMOSS-Team/MOSS-Transcribe-Diarize",
        models=("OpenMOSS-Team/MOSS-Transcribe-Diarize",),
        help="多语言转写、时间戳与说话人标签。独立 Transformers 5 环境；说话人编号仅在分块内有效。",
        setup="在模型页下载；优先 ModelScope，失败后回退官方固定快照。",
        installer="isolated",
        support_level="experimental",
        disk_gb=8,
        recommended_vram_gb=6,
        homepage="https://github.com/OpenMOSS/MOSS-Transcribe-Diarize",
        execution=ExecutionCapabilities(
            batch_strategy="internal_chunks", progress_strategy="streamed_process"
        ),
    ),
    "generic_asr_api": ModelBackend(
        id="generic_asr_api",
        label="通用 ASR API（OpenAI-compatible）",
        kind="asr",
        runtime="http",
        default_model="whisper-1",
        models=("whisper-1",),
        help=(
            "连接兼容 /v1/audio/transcriptions 的语音识别服务。上传音频并读取 "
            "verbose_json 中的 segments；模型 ID 和附加请求参数均可自定义。"
        ),
        setup="填写 API 基础地址、模型 ID 和密钥；程序不会下载或启动服务端模型。",
        api_key=True,
        support_level="supported",
        devices=("cpu",),
        execution=ExecutionCapabilities(batch_strategy="none"),
    ),
    "parakeet_nemo": ModelBackend(
        id="parakeet_nemo",
        label="Parakeet 日语 · CrispASR（轻量）",
        kind="asr",
        runtime="command",
        default_model="grider-transwithai/parakeet-ctc-1.1b-ja::parakeet-ja-gal.nemo",
        models=(
            "grider-transwithai/parakeet-ctc-1.1b-ja::parakeet-ja-gal.nemo",
            "nvidia/parakeet-tdt_ctc-0.6b-ja",
        ),
        help="日语专用 FastConformer。默认 1.1B 质量优先，0.6B 适合低资源设备。",
        setup="在“设备与模型”页安装 CrispASR 和两款经过校验的 F16 模型。",
        tested_default=True,
        support_level="verified",
        devices=("cpu", "cuda"),
        recommended_vram_gb=6,
        disk_gb=5,
        installer="isolated",
        homepage="https://huggingface.co/grider-transwithai/parakeet-ctc-1.1b-ja",
        execution=ExecutionCapabilities(
            batch_strategy="native_list",
            progress_strategy="streamed_process",
        ),
    ),
    "qwen3_asr": ModelBackend(
        id="qwen3_asr",
        label="Qwen3-ASR",
        kind="asr",
        runtime="optional_python",
        default_model="Qwen/Qwen3-ASR-1.7B",
        models=("Qwen/Qwen3-ASR-1.7B", "jaykwok/Qwen3-ASR-1.7B-JA-Anime-Galgame"),
        help="阿里通义的识别模型，配合 Qwen3 ForcedAligner 输出逐字时间戳；"
        "另有社区的日语动画/Galgame 微调版。实验性。",
        setup="点击安装会下载两款 Qwen3-ASR 模型、时间戳对齐和 ASMR VAD（均已有国内镜像）。",
        tested_default=False,
        support_level="experimental",
        devices=("cpu", "cuda"),
        minimum_vram_gb=6,
        recommended_vram_gb=8,
        disk_gb=11,
        installer="python-extra",
        python_extra="asr-forced-aligner,asr-asmr-vad",
        homepage="https://huggingface.co/Qwen/Qwen3-ASR-1.7B",
        execution=ExecutionCapabilities(
            batch_strategy="internal_chunks",
            quality_sensitive_batch=True,
        ),
    ),
    "anime_whisper": ModelBackend(
        id="anime_whisper",
        label="anime-whisper 日语（推荐）",
        kind="asr",
        runtime="optional_python",
        default_model="litagin/anime-whisper",
        models=("litagin/anime-whisper",),
        help="在动画和游戏语音上微调的 Kotoba-Whisper，擅长耳语和成人向台词，"
        "文字准确度高于 Parakeet；先用 ASMR 专用 VAD 切段，再用 Qwen3 ForcedAligner 补"
        "逐字时间戳。需要“进阶”档位的组件，未安装时会自动改用 Parakeet。",
        setup="“进阶”档位会安装运行依赖；点击安装会下载 anime-whisper、"
        "时间戳对齐和 ASMR VAD 模型（均已有国内镜像）。",
        tested_default=True,
        support_level="supported",
        devices=("cpu", "cuda"),
        minimum_vram_gb=4,
        recommended_vram_gb=6,
        disk_gb=5,
        installer="python-extra",
        python_extra="asr-kotoba-whisper,asr-forced-aligner,asr-asmr-vad",
        homepage="https://huggingface.co/litagin/anime-whisper",
        execution=ExecutionCapabilities(
            batch_strategy="internal_chunks",
            quality_sensitive_batch=True,
        ),
    ),
    "kotoba_whisper": ModelBackend(
        id="kotoba_whisper",
        label="Kotoba-Whisper 日语",
        kind="asr",
        runtime="optional_python",
        default_model="kotoba-tech/kotoba-whisper-v2.2",
        models=(
            "kotoba-tech/kotoba-whisper-v2.2",
            "kotoba-tech/kotoba-whisper-v2.1",
            "kotoba-tech/kotoba-whisper-v2.0",
        ),
        help="日本语料蒸馏的 Whisper，适合作为 Parakeet 的质量复核模型。",
        setup="“进阶”档位会安装运行依赖和 v2.2 模型。",
        tested_default=True,
        support_level="verified",
        devices=("cpu", "cuda"),
        minimum_vram_gb=3,
        recommended_vram_gb=6,
        disk_gb=4,
        installer="python-extra",
        python_extra="asr-kotoba-whisper",
        homepage="https://huggingface.co/kotoba-tech/kotoba-whisper-v2.2",
        execution=ExecutionCapabilities(
            batch_strategy="internal_chunks",
            quality_sensitive_batch=True,
        ),
    ),
    "faster_whisper": ModelBackend(
        id="faster_whisper",
        label="Faster-Whisper（日语/英语/中文）",
        kind="asr",
        runtime="optional_python",
        default_model="large-v2",
        models=(
            "large-v2",
            "kotoba-tech/kotoba-whisper-v2.0-faster",
            "distil-large-v2",
            "large-v3",
            "large-v3-turbo",
            "medium",
            "small",
        ),
        help=(
            "CTranslate2 版 Whisper，支持日语/英语、词级时间戳和可选后端 VAD。"
            "英语项目会自动使用该后端并排除日语专用 Kotoba 模型。"
        ),
        setup="“进阶”档位会安装运行依赖和 large-v2 模型。",
        tested_default=True,
        support_level="verified",
        devices=("cpu", "cuda"),
        minimum_vram_gb=2,
        recommended_vram_gb=6,
        disk_gb=4,
        installer="python-extra",
        python_extra="asr-faster-whisper",
        homepage="https://github.com/SYSTRAN/faster-whisper",
        execution=ExecutionCapabilities(
            batch_strategy="internal_chunks",
            quality_sensitive_batch=True,
        ),
    ),
}


TTS_BACKENDS: dict[str, ModelBackend] = {
    "indextts2_5": ModelBackend(
        id="indextts2_5",
        label="IndexTTS-2.5 本地音色克隆",
        kind="tts",
        runtime="command",
        default_model="IndexTTS-2.5",
        models=("IndexTTS-2.5",),
        help=(
            "多语言零样本音色克隆，支持独立情绪参考、文字情绪、八维情绪向量、"
            "时长控制和发音标注。程序逐句复用已加载模型与参考条件。"
        ),
        setup=(
            "在“设备与模型”页安装。运行环境和模型与旧 IndexTTS2 完全隔离；"
            "使用固定 SHA-256 的 ModelScope 模型包；失败时保留断点供重试。"
        ),
        reference_audio=True,
        reference_text="unused",
        style_reference=True,
        tested_default=False,
        support_level="verified",
        devices=("cpu", "cuda"),
        minimum_vram_gb=6,
        recommended_vram_gb=10,
        disk_gb=20,
        installer="isolated",
        homepage="https://github.com/index-tts/index-tts",
        execution=ExecutionCapabilities(
            batch_strategy="native_list",
            reusable_reference_conditioning=True,
            progress_strategy="streamed_process",
            persistent_session=True,
        ),
    ),
    "indextts2": ModelBackend(
        id="indextts2",
        label="IndexTTS2 本地音色克隆（推荐）",
        kind="tts",
        runtime="command",
        default_model="IndexTTS2",
        models=("IndexTTS2",),
        help=(
            "零样本音色克隆，可把音色参考和情绪控制分开。音色参考不要求转写；"
            "可用文本情绪或情绪向量，随机采样会降低克隆一致性。"
        ),
        setup=(
            "在“设备与模型”页一键安装；也可在 Windows 运行 "
            "`./scripts/windows/install-indextts2.ps1`，Linux 运行 "
            "`bash scripts/linux/install-indextts2.sh`。程序会自动调用隔离环境；"
            "也可手工准备官方仓库和 checkpoints 后填写模型目录。"
        ),
        reference_audio=True,
        reference_text="unused",
        style_reference=True,
        tested_default=True,
        support_level="verified",
        devices=("cpu", "cuda"),
        minimum_vram_gb=6,
        recommended_vram_gb=10,
        disk_gb=20,
        installer="isolated",
        homepage="https://github.com/index-tts/index-tts",
        execution=ExecutionCapabilities(
            batch_strategy="native_list",
            reusable_reference_conditioning=True,
            progress_strategy="streamed_process",
            persistent_session=True,
        ),
    ),
    "indextts2_api": ModelBackend(
        id="indextts2_api",
        label="IndexTTS2 云端/自建 API",
        kind="tts",
        runtime="http",
        default_model="IndexTTS2",
        models=("IndexTTS2",),
        help=(
            "通过 /v1/tts 调用远程 IndexTTS2。程序以 multipart 文件发送音色参考和"
            "可选情绪参考；服务可直接返回音频，也可返回 Base64 或音频 URL。"
        ),
        setup="填写服务地址和可选 API Key；服务端需实现文档中的 IndexTTS2 JSON 合同。",
        reference_audio=True,
        reference_text="unused",
        style_reference=True,
        api_key=True,
        support_level="supported",
        devices=("cpu",),
        execution=ExecutionCapabilities(
            batch_strategy="request_concurrency",
            reusable_reference_conditioning=True,
        ),
    ),
    "generic_tts_api": ModelBackend(
        id="generic_tts_api",
        label="通用 TTS API（OpenAI-compatible）",
        kind="tts",
        runtime="http",
        default_model="tts-1",
        models=("tts-1",),
        default_voice="alloy",
        voices=("alloy",),
        help=(
            "连接兼容 /v1/audio/speech 的语音合成服务。适合不使用参考音频的云端"
            "音色；模型、音色和附加请求参数均可自定义。"
        ),
        setup="填写 API 基础地址、模型、音色和密钥；程序不会下载服务端模型。",
        api_key=True,
        support_level="supported",
        devices=("cpu",),
        execution=ExecutionCapabilities(batch_strategy="request_concurrency"),
    ),
    "gpt_sovits": ModelBackend(
        id="gpt_sovits",
        label="GPT-SoVITS 外部 API",
        kind="tts",
        runtime="http",
        default_model="GPT-SoVITS-v4",
        models=("GPT-SoVITS-v4", "GPT-SoVITS-v3", "GPT-SoVITS-v2"),
        help=(
            "连接官方 api_v2.py 的 /tts 接口。参考音频路径必须是服务端可见路径；"
            "同一台机器上的服务可直接使用；Docker/远程服务需挂载或映射参考音频路径。"
        ),
        setup="在 GPT-SoVITS 环境启动 `python api_v2.py`，默认端口 9880。",
        reference_audio=True,
        reference_text="required",
        support_level="supported",
        devices=("cpu",),
        homepage="https://github.com/RVC-Boss/GPT-SoVITS",
        execution=ExecutionCapabilities(
            batch_strategy="request_concurrency",
            reusable_reference_conditioning=True,
        ),
    ),
    "cosyvoice": ModelBackend(
        id="cosyvoice",
        label="CosyVoice 外部 API",
        kind="tts",
        runtime="http",
        default_model="Fun-CosyVoice3-0.5B",
        models=("Fun-CosyVoice3-0.5B-2512", "CosyVoice2-0.5B", "CosyVoice-300M"),
        help=(
            "连接官方 FastAPI runtime。零样本模式使用参考音频+文本；跨语言模式只用参考音频，"
            "更方便但对音色/韵律的约束方式不同。"
        ),
        setup="启动 CosyVoice `runtime/python/fastapi/server.py`，默认端口 50000。",
        reference_audio=True,
        reference_text="optional",
        support_level="supported",
        devices=("cpu",),
        homepage="https://github.com/FunAudioLLM/CosyVoice",
        execution=ExecutionCapabilities(
            batch_strategy="request_concurrency",
            reusable_reference_conditioning=True,
        ),
    ),
    "fish_speech": ModelBackend(
        id="fish_speech",
        label="Fish Speech / Fish Audio 云服务 API",
        kind="tts",
        runtime="http",
        default_model="fish-speech-1.5",
        models=("fish-speech-1.5", "s1", "speech-1.6"),
        help=(
            "面向 Fish Speech 自建 OpenAPI 或 Fish Audio 兼容服务。不同发行版接口变化较快，"
            "本工具使用 /v1/tts 的 references(audio+text) 请求格式。"
        ),
        setup="启动兼容 /v1/tts 服务；云服务请保存 API Key。",
        reference_audio=True,
        reference_text="required",
        api_key=True,
        devices=("cpu",),
        homepage="https://github.com/fishaudio/fish-speech",
        execution=ExecutionCapabilities(
            batch_strategy="request_concurrency",
            reusable_reference_conditioning=True,
        ),
    ),
    "edge_tts": ModelBackend(
        id="edge_tts",
        label="Edge TTS 在线语音（免费）",
        kind="tts",
        runtime="http",
        default_model="edge-tts",
        models=("edge-tts",),
        default_voice="zh-CN-XiaoxiaoNeural",
        voices=(
            "zh-CN-XiaoxiaoNeural",
            "zh-CN-XiaoyiNeural",
            "zh-CN-YunjianNeural",
            "zh-CN-YunxiNeural",
            "zh-CN-YunxiaNeural",
            "zh-CN-YunyangNeural",
            "en-US-AriaNeural",
            "en-US-GuyNeural",
            "en-GB-SoniaNeural",
            "en-GB-RyanNeural",
        ),
        help="无需 API Key，使用 Microsoft Edge 在线朗读服务；不支持音色克隆。",
        setup="基础依赖已包含 Edge TTS，无需另行安装模型。需要联网使用。",
        tested_default=True,
        support_level="verified",
        devices=("cpu",),
        homepage="https://github.com/rany2/edge-tts",
        execution=ExecutionCapabilities(batch_strategy="request_concurrency"),
    ),
    "mimo_tts": ModelBackend(
        id="mimo_tts",
        label="小米 MiMo TTS 云服务 API",
        kind="tts",
        runtime="http",
        default_model="mimo-v2.5-tts-voiceclone",
        models=(
            "mimo-v2.5-tts-voiceclone",
            "mimo-v2.5-tts",
            "mimo-v2.5-tts-voicedesign",
        ),
        default_voice="mimo_default",
        voices=("mimo_default", "冰糖", "茉莉", "苏打", "白桦", "Mia", "Chloe", "Milo", "Dean"),
        help=(
            "MiMo-V2.5-TTS 支持预置音色、文字设计音色和参考音频克隆。"
            "选择 voiceclone 时使用项目或外部参考音频，不需要参考文本。"
        ),
        setup="在小米 MiMo 开放平台创建 API Key；默认地址已填写。",
        reference_audio=True,
        reference_text="unused",
        api_key=True,
        support_level="supported",
        devices=("cpu",),
        homepage="https://mimo.mi.com/docs/usage-guide/speech-synthesis",
        execution=ExecutionCapabilities(
            batch_strategy="request_concurrency",
            reusable_reference_conditioning=True,
        ),
    ),
    "minimax": ModelBackend(
        id="minimax",
        label="MiniMax TTS 云服务 API",
        kind="tts",
        runtime="http",
        default_model="speech-2.8-hd",
        models=("speech-2.8-hd", "speech-2.8-turbo", "speech-2.6-hd", "speech-2.6-turbo"),
        default_voice="female-shaonv",
        voices=(
            "female-shaonv",
            "female-yujie",
            "female-chengshu",
            "female-tianmei",
            "male-qn-qingse",
            "male-qn-jingying",
            "male-qn-badao",
            "male-qn-daxuesheng",
        ),
        help=(
            "使用 MiniMax 同步语音合成接口。音色 ID 可填写系统音色，"
            "也可填写账号中已经创建的复刻或设计音色 ID。"
        ),
        setup="在 MiniMax 开放平台创建 API Key；默认地址已填写。",
        api_key=True,
        support_level="supported",
        devices=("cpu",),
        homepage="https://platform.minimaxi.com/docs/api-reference/speech-t2a-http",
        execution=ExecutionCapabilities(batch_strategy="request_concurrency"),
    ),
}


def asr_backend(backend_id: str) -> ModelBackend:
    try:
        return ASR_BACKENDS[backend_id]
    except KeyError as exc:
        raise ValueError(f"unknown ASR backend: {backend_id}") from exc


def tts_backend(backend_id: str) -> ModelBackend:
    try:
        return TTS_BACKENDS[backend_id]
    except KeyError as exc:
        raise ValueError(f"unknown TTS backend: {backend_id}") from exc
