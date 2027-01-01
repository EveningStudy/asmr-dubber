English | [中文](../TROUBLESHOOTING.md)

[← Back to the README](../../README.en.md)

# Troubleshooting

## Do these two things first

**1. Read the error.** When something fails, the reason and what to do about it appear above the table. **Logs** shows more detail.

**2. Check the environment.** Under **Settings → Logs**, choose the model that failed under **System** and click **Check**.

![Logs](../../assets/screenshots/en/logs.png)

It checks the GPU driver, the model files and the runtime libraries. If something is wrong, click **Repair** next to it.

Whatever the problem, **don't delete the `.asmr-dubber` folder**. Your works and models are in it.

## Starting up

**Double-clicking the EXE does nothing, or a window flashes and disappears**

- Make sure you extracted the archive and are not running it from inside.
- Put the program on a short path such as `D:\ASMR-Dubber`, not deep inside folders with spaces and non-ASCII names.
- Check whether antivirus software blocked it.

**The window opens but stays blank**

Right-click the ASMR Dubber icon at the bottom right of the screen and choose **Open in the browser**. If it happens every time, set **Show the interface in** to **The browser** under **Settings → General**.

**It says the background service stopped**

Click **Start again** in the window. Everything that was finished is still there, and unfinished tasks are listed with a **Resume** button. If it keeps happening, click **Open the log folder** and attach `launcher.log` to your report.

**The port is already in use**

Usually the last run didn't close completely. Look for the ASMR Dubber icon at the bottom right of the screen, quit it there and try again.

**Startup is very slow**

The first start, and the first one after updating or moving, has to prepare the environment and takes a few minutes. Antivirus scanning many small files also slows it down.

## Downloading models

**A download fails or is very slow**

- Try the other source under **Settings → Models → Download sources**.
- Check free disk space. Models are unpacked after the download and need more room than the size shown.
- Click **Resume**. What is already there isn't downloaded again.

**The download finished but the model doesn't work**

Under **Settings → Models** it shows **Repair**; click it. If that doesn't help, choose it under **System** in **Settings → Logs**, click **Check** to see what is missing, then **Repair**.

**Errors like "the file exists but cannot be found"**

Most likely the path is too long. Move the program to a shorter path and turn on long paths in Windows. See [Installation and models](../../README.en.md#install).

**DLL or VC++ errors, or exit code 3221225781 (0xC0000135)**

Windows could not find a DLL required at startup. Follow the instructions in the error dialog. If you chose **Later**, select **How to fix** in the project or model list. To check manually, go to **Settings → Logs**, select **Parakeet / CrispASR** (or the affected model) under **Runtime** and click **Check**.

- For `VCRUNTIME140`, `MSVCP140`, `VCOMP140` and similar files, click **Install runtime**. The app downloads the x64 installer from Microsoft and checks its signature. Choose **Install** or **Repair** in the installer and restart if prompted.
- `MFPlat.DLL`, `MFReadWrite.dll` (used by Parakeet): these are part of Windows media features. N/KN editions and many stripped-down builds lack them, and the VC++ runtime can't replace them. Install the **Media Feature Pack** under Windows **Settings → Apps → Optional features → Add an optional feature**, restart and check again. If it can't be installed, use another recognition model.
- For `nvcuda.dll`, install or update the NVIDIA driver. Without an NVIDIA GPU, select Parakeet and click **Repair** next to **Runtime** to install the CPU build.
- For missing bundled files, check your security software's quarantine, then click **Repair** next to **Runtime**. Parakeet reuses model files that pass verification.

The app rechecks the runtime after repair. For manual installs, click **Check again**. Once the check passes, click **Retry recognition** or **Resume task**. If it still fails or the file is unknown, save a screenshot of the Windows error and click **Export diagnostics**. Review local paths before sharing. Avoid downloading individual DLLs from unknown sites.

## Recognition

**Out of memory**

- Close other programs that use the GPU, such as games or other AI software.
- Under **More → All parameters** for recognition, set the batch size to 1 and lower the chunk length.
- Use a smaller model, or set **Device** to CPU.

**English or Chinese audio comes out as nonsense**

Parakeet and Kotoba only understand Japanese. Set **Language** correctly when creating the work, and the program uses Faster-Whisper instead.

**Quiet speech is missing**

Turn off **More → Skip silence** and recognize again. It skips very quiet parts, and whispers can get caught.

**Strange lines appear in long silences**

The opposite: turn **Skip silence** on. For Japanese works you can use the **ASMR** one, which has to be downloaded first.

**The progress bar doesn't move for a long time**

There is no progress while a model loads, which is normal. Open **Logs** from the arrow at the top right and see whether new lines appear. It is only stuck if nothing new shows up for several minutes.

## Translation

**401, 403, or "invalid key"**

The key is wrong, or was entered for another service. Enter it again under **Settings → Online services** and click **Test translation**. Then check that the work uses the service you entered the key for.

**404 or "model not found"**

The name in the **Model** field under the translation service is wrong. Look up which models your account can use on the provider's site and enter the exact name.

**Some lines have no translation**

Laughter, breathing, "mm" and the like are not translated. That is normal. If a line with real content is empty, click **Translate … left** again.

**Lines such as "ご視聴ありがとうございました" appear in a long silence**

Speech models make up closing phrases like this on silence or noise. They are skipped automatically after recognition. If you listen and someone really says it, choose **Don't skip** under **⋯**.

**Some lines are marked after translation**

The translation is checked at the end. A line is marked when Japanese kana are left in it, when it is more than 20% over its length budget, when it is the same as the original, or when it repeats the line before although the original doesn't. Select those lines and click **Retranslate**.

**Translation overwrote my edits**

**Translate … left** never touches existing translations. **Retranslate everything** does, and it asks first.

**Offline translation is very slow or doesn't start**

Another program is probably using the memory. Close games, other AI software and browsers with many tabs, then try again. The translation model needs about 7 GB of video memory; if there is less, main memory is used instead, which is much slower. If it doesn't start, the details are in `.asmr-dubber/logs/local-translation.log`.

**"Could not reach the translation server … on this computer"**

You chose a server of your own, such as Ollama or LM Studio, and it isn't running or the address is wrong. Start it and try again. If you don't want to run a server, choose **Offline translation (on this computer)** instead.

## Dubbing

**Edge TTS returns 403, or voice previews fail**

Upgrade to 2.2.1 or later, close the program and start it again with the new launcher. The old edge-tts 7.2.8 doesn't work with Microsoft's current sign-in; the launcher updates it to a version that does (7.3.1 or later). You don't need an API key or a new model download.

If you still get 403, try again later or check whether the service is blocked for you. 429 means too many requests: lower the dubbing concurrency. "No audio received" can be a temporary problem with the voice or the service; change the voice or retry only the failed lines. Each request is limited by **Per-sentence timeout**, and previews wait at most 30 seconds. Finished dubs are kept.

**"The dub check could not run"**

There wasn't enough memory for the model that listens to the dub, so misread lines were not looked for. The dub itself is fine. Close other programs and click **Redub everything**, or listen to the important lines yourself.

**The voice sounds nothing like the original**

- Make sure you use a cloning model such as IndexTTS2. Edge TTS has fixed voices.
- Try another reference. One that is too short, too noisy or has more than one speaker throws the voice off. See the [user guide](USER_GUIDE.md#choose-a-reference).

**I changed one line but many have to be dubbed again**

Editing a translation affects only that line. If many lines are affected, you changed something else too: the voice model, the reference, or a dubbing parameter. The earlier dubs no longer count after that.

**The first line takes a long time**

The model has to load onto the GPU first. The lines after it are much faster.

**Stop doesn't stop right away**

The line being generated has to finish first. If a request has already gone to an online service, that has to return too.

## Export

**The dub and the original overlap and are hard to follow**

Click **Timing** at the bottom right and raise **Dub delay** so the dub comes in later.

**The dub speeds up and slows down**

When a translation takes longer than the original line, the program speeds it up. A shorter translation is the best fix. You can also lower **Max speed-up** under **Export → More**, or set **If dub is longer** to continue after the preceding sentence.

**The dub is too loud or too quiet**

Change **Dub volume** on the **Export** step. For one line only, use **Line settings**.

**A channel error appears with spatial following on**

Spatial following needs a stereo original. Turn it off for mono audio.

**Export says some lines have no dub**

**Dub and export** dubs them first. **Export now** leaves only the original voice in those lines. If you don't want a line dubbed at all, select it and choose **⋯ → Skip**.

**I can still hear the original voice in a full dub**

Most often recognition didn't hear that line: without a line there is nothing to replace. Choose **Problems** in the filter and look for **Original voice may remain**. You can also check the voice that no line covers in `mix/replacement-report.json` in the work's folder. The second cause is that vocal separation is never perfectly clean. To keep the original voice of a line, set **Original** to **Keep** in **Line settings**. See [Full dub](USER_GUIDE.md#14-full-dub).

## Settings

**I changed a setting and nothing happened**

You probably changed it in the wrong place. The defaults in **Settings** only affect works created afterwards. To change the current work, use the right side of its page. See [Settings and storage](USER_GUIDE.md#where-to-change-settings).

It is the same in a batch: works in the queue don't follow the defaults. Click **⋯ → Edit** and save.

**The interface is in English but the dub is still Chinese**

They are separate. The dub language is chosen when you create a work, and you can change it later under **Dubbing → More**.

## Batch

**"Not ready yet" after clicking Start**

Before touching any file, the program checks disk space, video memory, the translation key (with one small request) and the models. Each item gives its reason. Free up disk space; check the key, your quota and the network under **Settings → Online services**; or download the missing models under **Settings → Models**.

**"Partly done"**

The work is finished, but a few lines failed to translate or dub, within the allowed number (3 lines or 2% by default). Expand it to see which: lines without a translation have only the original in the subtitles, and lines without a dub keep the original voice. Open the work to complete them. The limit is under **Settings → Advanced → Batch**.

**A work failed with "more than the N allowed"**

More lines failed than allowed, which points to a problem with the service or the settings rather than a few odd lines. Read the reasons, fix the cause and click **⋯ → Retry**.

**How do I send a batch problem to someone?**

On a failed or partly done work, click **⋯ → Export diagnostics** and attach the zip to an issue. It has the logs, the work's own log, the settings (no keys), the failed lines and the environment check, and never `secrets.json`.

## Still stuck

Click **Export** under **Settings → Logs** and attach the file to an [issue](https://github.com/EveningStudy/asmr-dubber/issues), along with:

- what you did and which step failed
- your GPU and how much video memory it has
- which recognition and voice models you use

API keys are hidden in the log automatically, but file paths and work names are not. Look it over before sending.
