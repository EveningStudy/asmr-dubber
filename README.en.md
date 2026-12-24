<div align="center">

<img src="design/icon.svg" width="112" alt="ASMR Dubber">

# ASMR Dubber

**Dub audio works into another language. Wherever the original voice is, the dub is there too.**

Recognition, translation, voice-cloned dubbing, mixing and subtitles in one program.<br>
Works with Japanese, English and Chinese audio or video, and dubs into Chinese or English.

[![Release](https://img.shields.io/github/v/release/EveningStudy/asmr-dubber?label=release&color=a83b68)](https://github.com/EveningStudy/asmr-dubber/releases/latest)
![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11%20%7C%20Linux%20x86__64-1d1d1f)
[![License](https://img.shields.io/badge/license-MIT-6e6e73)](LICENSE)

[简体中文](README.md) · **English**

[Download](https://github.com/EveningStudy/asmr-dubber/releases/latest) · [Install](#install) · [Make your first work](#make-your-first-work) · [Common tasks](#common-tasks) · [Problems](#if-something-goes-wrong)

<br>

<img src="assets/screenshots/en/readme-workspace.jpg" alt="A work: the table of lines, the settings of one line, and the timing panel with the original and the dub" width="880">

<sub>The sample work The Old Bookshop, with the timing panel at the bottom</sub>

</div>

<br>

## Listen first

<table>
<thead>
<tr><th>Sample</th><th>Bilingual mix</th><th>Fully dubbed</th></tr>
</thead>
<tbody>
<tr>
<th scope="row">Sample 1</th>
<td>

https://github.com/user-attachments/assets/5d78ac7d-65c9-4e1d-b18d-7bd6780d43b7

</td>
<td>

https://github.com/user-attachments/assets/cb0dab30-a8da-4020-953d-c5c3c9fa2ab4

</td>
</tr>
<tr>
<th scope="row">Sample 2</th>
<td>

https://github.com/user-attachments/assets/6eb43c51-9c0b-484f-92bf-5412f03bc0b7

</td>
<td>

https://github.com/user-attachments/assets/4ada5905-6831-4a08-bd12-3850ba86f66a

</td>
</tr>
<tr>
<th scope="row">Sample 3</th>
<td>

https://github.com/user-attachments/assets/2e61360a-5e06-461f-9676-2dd47ea2db0e

</td>
<td>

https://github.com/user-attachments/assets/8f3926b2-8537-453d-a38f-b6c3718809d0

</td>
</tr>
</tbody>
</table>

[Watch the introduction and demo of an older version on Bilibili](https://www.bilibili.com/video/BV1f43G6YEov/). For the current interface, follow the instructions below.

[More audio examples](https://space.bilibili.com/3747523753675973) made with this program. Results vary with the source material, models and settings.

Media is used for demonstration; contact the maintainer about rights concerns.

## What this is

You have a Japanese voice work. You want to hear it in Chinese or English without losing the feeling of someone right next to your ear. Drag the audio into this program and it will:

1. **Recognize** what is said in every line, and when;
2. **Translate** the lines, which you can then edit one by one;
3. **Dub** them in a voice that imitates the original;
4. **Export** the result, with the dub placed where the original voice was, as audio, subtitles or video.

You end up with ordinary audio or video files that play on a phone or in any player.

It handles Japanese, English and Chinese audio and video, and dubs into Chinese or English. The steps below use the most common case, Japanese into Chinese, as the example.

### What you can make

| Output | What it sounds like |
|---|---|
| **Bilingual** | The complete original, with the dub following each line |
| **Full dub** | Lines with a dub are replaced by it, so the original language is gone; laughter, breathing, effects and background stay |
| **Subtitles only** | No dub, just translated subtitles (SRT and LRC) |
| **Video** | A dubbed version with a cover image and subtitles. Available when you process a whole folder |

### What sets it apart

- **The voice moves.** In these works people move from ear to ear and from far to near. The program analyses the position and distance of each original line and puts the dub in the same place instead of leaving it in the centre.
- **It sounds like the original speaker.** Pick one line as a reference and the dub speaks in that voice. If several people speak, each can keep their own.
- **It catches its own mistakes.** Every dubbed line is listened to once, and misread lines are done again.
- **Every line can be changed.** Text, translation, timing, volume and reference voice, all with undo. Only the lines you change are dubbed again.
- **It can work without a connection.** There are models for recognition, translation and dubbing that run on your own computer.

## Before you start

### What your computer needs

| | Works | Recommended |
|---|---|---|
| System | Windows 10 / 11 (64-bit), or x86_64 Linux | |
| GPU | None needed | NVIDIA GPU with 8 GB of video memory or more |
| Disk | 5 GB | 50 GB or more |

**Without an NVIDIA GPU**, recognition runs on the processor, which is slower, and dubbing uses Microsoft's online Edge TTS. That is free, but its voices are fixed and can't imitate the original. AMD and Intel GPUs don't speed up recognition or dubbing. macOS is not supported.

### What it costs

The program is free, and so are the recognition and voice models that run on your computer.

Translation uses the online service DeepSeek by default. You need your own account, and you pay a small amount for what you use. If you don't want an account, switch to **Offline translation**, which runs on your computer for free and is slightly less good.

## Install

**1. Download** `ASMR-Dubber-windows-portable-….zip` from [Releases](https://github.com/EveningStudy/asmr-dubber/releases/latest).

**2. Extract** all of it to a short path such as `D:\ASMR-Dubber`. Don't run it from inside the archive, and don't put it under `C:\Program Files`, in OneDrive or deep inside other folders.

**3. Double-click `ASMR-Dubber.exe`.** You don't need to install Python or anything else first. The first start takes a few minutes to prepare; later ones are much faster.

Windows may show "Windows protected your PC". This appears because the program has no paid code-signing certificate, not because something is wrong. Click **More info**, then **Run anyway**.

<img src="assets/windows-smartscreen-more-info.png" width="420" alt="SmartScreen prompt: click More info, then Run anyway">

**4. First setup.** The first time it opens, this window lists the models recommended for your GPU:

<img src="assets/screenshots/en/first-setup.png" width="500" alt="First setup">

- **Recognition model, voice model and dub check**: click **Download** on each. Together they are about 30 GB. You can pause at any time, and a dropped connection continues where it stopped.
- **Translation service**: DeepSeek by default. **Get a key** opens its website. Sign up, add credit, create an API key, then copy that string back here. A key works like a password, so don't share it. If you don't want an account, choose **Offline translation** and download the translation model instead.
- **Works folder**: where your works are stored.

To do this later, click **Later** and use **Settings → Models** and **Settings → Online services**.

### Which models to download

If you don't know what to pick, go to **Settings → Models** and click **Download recommended**.

![Models](assets/screenshots/en/models.png)

| What you want to do | What you need |
|---|---|
| Dub Japanese audio in a voice like the original | The recommended ones: anime-whisper (recognition), IndexTTS (voice) and the dub check |
| Dub Japanese audio without an NVIDIA GPU | Parakeet (recognition); the voice is Edge TTS, with nothing to download |
| Work with English or Chinese audio | Faster-Whisper for recognition, the rest as above |
| Make a full dub | A vocal separation model too |
| Translate on your own computer | A model from the **Translation** group too |
| Use timed subtitles you already have | No recognition model |

There are two versions of IndexTTS, and the program recommends one by video memory: IndexTTS-2.5 with 10 GB or more, which misreads less, and IndexTTS2 with less.

If a download is slow or fails, try the other **Download sources** at the bottom of the page. Outside China, **International sources** are usually faster.

## Make your first work

Start with a recording of a few minutes. When you like the result, do the long ones.

### 1. Drag in the audio

Drop it on the window, or click **Open file**.

<img src="assets/screenshots/en/new-project.png" width="548" alt="New work">

Choose the output and the languages, and click **Start**. If a model or key is missing, it is listed at the bottom, and **Open settings** takes you there.

**Stop after** decides where it stops and waits for you. By default that is after translating, so you can check the translation. To go all the way in one go, choose **Don't stop**.

The program keeps its own copy of the original and never changes your file.

### 2. Find your way around

![The work page](assets/screenshots/en/step1.png)

- **At the top** are the four steps: Recognition, Translation, Dubbing and Export. You can go back at any time.
- **The button at the top right** is the next thing to do. When in doubt, click it.
- **In the middle** is one line per row. Click into it to edit; changes save by themselves.
- **On the right** are the settings for this step. The defaults are fine.
- **At the bottom** you can listen to the original, the dub, or both.

### 3. Read through the translation

![Translation](assets/screenshots/en/step2.png)

**The dub says exactly what is written here**, so this is the step most worth your time. If a line was misheard or reads badly, click into it and change it.

Lines marked **Too long** would have to be sped up to fit; **Shorten all** on the right fixes them. Laughter, breathing and other lines without words are not translated and keep the original sound.

To change the tone everywhere, click **Revise translations** and describe what you want, such as "softer and more affectionate".

### 4. Choose a reference and dub

![Dubbing](assets/screenshots/en/step3.png)

The program imitates the voice in the reference line. A few suggestions are on the right; play them with ▶ and pick one. A good reference is 5 to 15 seconds long, has one person speaking normally and a quiet background. Pure breath and laughter don't work well.

Click **Try this line** first to hear how close it is. When you like it, click **Dub** at the top right.

Afterwards, set the filter at the top right of the table to **Problems** and look at the marked lines. If you don't like a line, select it and click **Redub**, or use **⋯ → Line settings → Three more takes** and choose the best one.

### 5. Export

![Export](assets/screenshots/en/step4-more.png)

Choose the output and click **Export**. The files appear under **Exported**, where you can play them or open their folder.

If the dub is too loud or too quiet, change it on this page and export again. Nothing has to be dubbed again.

## Common tasks

### A whole work at once

If a work has several tracks, drag in **the whole folder** (extract archives first). Choose the output, click **Add to queue**, then **Start**. The tracks are done one after another, which suits an overnight run.

<img src="assets/screenshots/en/batch-add.png" width="548" alt="Adding a folder">

- Join everything into one file or keep one file per track, and make a video with a cover and subtitles if you like.
- If you stop it or something fails, it later continues with what is left. Finished tracks are not done again.
- The results are in `AutoFlow输出` inside the work's folder. The original files are not touched.

### You already have subtitles or a script

Set **Lines** to **Import subtitles or script** when you create the work. SRT, VTT, ASS, LRC and TXT are supported.

- **Timed subtitles in the original language**: recognition is skipped and translation starts right away.
- **Timed subtitles that are already translated**: recognition and translation are both skipped.
- **A TXT script without times**: choose **Recognize, then correct with the script**. The times come from recognition and the words from the script.

### Only translated subtitles

Set **Output** to **Subtitles only**. You don't need a voice model.

### No original language at all

Set **Output** to **Full dub**. First download the vocal separation model marked **Recommended** under **Settings → Models**, in the **Optional** group.

When a dubbed line doesn't fit, the program shortens the translation and dubs it again, so that it rarely has to speed up the voice.

Two things are never perfect: lines that recognition missed keep the original voice, very soft whispers above all, and separation can leave a faint trace of the original. To keep the original voice in one line, set **Original** to **Keep** in **Line settings**.

### Several speakers

Expand **More options** when you create the work and turn on **Separate speakers**. On the Dubbing step everyone is listed on the right, and you choose a reference voice for each.

![Reference voices by speaker](assets/screenshots/en/speakers.png)

### A line starts or ends at the wrong time

Click **Timing** at the bottom right and drag the vertical lines. To move the whole dub earlier or later, change **Dub delay**.

![Timing](assets/screenshots/en/timing.png)

### Nothing leaves your computer

Use downloaded models for recognition and dubbing, and choose **Offline translation** as the translation service. Neither audio nor text is sent anywhere.

## Everyday actions

| To do this | Do this |
|---|---|
| Hear a line | Select it and press Space |
| Join two lines, or cut one in two | **Merge** and **Split** above the table |
| Add a missing line | **⋯ → Insert a line after** |
| Leave a line without a dub | **⋯ → Skip** |
| Change many lines at once | Select them with Shift or Ctrl |
| Undo | Ctrl+Z. The earlier dub comes back too |
| Fix a word that is always misread | Add a line such as `重来=虫来` to the glossary under **Dubbing → More**. Subtitles are not affected |
| Stop now, finish later | Click **Stop** or just close the program. It continues next time |

## If something goes wrong

**A model download fails**: click **Resume**; it doesn't start over. If it keeps failing, try the other **Download sources** and check that there is enough disk space.

**Out of video memory**: close games and other programs that use the GPU. With less than 10 GB, use IndexTTS2 rather than IndexTTS-2.5.

**Translation reports an invalid key, 401 or 403**: the key is wrong or was entered for another service. Enter it again under **Settings → Online services** and click **Test translation**. If it mentions the balance, the account needs credit.

**The voice doesn't sound like the original**: try another reference, and make sure the voice model is IndexTTS. Edge TTS voices are fixed.

**Whispers were missed**: for a few lines, inserting them by hand is fastest. If many are missing, check whether **Skip silence** is on under **Recognition → More**, turn it off and recognize again.

**The dub speeds up and slows down**: usually the translation is too long. Shorten those lines.

**A setting had no effect**: **Settings** holds the defaults for works you create later. To change the current work, use the right side of its page.

**It doesn't start, or the window is blank**: check that you extracted everything, that the path is short and that antivirus software didn't block it. If the window is blank, right-click the ASMR Dubber icon at the bottom right of the screen and choose **Open in the browser**.

For other errors, see [Troubleshooting](docs/en/TROUBLESHOOTING.md). If that doesn't help, export the logs under **Settings → Logs** and attach them to an [issue](https://github.com/EveningStudy/asmr-dubber/issues), with your GPU model, its video memory and the step that failed. Questions about using it are welcome in [Discussions](https://github.com/EveningStudy/asmr-dubber/discussions/categories/q-a).

## Updating, backing up and uninstalling

- **Update**: click **Update to …** under **Settings → About**. Or download the new archive, close the program and extract it over the old folder. Works, models and settings are kept.
- **Back up or move to another computer**: works, models and settings are all in `.asmr-dubber` inside the program folder. Close the program and copy the whole folder. If you moved the works folder, copy that too.
- **Free disk space**: **Settings → Storage** shows where the space goes and what can be cleared.
- **Uninstall**: delete the program folder.

Don't delete `.asmr-dubber` on its own. Your works and models are in it.

## Linux

x86_64 Linux and WSL2 are supported and have been checked on Ubuntu 24.04. Download the source code and run this in its folder:

```bash
bash scripts/linux/setup.sh Core    # prepares everything, only needed once
bash scripts/linux/run-ui.sh        # starts the program, every time you use it
```

You need `bash`, `curl`, `tar` and `getconf`. To use a GPU, install the NVIDIA driver first. Models are downloaded under **Settings → Models** here too.

## Privacy

- **Online services receive your content.** Online translation gets the text of the lines. Online voices get the translation, and those that clone voices also get the reference audio. With local models for recognition, translation and dubbing, neither audio nor text leaves your computer.
- **API keys are stored as plain text** in `.asmr-dubber/config/secrets.json`. Delete that file before you give the program folder to anyone.

## More documentation

Details not covered above, for when you need them:

- [User guide](docs/en/USER_GUIDE.md): every option of every step, plus batches, subtitles, mixing and storage
- [Models and services](docs/en/BACKENDS.md): how to choose and set up each model and online service
- [Parameter reference](docs/en/PARAMETERS.md): meaning and default of every parameter
- [Troubleshooting](docs/en/TROUBLESHOOTING.md): what to do about specific errors

For developers: [Changelog](CHANGELOG.en.md) · [Architecture](docs/en/ARCHITECTURE.md) · [Command line](docs/en/CLI.md) · [Contributing](CONTRIBUTING.en.md)

## License

The project code is released under the [MIT](LICENSE) license. Models, runtimes, cloud services, input works and generated content are subject to their own terms; open-source code does not grant rights to them. See the [third-party notices](docs/en/THIRD_PARTY_NOTICES.md).
