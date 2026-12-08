English | [中文](https://github.com/EveningStudy/asmr-dubber/blob/v3.0.3/docs/RELEASE.md)

# ASMR Dubber 3.0.3

The full list of changes is in the [changelog](https://github.com/EveningStudy/asmr-dubber/blob/v3.0.3/CHANGELOG.en.md).

## Highlights

- **Added Cohere Transcribe 2.0 (JA/EN/ZH) speech recognition backend**:
  - Open-weight 2.15B model (Apache 2.0) running in an isolated Transformers 5 environment without affecting existing ASR or TTS dependencies; installable and removable (including its isolated runtime) from the Models page, downloading pinned SHA-256 weights and a prebuilt pure-Python `transformers` wheel from ModelScope first with automatic upstream fallback.
  - Built-in 10ms word/character alignment (with upstream CJK UTF-8 byte-fallback kanji splitting fixed) removes the need for an external forced aligner; Japanese tracks automatically pair with 15s ASMR VAD grouping, whisper leveling, nonverbal breath preservation, and per-clip repetition-loop retry.
- **Chinese subtitle numeric wrapping**: keeps decimals and scientific notation together on one line when they fit.
- **App icon refresh**: updated app icon, Windows launcher icon, and documentation screenshots.
- Includes all `3.0.2` improvements (preventing breathy lullaby reference picks and gating full-dub whisper conversion).

## Download and upgrade

On Windows, download `ASMR-Dubber-windows-portable-v3.0.3.zip`, extract all of it to a short path, and run `ASMR-Dubber.exe`.

From 3.0.0 / 3.0.1 / 3.0.2: close the app and copy the new files over your existing folder; your `.asmr-dubber` directory (projects, settings, models, and IndexTTS2 runtimes) stays intact and does not need re-downloading.

From 2.x: close the program, back it up, and copy the new files over the existing program folder. Keep `.asmr-dubber`, which contains projects, models and settings. The first launch checks and updates the core clients; installed speech models are not downloaded again.

Existing projects open directly and can be translated and exported further; dubs already generated stay valid. The first save upgrades a project to the 3.0 format and keeps the original file in the project's `backups/` folder. An upgraded project no longer opens in 2.x; use that backup to go back.

Saved settings are not changed automatically. If your saved Japanese recognizer is an older model (such as Faster-Whisper or Parakeet), startup shows a one-time prompt to switch to anime-whisper (downloading it if needed) or keep your current setting.

From 1.x: close the program, delete the old `src` folder and `ASMR-Dubber-Setup.exe`, then copy the new files over the old folder. Keep and back up `.asmr-dubber`.

## Known limitations

- The fully dubbed version relies on vocal separation: it can leave traces of the original voice or slightly affect sound effects, and very quiet whispers that recognition misses keep their original voice.
- Local dubbing takes about twice the dubbed duration (measured on an RTX 5070 Ti laptop GPU); with FP16 enabled, IndexTTS2 automatically offloads its semantic encoder to fit 8 GB GPUs, while IndexTTS-2.5 still recommends 10 GB of video memory or more.
- Edge TTS uses Microsoft's online service; temporary failures and rate limits can occur, so retry failed sentences or choose another voice.
