中文 | [English](https://github.com/EveningStudy/asmr-dubber/blob/v3.1.1/docs/en/RELEASE.md)

# ASMR Dubber 3.1.1

## Windows 上的 Parakeet 识别修复

遇到过 **Parakeet 识别失败（退出码 3221225781）** 的用户，升级后请重新点一次“识别”。程序会在分离人声前检查 CrispASR 需要的 DLL。

- 缺少微软 VC++ 运行库时，点“安装运行库”。程序会下载并验证微软安装程序，请在安装窗口中选择“安装”或“修复”。
- 缺少 Windows 媒体功能时，点“打开可选功能”，搜索并安装“媒体功能包”，然后重启电脑。
- 缺少程序自带的文件时，点“立即修复”。修复完成后会自动检查，通过后可重新开始识别。

修正了安装时对单文件 CPU 版的误报。识别遇到显存不足、超时、音频无声等问题时，也会给出处理方法。点过“稍后处理”，可在作品页点“查看解决办法”。

## 下载与升级

- 已安装 3.1.0 的用户可以在“设置 → 关于”里更新。
- 首次使用 Windows 版，请下载下方的 `ASMR-Dubber-windows-portable-v3.1.1.zip`，完整解压后运行 `ASMR-Dubber.exe`。

[更新日志](https://github.com/EveningStudy/asmr-dubber/blob/v3.1.1/CHANGELOG.md) · [故障排查](https://github.com/EveningStudy/asmr-dubber/blob/v3.1.1/docs/TROUBLESHOOTING.md)
