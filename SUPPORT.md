中文 | [English](SUPPORT.en.md)

# 获取帮助

请按问题类型选择合适的入口。这样能减少重复确认，也能避免在公开页面泄露私人数据。

## 使用和配置问题

先看 [README](README.md) 和[常见问题](docs/TROUBLESHOOTING.md)。请区分正式包与开发版，并说明是否有未提交改动。保存问题注明改的是作品自己的设置还是默认值、重启后是否还在；卡顿注明句数、音频时长、已选模型和具体阶段。

安装方法、硬件选择、模型配置和一般使用问题，请到
[GitHub Discussions 的 Q&A 分类](https://github.com/EveningStudy/asmr-dubber/discussions/categories/q-a)
提问。提问前建议先查阅 [README](README.md)、[用户指南](docs/USER_GUIDE.md)和
[故障排查](docs/TROUBLESHOOTING.md)，并搜索已有讨论。

请说明使用的版本、操作系统、CPU/GPU、启动/模型下载方式、相关后端和已经尝试过的方法。错误信息应保留
关键上下文，但请先删除用户名、私人路径、作品内容和账号信息。

## 可复现的程序问题

能够稳定复现的安装、识别、翻译、配音、混音或界面错误，请使用
[缺陷报告](https://github.com/EveningStudy/asmr-dubber/issues/new?template=bug_report.yml)。按模板提供最短
复现步骤和经过脱敏的诊断信息。不要只上传截图；可复制的错误文本通常更有帮助。

## 功能建议

新的工作流、后端、模型或交互建议，请使用
[功能建议](https://github.com/EveningStudy/asmr-dubber/issues/new?template=feature_request.yml)。涉及模型或云服务时，
请附官方文档、许可证、硬件要求和稳定的 API 说明。

## 安全与隐私问题

漏洞、密钥泄露、任意文件访问或其他可能被利用的问题，请通过仓库的
[私密漏洞报告](https://github.com/EveningStudy/asmr-dubber/security/advisories/new)提交，不要公开 Issue。行为准则
相关的敏感报告也使用该入口，并在标题中注明“社区行为报告”。详见[安全策略](SECURITY.md)和
[社区行为准则](CODE_OF_CONDUCT.md)。

## 公开内容边界

请勿公开 API Key、完整配置目录、私人音频、未经授权的字幕或台本、HTTP Authorization 头、完整
环境变量、带个人身份信息的日志，以及可以直接利用的漏洞细节。发现密钥已经公开时，应先到服务商
处撤销并轮换，再清理公开记录。
