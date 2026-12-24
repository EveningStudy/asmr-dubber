English | [中文](https://github.com/EveningStudy/asmr-dubber/blob/v3.1.0/docs/RELEASE.md)

# ASMR Dubber 3.1.0

The full list of changes is in the [changelog](https://github.com/EveningStudy/asmr-dubber/blob/v3.1.0/CHANGELOG.en.md).

## Highlights

- **Its own window and a new interface**: double-click `ASMR-Dubber.exe` to open the app window, ready in about a second. Single files and batches share one list of works; each work goes through recognition, translation, dubbing and export, with only the common options in view.
- **Progress is no longer lost**: the app returns to where you were after a refresh or sleep, interrupted tasks can be continued, and the computer stays awake while a task runs.
- **Offline translation**: download Index-Translate 9B under **Settings → Models** (5.8 GB, 7 GB of video memory recommended) to translate without a connection or a key. DeepSeek stays the default because it still translates slightly better.
- **Misread lines are redone**: every dubbed line is listened to, misread ones are made again, and the best take stays. This needs the "Dub check" model (about 5 GB), which the recommended download includes.
- **Faster dubbing**: IndexTTS generates several lines at once; a 42-line test dropped from 184 to 106 seconds. Listening to the lines afterwards takes some extra time.
- **More natural full dubs**: lines that are too long get a shorter translation and another take instead of only being sped up.
- **Timing panel, splitting and merging lines, and three more takes to choose from**; undo brings the earlier dub back too.
- **The README is rewritten**: it covers everything from the download to your first finished work.

## Download and upgrade

On Windows, download `ASMR-Dubber-windows-portable-v3.1.0.zip`, extract all of it to a short path, and run `ASMR-Dubber.exe`.

From 3.0.x: update from inside the old version, or close the app (including its black console window) and copy the new files over your existing folder; your `.asmr-dubber` directory (projects, settings, models, and IndexTTS2 runtimes) stays intact and does not need re-downloading.

From 2.x: close the program, back it up, and copy the new files over the existing program folder. Keep `.asmr-dubber`, which contains projects, models and settings. The first launch checks and updates the core clients; installed speech models are not downloaded again.

Existing projects open directly and can be translated and exported further; dubs already generated stay valid. The first save upgrades a project to the 3.0 format and keeps the original file in the project's `backups/` folder. An upgraded project no longer opens in 2.x; use that backup to go back.

Saved settings are not changed automatically. If your saved Japanese recognizer is an older model (such as Faster-Whisper or Parakeet), startup shows a one-time prompt to switch to anime-whisper (downloading it if needed) or keep your current setting.

From 1.x: close the program, delete the old `src` folder and `ASMR-Dubber-Setup.exe`, then copy the new files over the old folder. Keep and back up `.asmr-dubber`.

## Known limitations

- The fully dubbed version relies on vocal separation: it can leave traces of the original voice or slightly affect sound effects, and very quiet whispers that recognition misses keep their original voice.
- Local dubbing takes about twice the dubbed duration (measured on an RTX 5070 Ti laptop GPU); with FP16 enabled, IndexTTS2 automatically offloads its semantic encoder to fit 8 GB GPUs, while IndexTTS-2.5 still recommends 10 GB of video memory or more.
- Edge TTS uses Microsoft's online service; temporary failures and rate limits can occur, so retry failed sentences or choose another voice.
