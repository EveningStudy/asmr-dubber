中文 | [English](en/ARCHITECTURE.md)

[← 回到 README](../README.md)

# 原生界面与服务架构

用户操作见[图文手册](USER_GUIDE.md)。当前界面为原生 HTML/CSS/JS，没有前端构建工具或 Gradio 依赖。

## 调用路径

```text
Windows EXE（launcher/windows：WebView2 窗口、托盘、后台进程管理）/ scripts
  → ui.py → http_server.py → api.py / api_contract.py
  → services/（项目、设置、模型、批量、任务）
  → pipeline / asr / translation / tts / audio / autoflow
  → 项目与便携数据

frontend/*.js → JSON API → services → 核心
CLI → 核心项目流程
```

接口层校验请求与绑定服务，不实现业务流程；服务层不依赖界面库，组合核心模块和持久状态。页面用会话 token、媒体能力 URL 与 JSON 数据，服务器保持 revision/任务锁保护。

## 模块职责

| 位置 | 职责 |
|---|---|
| launcher/windows | 准备环境、启动和看护后台、独立窗口；和页面只通过 `desktop.js` 的消息（progress/notify/theme/drop/quit/restart）通信 |
| frontend/index.html/styles.css | 页面外壳、布局 |
| frontend/resume.js/desktop.js | 重载后回到原位、后台重启后续期；向窗口报告进度和通知 |
| frontend/works.js/new_work.js/batch*.js/task_panel.js | 作品列表、新建、批量队列、任务状态 |
| frontend/projects.js/project_*.js | 作品页的四步、字幕/复核弹窗、译文修改、提示和多版配音 |
| frontend/sentence_*.js/reference.js/speaker_voices.js | 句子表、单句设置、合并/拆分/插入、参考句和各说话人的声音 |
| frontend/player.js/wave.js/timing_panel.js/dub_timing.js | 播放条、波形、对轴面板；`dub_timing.js` 取每句配音实际放在哪里 |
| frontend/forms.js | 参数清单驱动表单与自动保存 |
| frontend/session.js/app.js | 会话、JSON 请求、保存队列、任务轮询、导航、本地化 |
| frontend/models.js/settings.js/wizard.js/updates.js | 模型、设置/诊断/清理页面、首次设置、更新 |
| api_contract.py/api_contracts.py/api.py | 请求类型、路由与参数校验 |
| services/parameters.py/parameter_layout.json | 参数类型/默认值/范围/分组/显示条件；与领域模型合成一份清单 |
| services/settings.py | 全局/项目范围、Key 与持久设置 |
| services/projects.py/project_* | 项目视图、编辑、阶段操作、音频参考 |
| services/project_list.py/files.py/native_dialog.py | 作品列表、本机文件选择与打开 |
| services/dub_preview.py/dub_restore.py | 对轴面板的配音排布、撤销时找回原来的配音 |
| services/gpu_usage.py/power.py | 占用显存的其他程序、任务运行时不睡眠 |
| services/review.py | 复核报告、采纳/锁定/撤销 |
| services/models.py/model_status.py | 硬件、权重/依赖状态、下载/移除/离线包 |
| services/batch*.py | 扫描、计划快照、队列、执行 |
| services/tasks.py | 启动、进度、取消、重启中断与恢复；保留 50 个已结束任务 |
| lifecycle.py/models.py/storage.py | 缓存失效、项目验证、revision、跨进程锁与原子写入 |
| indextts2_worker.py/indextts25_worker.py/gpt_batch.py | 独立环境里的配音进程；`gpt_batch.py` 把多句的语音编码放在一起解码，显存不够自动减少句数 |
| model_registry.py/runtime_manager.py | 后端能力、安装/检测合同 |

## 持久化与资源

项目拥有自己的设置；默认值只在创建时复制。密钥单独存全局，不放任务快照；项目任务结果只记录 manifest，页面重新载入项目。已消费上传清理，废弃上传过期回收。媒体注册使用规范路径映射。

安装、推理与批量受互斥保护。取消通过 token/子进程控制向下传播，核心检查点保留有效完成结果；重启将活跃任务标记 interrupted。缓存签名包括相关文本、时间、参考、模型与参数，避免误复用。

清理方案的高精度时间戳/inode 以字符串跨 JSON，清理时重新验证指纹和锁。模型按登记文件与完整性检查判断就绪/删除，不能用单个同名文件代替整个模型。

## HTTP 边界

默认 loopback Host 白名单；远程绑定强制 Basic 登录。写请求验证 `X-ASMR-Token` 和 Origin；媒体 URL 只访问注册资源。请求/上传有大小限制，模型/项目操作需通过服务验证；不是任意文件 Web 服务。

开发测试运行 pytest、Ruff、Pyright；真实浏览器回归另运行 `tests/native_viewport.cjs` 和 `tests/native_cleanup.cjs`。短格式/契约测试不能代替模型真实推理或听感评价。运行时 prompts 是代码资产，文档整理不改变它们，见[内置提示词](#内置提示词)。

## 完全配音版的实现

1. **先识别、翻译、配音**，和双语版一样（完全配音预设默认优先推荐 IndexTTS-2.5，并在生成时直接控制每句目标时长 `tts_fit_source_duration`，大幅减少事后变速）。再用人声分离模型把原声拆成“人声”和“背景”。
2. **只在有配音的句子区间里去掉人声。** 区间是句子的起止时间，向外各取一小段，边缘吸附到人声最弱的位置，两端各做 30 毫秒淡化；两个区间间隔不到 150 毫秒会合并。区间之外，成品和原文件逐个采样点相同，呼吸、口腔声、音效和句间的环境声都原样保留。
3. **句尾跟随。** 识别给出的结束时间常常偏早，轻声的句尾会漏出来。区间会顺着分离出的人声继续往后延伸到这句话真正结束（最多 1.5 秒），往前最多 0.6 秒，都不会越过相邻的句子。
4. **补回底噪与残差抑制。** 分离模型会把房间噪声和麦克风底噪也归进“人声”，去掉以后区间里会变成绝对安静。程序按原录音的底噪补上缺的那部分，并可选按 `replacement_residual_suppression` 在人声主导频段做温和维纳抑制。
5. **双音色锚点与配音贴近原声。** 开启 `tts_dual_voice_anchor` 时，程序分别为正常发声和耳语挑选参考锚点；混音时配音按原句调整频谱与近讲低频（60–260 Hz），补全 11 kHz 以上高频（气声、齿音），原句是耳语时仅对谐波成分做气声化转换。空间跟随照常使用，只参考分离出的人声位置。
6. **配音的时间与变速。** 配音首尾静音先裁掉，再放到原句开始处；需要微调语速时用 FFmpeg `atempo` 变速、不变调（0.90× 放慢至 1.25× 加速）。盲听对比里它比内置的相位锁定声码器更干净，所以保留。配音比原句长时先在加速上限内压缩，放不下才顺延，下一句再追回。

### 残留原声报告

每次用“只去掉有配音的句子”范围导出完全配音版，会在项目的 `mix/replacement-report.json` 里写一份报告，对每个被替换的句子给出：

- `residual_db`：区间里“原文件减去分离人声”的能量，比分离人声的能量，单位 dB。数值越大说明替换之后剩下的声音越多。
- `uncovered_before_seconds`、`uncovered_after_seconds`：紧邻这个区间前后 2 秒内，分离人声有活动、却没有任何句子覆盖的时长。这通常意味着识别漏掉了一句话。

超过阈值的句子 `exceeds` 为真，并在句子表里标出来，点开有“这句保留原声”。阈值是经验值：残留比大于 −9 dB 且比其他被替换句子的中位数高 8 dB 以上，或者没有句子覆盖的人声活动达到 0.8 秒。这些数字是用几段素材试出来的，没有用标注数据校准。

**这份报告是能量估计，不是识别结果。** 程序没有对原声再做一次日语识别，所以它不知道残留的是不是话，也可能是人声分离模型留下的音效。它只告诉你哪里值得听一听。

## 内置提示词

`src/asmr_dubber/prompts/*.md` 虽然使用 Markdown，但会直接进入模型请求，是运行时代码资产，不是普通用户教程。文字整理不能把它们当作不影响行为的文档改写。

| 文件 | 用途 | 必须保持的合同 |
|---|---|---|
| `translation.md` | 翻译规则 | 每个输入 ID 恰好返回一次，保留顺序，带 `kind`（`speech` 或 `sound`）；`sound` 的 `zh` 写法随“拟声词和无实义声音”设置渲染 |
| `translation-structure.md` | 请求结构模板 | `translations` 数组及 `id`、`zh`、`kind` 字段（`kind` 可省略，自定义提示词不返回时按兜底规则处理）；占位符由程序填入 |
| `script-reconciliation.md` | 台本文字与识别区间匹配 | `corrections`、逐字 `script_quotes` 与原有时间区间；兼容旧 `script_spans` / `script_ids` |

多模型音频复核不使用以上 Prompt 裁决。台本请求使用 `script_quotes` 中的 `id`、`quote` 和可选 `skip_before`，由 Python 计算字符范围；跳过文字必须逐字匹配并写入报告。同一台本可跨识别区间，不得重叠、倒序或越界，不按字符比例猜时间。批次验证失败后逐句重试；仍失败的句子保留原识别/译文并标记待人工校对，不计为成功匹配。正常空匹配与失败降级是两种状态。网络、鉴权和输出长度错误仍明确失败。诊断保存在项目 `imports/script-reconciliation*-error.json`，其中含私人台本与模型响应，分享前脱敏。运行时 Prompt 文件不添加文档语言导航。

维护时验证占位符完整、JSON 字段、ID 顺序、空值、重复台本、取消恢复及不同源语言。没有人工参考文本时，格式测试通过不代表翻译或纠错质量提高。
