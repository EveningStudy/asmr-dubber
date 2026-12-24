"""What the checks before a batch can say.

Every message is a fixed template filled with ``{name}`` values.  The templates are
also keys of the English catalog, so the page can translate a message it receives;
``TEMPLATES`` lists them for the test that keeps both in step.
"""

from ..gpu_usage import VRAM_BUSY

TITLES = (
    "磁盘空间",
    "显存",
    "翻译服务",
    "识别模型",
    "配音模型",
    "人声分离模型",
    "所需模型",
    "配音检查",
)
DISK_SUBTITLES = "这次只处理字幕，占用很小。"
DISK_FAIL = (
    "{drive} 剩余 {free}，预计需要约 {need}（{count} 个作品、约 {hours} 小时音频）。"
    "请清理磁盘，或把输出换到空间更大的位置。"
)
DISK_TIGHT = (
    "{drive} 剩余 {free}，预计需要约 {need}（{count} 个作品、约 {hours} 小时音频），空间比较紧张。"
)
DISK_OK = "够用（{count} 个作品、约 {hours} 小时音频，预计约 {need}）。"
VRAM_NONE = "这次不需要 GPU。"
VRAM_ONLINE = "所选后端是在线服务或不需要独立显存。"
VRAM_CPU = "没有检测到可用的 NVIDIA 显卡，{backend} 将用 CPU 运行，会非常慢。"
VRAM_NO_GPU = "{backend} 需要 NVIDIA 显卡（至少 {minimum} GB 显存），但没有检测到可用的显卡。"
VRAM_LOW = (
    "{backend} 至少需要 {minimum} GB 显存，当前显卡 {gpu} 只有 {have} GB。"
    "请换用更轻的后端或在线服务。"
)
VRAM_TIGHT = (
    "{backend} 建议 {recommended} GB 显存，当前 {have} GB，可能偏慢，建议关闭其他占用显存的程序。"
)
VRAM_OK = "{gpu} {have} GB，够用。"
TRANSLATION_NONE = "这次不需要翻译。"
TRANSLATION_NO_KEY = "{provider} 尚未保存 API Key；请前往设置 → 在线服务。"
TRANSLATION_KEY_ONLY = "{provider} 的 Key 已设置（未联网测试）。"
TRANSLATION_FAIL = "{provider} 的最小测试请求失败：{reason}。请检查 Key、额度和网络后再开始。"
TRANSLATION_OK = "{provider} 测试请求通过。"
TRANSLATION_NO_MODEL = "翻译模型还没有下载，请先到“设置 → 模型”里下载。"
TRANSLATION_LOCAL_OK = "在本机翻译，模型已就绪。"
MODELS_NONE = "这次不需要识别或配音模型。"
MODELS_UNKNOWN = "未知的后端：{backend}。"
MODELS_MISSING = "{backend}：{state}{detail}。请先到“设置 → 模型”安装或修复。"
MODELS_PARTIAL = "{backend}：{state}{detail}。"
MODELS_OK = "{backend}：{state}。"
DUB_CHECK_MISSING = "模型还没有下载，读错的句子不会自动重配。可在“设置 → 模型”里下载。"
SEPARATION_EXTERNAL = "使用外部分离服务。"
SEPARATION_ERROR = "无法检查分离模型：{reason}"
SEPARATION_OK = "{model} 已就绪。"
SEPARATION_MISSING = (
    "完全配音版需要人声分离，但分离环境或模型还没有安装。请先到“设置 → 模型”安装，或改选“双语版”。"
)
CHECK_BROKEN = "这项检查没能完成：{reason}"
TEMPLATES = (
    *(DISK_SUBTITLES, DISK_FAIL, DISK_TIGHT, DISK_OK),
    *(VRAM_NONE, VRAM_ONLINE, VRAM_CPU, VRAM_NO_GPU, VRAM_LOW, VRAM_TIGHT, VRAM_OK, VRAM_BUSY),
    *(TRANSLATION_NONE, TRANSLATION_NO_KEY, TRANSLATION_KEY_ONLY, TRANSLATION_FAIL, TRANSLATION_OK),
    *(TRANSLATION_NO_MODEL, TRANSLATION_LOCAL_OK),
    *(MODELS_NONE, MODELS_UNKNOWN, MODELS_MISSING, MODELS_PARTIAL, MODELS_OK),
    DUB_CHECK_MISSING,
    *(SEPARATION_EXTERNAL, SEPARATION_ERROR, SEPARATION_OK, SEPARATION_MISSING, CHECK_BROKEN),
)
