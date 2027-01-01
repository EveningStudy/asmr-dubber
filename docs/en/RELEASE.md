English | [中文](https://github.com/EveningStudy/asmr-dubber/blob/v3.1.1/docs/RELEASE.md)

# ASMR Dubber 3.1.1

## Parakeet fixes for Windows

If **Parakeet failed with exit code 3221225781**, try recognition again after updating. The app checks the DLLs required by CrispASR before separating vocals.

- For a missing Microsoft VC++ runtime, click **Install runtime**. The app downloads the installer and verifies its signature. Choose **Install** or **Repair** in the Microsoft installer.
- For missing Windows media components, click **Open optional features**, search for **Media Feature Pack**, install it and restart Windows.
- For missing bundled files, click **Repair now**. The app checks the runtime again after repair. Once the check passes, you can retry recognition.

Setup now recognizes the single-file CPU build correctly. The app also suggests fixes for low GPU memory, timeouts and silent audio. If you choose **Later**, select **How to fix** in the project to reopen the dialog.

## Download and upgrade

- From 3.1.0, update under **Settings → About**.
- For a new Windows installation, download `ASMR-Dubber-windows-portable-v3.1.1.zip`, extract the entire archive and run `ASMR-Dubber.exe`.

[Changelog](https://github.com/EveningStudy/asmr-dubber/blob/v3.1.1/CHANGELOG.en.md) · [Troubleshooting](https://github.com/EveningStudy/asmr-dubber/blob/v3.1.1/docs/en/TROUBLESHOOTING.md)
