English | [中文](../USER_GUIDE.md)

[← Back to the README](../../README.en.md)

# User guide

The [README](../../README.en.md) is enough to install the program and make your first work. This guide covers every option of every step; read the section you need.

**Contents**

1. [Add a translation key](#1-add-a-translation-key)
2. [Create a work](#2-create-a-work)
3. [The work page](#3-the-work-page)
4. [Recognition](#4-recognition)
5. [Translation](#5-translation)
6. [Dubbing](#6-dubbing)
7. [Export](#7-export)
8. [Editing lines](#8-editing-lines)
9. [Timing](#9-timing)
10. [Stopping and resuming](#10-stopping-and-resuming)
11. [Batch processing](#11-batch-processing)
12. [Subtitles and scripts](#12-subtitles-and-scripts)
13. [Mixing and spatial following](#13-mixing-and-spatial-following)
14. [Full dub](#14-full-dub)
15. [Multi-model review](#15-multi-model-review)
16. [Settings and storage](#16-settings-and-storage)
17. [Downloading and managing models](#17-downloading-and-managing-models)

## 1. Add a translation key

Translation uses a large language model service, so you need an account and an API key with one of them. The default is DeepSeek, which is cheap and good enough.

You can enter it in **First setup** when the program opens for the first time. To change it later, go to **Settings → Online services**, click **Enter** on that row, paste the key and save. **Get a key** next to it opens the page where that service issues keys.

![Online services](../../assets/screenshots/en/keys.png)

Then click **Test translation**. If a result comes back, you are set. Unused services are under **Other translation services**; keys for recognition, voices and vocal separation are below that.

No account, or lines that must not leave your computer? Translate offline: choose **Offline translation** as the translation service in **First setup** or under **Settings → General**, then download a translation model under **Settings → Models**. There is no key to enter and no other program to run. The result is slightly behind DeepSeek; see [Models and services](BACKENDS.md#offline-translation) for what your GPU needs.

You don't need a key if you already have translated subtitles, or if the original and the dub are in the same language and you only want a different voice.

## 2. Create a work

The program opens on your list of works.

![The list of works](../../assets/screenshots/en/home.png)

- **Open file**: one audio or video file.
- **Open folder**: a work with several tracks. See [Batch processing](#11-batch-processing).
- You can also drag a file or a folder in.

After you open a file, it asks a few things:

<img src="../../assets/screenshots/en/new-project.png" width="548" alt="New work">

- **Output**: **Bilingual** is the original plus the dub. **Full dub** replaces the original voice with the dub. **Subtitles only** makes no dub. You can still change this when exporting.
- **Language**: what the original is in, and what to dub it into.
- **Lines**: choose **Automatic recognition** if you have no subtitles. If you have subtitles or a script, see [Subtitles and scripts](#12-subtitles-and-scripts).
- **Stop after**: where to stop and wait for you.
  - Recognition: check the original text before translating.
  - Translation (default): check the translation before dubbing.
  - Don't stop: carry on to the export.

To pick other recognition or voice models, or if several people speak in the audio, expand **More options**. If a model or key is missing, it is listed at the bottom, and **Open settings** takes you there.

Click **Start**. The program keeps its own copy of the original in the work's folder and never changes your file.

## 3. The work page

![The work page](../../assets/screenshots/en/step1.png)

- **At the top** are the four steps: Recognition, Translation, Dubbing and Export. The numbers show how many lines are done. You can go back to any step at any time.
- **The button at the top right** is the next thing to do, such as **Translate 12 left**, **Dub 4 left** or **Export**. While something runs it becomes **Stop**, with the progress and a rough time left beside it.
- **In the middle** is the table, one line per row. Click the original or the translation to edit it. Changes save by themselves.
- **On the right** are the settings for this step. They apply to this work only. Less common ones are under **More**, and every parameter is under **More → All parameters**.
- **At the bottom** is the player. Listen to the original, the dub, or both.

The arrow next to the button at the top right has the other actions:

<img src="../../assets/screenshots/en/step-menu.png" width="820" alt="Other actions">

- **Do everything**: finish all the remaining steps, including the export.
- **Recognize again** clears the existing translation and dub, and cannot be undone.
- **Retranslate everything** backs up the old translations first, so **Restore previous translations** can bring them back. Lines you edited by hand are left alone by default.
- **Redub everything** replaces the existing dub.

## 4. Recognition

Recognition turns the speech into timed text. Japanese uses anime-whisper; English and Chinese use Faster-Whisper.

When it finishes, read through the original text once and fix the obvious mistakes. The translation is made from it, so an error here carries on to the end.

If lines are split badly:

- For a few lines, use **Merge** and **Split** above the table. See [Editing lines](#8-editing-lines).
- If they are too short or too long throughout, expand **More**, change **Pause that ends a line** and **Longest line**, and recognize again.

![More recognition settings](../../assets/screenshots/en/step1-more.png)

If several people speak, turn on **Separate speakers**. Each line is then marked S01, S02 and so on, and each speaker can have their own voice in the dub.

## 5. Translation

![Translation](../../assets/screenshots/en/step2.png)

**The translation is what the dub will say**, so this step is worth a careful read. If a line isn't right, change it in the table.

- **Too long**: a long translation has to be sped up to fit. Such lines are marked **Too long**, and **Shorten all** on the right fixes them together.
- **Translation failed**: the lines are listed on the right, and **Retry** translates only those.
- **No speech**: laughter, breathing and effects are not translated and keep the original sound. **Sound words** on the right can write them into the subtitles instead.

**Translate … left** only fills in lines without a translation. It never touches what you edited.

To fit the translation to the work, describe the characters, how they address each other and the tone under **More → Prompt**. Clear it to go back to the built-in prompt.

![More translation settings](../../assets/screenshots/en/step2-more.png)

### Revise translations

If the same kind of problem keeps coming up, say you want a softer tone and no "darling", click **Revise translations**, describe the change and choose the range: all translations, the lines shown in the table, or the selected lines. Lines you edited by hand are left out by default.

Nothing changes yet. The old and new versions are listed on the right; click **Use** to take one, or **Accept all** or **Keep all**.

DeepL, Google Translate and Microsoft Translator work line by line and can't do this.

## 6. Dubbing

![Dubbing](../../assets/screenshots/en/step3.png)

### Choose a reference

Models such as IndexTTS2 imitate the voice in one line of the original. That line is the reference. The program suggests a few on the right; play them with ▶ and pick one.

If none of them work, select another line in the table and click **Use selected line**. **External audio** uses a recording from outside the work.

A good reference is:

- 5 to 15 seconds long
- a single speaker
- normal speech, not pure breath or laughter
- over quiet music and effects

After changing it, click **Try this line** to hear the selected line first. When it sounds right, dub the rest.

### A voice for each speaker

If you separated speakers during recognition, everyone's reference voice is listed here, and **Change** sets each one. The table also gets a speaker column, where you can correct a wrong label. To change many lines, select them with Shift or Ctrl and use **⋯ → Change speaker**.

![Reference voices by speaker](../../assets/screenshots/en/speakers.png)

### Choose a voice model

| Model | Notes |
|---|---|
| IndexTTS-2.5 | Imitates the original voice, misreads less and follows the length of the original lines more closely. Needs 10 GB of video memory; recommended if you have it |
| IndexTTS2 | Imitates the original voice. Works with 8 GB of video memory |
| Edge TTS | Microsoft's online voices. Free, no GPU needed, fixed voices |

For other services, see [Models and services](BACKENDS.md).

### Dub

Click **Dub** at the top right. Finished lines show their length on the right. Select one and press Space to hear it.

With the "Dub check" model installed, every dubbed line is listened to once; misread lines are redone up to twice (very short ones up to four times) and marked if they are still wrong. Online voices are paid per line, so there they are only marked.

Lines that need attention are marked, for example **1.3× faster**, **Missing words?** or **Dub failed**. Choose **Problems** in the filter above the table to see only those.

Under **More** you can change the emotion weight or fill in a pronunciation glossary: one entry per line, such as `重来=虫来`. It changes how a word is read, not the subtitles.

![More dubbing settings](../../assets/screenshots/en/step3-more.png)

## 7. Export

![Export](../../assets/screenshots/en/step4-more.png)

- **Output**: Bilingual, Full dub or Subtitles only. A full dub needs a vocal separation model; see [Mixing and spatial following](#14-full-dub).
- **Dub volume**: how much louder than the original, in dB.
- **Subtitles**: bilingual, translation only, original only, or none.
- **Audio**: by default you also get a track with only the dub, for use in other software.
- **More → Spatial following**: the dub follows the original voice left and right, near and far. Turn it on for stereo recordings.

Click **Export**. If some lines have no dub yet, it asks: dub them first, or export now and keep the original voice in those lines.

The files then appear under **Exported**, where you can play them, save them elsewhere or open their folder.

![Exported](../../assets/screenshots/en/outputs.png)

The player can switch to **Bilingual** or **Full dub** as well, to compare with the original. If you edit lines after exporting, it shows "(outdated)"; export again to update it.

Settings on this page only need a new export, not a new dub.

## 8. Editing lines

Click a row to select it. Hold Shift to select a range, or Ctrl to add lines one at a time.

| To do this | Do this |
|---|---|
| Edit the original or the translation | Click into it. Enter saves and moves to the next line, Esc cancels |
| Hear a line | Press Space, or click ▶ on the left |
| Join two lines | **Merge**. With one line selected, it joins the next one |
| Cut a line in two | **Split**. First play or click the waveform to where it should be cut, or put the cursor there in the text |
| Translate a line again | **Retranslate** |
| Dub a line again | **Redub** |
| Use a line as the reference | **Reference** |
| Add a missing line | **⋯ → Insert a line after** |
| Leave a line out | **⋯ → Skip**, or press Delete to remove it |
| Undo, redo | Ctrl+Z, Ctrl+Y |

Undo brings the earlier dub back too, so nothing has to be dubbed again.

**⋯ → Line settings**, or a click on the note at the right of a row, shows everything for that line:

![Line settings](../../assets/screenshots/en/sentence-controls.png)

- **Dubbing**: **Three more takes** makes three more versions and keeps the present one in use. Play them and click **Use** on the one you want.
- **Dub volume, Original volume**: for this line only.
- **Original**: in a full dub, whether the original voice in this line is handled automatically, kept or removed.
- **Play dub**: when off, this line has no dub in the export. The dub itself is kept.

What to redo after a change:

| You changed | Redo |
|---|---|
| The translation, or the start or end of a line | The dub of that line, then export |
| The reference or the voice model | The whole dub, then export |
| Volume, or anything on the export page | Export only |

## 9. Timing

Most works don't need this. If the timing of a few lines is off, or you want to see where the dub lands, click **Timing** at the bottom right.

![Timing](../../assets/screenshots/en/timing.png)

The upper row is the original and the lower row is the dub.

- Drag the vertical lines on either side of the selected line to change its start and end.
- Or play to the right spot and click **Start here** or **End here**.
- Drag to move along, scroll to zoom, click to jump, double-click to play a line.
- **Dub delay** sets how far the whole dub runs behind the original.

IndexTTS fits each dub to the length of the original line, so after changing the timing that line needs a new dub: click **Dub 1 left** at the top right. With Edge TTS and other models, exporting again is enough.

## 10. Stopping and resuming

- Click **Stop** at the top right. What is finished is kept, and the same button continues with the rest.
- If something fails, the reason appears above the table. **Retry** continues from there.
- After you close and reopen the program, your works are in the list. Tasks that didn't finish are listed too; click **Resume**.
- **If you close the window while something is running**, it asks whether to keep running or stop and quit. In the background it becomes an icon at the bottom right, and a notification appears when it is done.

The computer won't go to sleep by itself during a task. The screen still turns off as usual.

In the list of works, right-click a row (or click **⋯**) to open its folder or delete it. On Windows, deleted works go to the recycle bin.

## 11. Batch processing

A work usually has several tracks. Give the program the whole folder and it recognizes, translates, dubs and exports each track in turn. At the end it can join them into one file, or make a video.

Do one track on its own first, so you know you are happy with the models, the translation and the voice.

### Add a folder

Click **Open folder** and choose a work, or drag the folder into the list. Archives have to be extracted first.

<img src="../../assets/screenshots/en/batch-add.png" width="548" alt="Adding a folder">

Choose the **Output** and click **Add to queue**:

| Output | What you get |
|---|---|
| Bilingual | The original plus the dub |
| Full dub | The original voice removed, leaving the background and the dub. Needs a vocal separation model |
| Both (default) | Both versions. Recognition, translation and dubbing run only once |
| Original + subtitles | No dub, just subtitles for the original |
| Subtitles only | SRT and LRC files |

If a work comes in several formats such as WAV and MP3, **Audio edition** appears; pick one.

#### Check tracks and subtitles

Expand **Tracks** and **More options**:

<img src="../../assets/screenshots/en/batch-tracks.png" width="548" alt="Tracks and more options">

- Unticked tracks are not processed. The arrows change the order, which is also the order they are joined in.
- If the work comes with subtitles or a script, each track has extra choices below it: which file to use, its language, and how to use it. Files are matched by name. **Check the matches before you add the work**: with the wrong file, everything after it is wrong.
  - **Text and times from the subtitles**: skips recognition. Choose this when the subtitles have times.
  - **Times from recognition, text from the script**: choose this when there are no times, or they are off.

#### More options

| Option | Notes |
|---|---|
| Subtitles | Bilingual, translation only, original only |
| Format | **Video** adds a still image. **Audio** is sound only. **Harmonized video** lowers the original and moves the sound and subtitles back; the amounts are under **Settings → Advanced → Batch** |
| Video background | An image from the work, or black |
| Burn in subtitles | Draws the subtitles on the picture |
| Multiple tracks | Merge into one, separate tracks, or both |
| Include bonus tracks | Bonus tracks, samples and free talks are skipped by default |
| Reprocess | Starts from scratch and overwrites earlier results |

A work remembers the recognition, translation and dubbing settings from the moment it is added. Changing the defaults later doesn't affect works in the queue. To use the new ones, click **⋯ → Edit** on that row and save.

### Start

Queued works are at the top of the list and run from top to bottom. Drag them to reorder, or click **⋯**:

- **Process only this one**
- **Edit**, **Move up**, **Remove from queue**. Removing a work doesn't delete anything in its folder

![The list of works](../../assets/screenshots/en/home.png)

Click **Start**. Disk space, video memory, the translation key and the models are checked first. Problems are listed before any file is touched. If it is only a warning, such as tight disk space, you can choose **Start anyway**.

Each row shows the current step and how many lines are done. Click it to see every track. A notification appears when everything is finished.

**Stop** at the top right stops at any time; **Start** then carries on with what is left. Finished works are not run again. To redo one, click **⋯ → Edit**, turn on **Reprocess** and save. Opening the same folder again also takes you to **Edit**.

### Choose a reference voice

With models such as IndexTTS2, the program picks one line from each work as the reference. When it has, a note appears above the list. Click **Choose** to listen, pick another line or use external audio.

If you do nothing, it carries on with its own pick after 60 seconds. Whether it waits, and how long, is under **Settings → Advanced → Batch → Voice reference**. Turn the wait off if you want to leave it running overnight.

**One voice for every work**: after adding works, click **⋯ → One reference for all queued works**, choose a recording and type in what it says. Works added later use it too; **Remove shared reference** stops that. Listen to it before you start, to make sure it is the right person and the right words.

### Get the results

On a finished work, click **⋯ → Open exports folder**. The results are in `AutoFlow输出` inside the work's folder. The original files are not changed.

Every track is a work of its own as well. Expand the row and open one to edit its lines and export it again.

#### Failed and partly done

- **Failed**: the row says why. Fix it and click **⋯ → Retry**; finished parts are not redone. One failure doesn't stop the works after it.
- **Partly done**: the work is finished, but a few lines failed to translate or dub. Lines without a translation have only the original in the subtitles, and lines without a dub keep the original voice. Expand the row to see which ones, then click **Open** to complete them.

A work counts as partly done when no more than 3 lines or 2% failed, whichever is larger; beyond that it counts as failed. Both numbers are under **Settings → Advanced → Batch**.

If you want someone to take a look, click **⋯ → Export diagnostics** and send them the zip. It has the logs, the settings and the numbers of the failed lines, but no keys and no text from the work. It does contain paths from your computer, so look through it first.

**History** at the bottom has the results of earlier runs.

### Defaults

**Settings → Advanced → Batch** holds the starting choices for adding a folder. Changes apply only to works added afterwards.

![Batch defaults](../../assets/screenshots/en/settings-batch.png)

| Group | Contents |
|---|---|
| Batch | Name of the output folder, default format and track layout, whether to translate folder names and track titles, how many lines may fail |
| Subtitle only | How subtitle files are named |
| Harmonized video | How much to lower the original and how far to delay everything |
| Timestamp document | Text to add to the timestamp document that comes with a joined result |
| Voice reference | Whether to wait for you, and for how long |

The default output is under **Settings → General → Output**.

To avoid the translation service completely, for example when you only use subtitles that are already translated, turn off **Translate work folder names** and **Translate track titles** too.

## 12. Subtitles and scripts

If a work comes with subtitles or a script, the model doesn't have to listen for the words. Using the text you have is more accurate, and faster.

### What to do with what you have

| You have | Import it as | Then |
|---|---|---|
| Subtitles in the original language, with times (SRT, VTT, ASS, LRC) | Original | Translate → dub → export |
| Translated subtitles with times | Translation | Dub → export |
| A script in the original language, without times (TXT) | Original | Add times first, see below |

For a new work, set **Lines** to **Import subtitles or script**. The import window opens after you click **Start**.

In an existing work, click **Import subtitles or script** on the right side of the **Recognition** step.

<img src="../../assets/screenshots/en/import-dialog.png" width="548" alt="Import subtitles or script">

Choose a file, or paste the text. A translation goes straight into the translation column and skips the translation step.

If you have one timed file for the original and one for the translation, import both; lines are paired by time. Importing replaces finished dubs and text in the same language, and asks first.

> **Note**: importing replaces all the lines the work already has.

Afterwards, play a few lines and check that the text matches the sound.

About the formats:

- SRT, VTT and ASS have a start and an end for every line and are the most reliable.
- LRC only has start times. The ends are worked out from the next line.
- Subtitles don't need to cover every second. Music, pauses and breathing normally have none.

### Scripts without times

Many works come with a TXT script that has only words. **Without times** offers three ways to handle it:

| Method | Needs | Result |
|---|---|---|
| **Recognize, then correct with the script** (recommended) | A recognition model and a translation key | Times from recognition, text from the script |
| **Align with Qwen3** | The Qwen3 alignment model | Looks for the script directly in the audio. Japanese and English only |
| **Estimate times from length** | Nothing | Spreads the time by text length. Only a start; you adjust each line yourself |

Whichever you use, check a few places, especially for missing lines and at the start and end. Lines that couldn't be matched keep the recognized text and are marked **Check script**. The filter at the top right of the table can show only those.

If a few lines are off, adjust them in [Timing](#9-timing).

### Subtitles without a dub

Set **Output** to **Subtitles only** when you create the work. Or, once it is translated, change **Output** on the **Export** step and click **Export**. You get both SRT and LRC files.

The characters per line are under **Export → More**. The minimum time each one stays on screen is under **All parameters → Subtitle layout**.

### Which subtitles each track uses in a batch

In a batch, subtitles are matched to tracks by file name. You can check and change each one when adding the folder. See [Batch processing](#check-tracks-and-subtitles).

- If every track has timed subtitles, choose **Text and times from the subtitles** and you don't need a recognition model at all.
- If they are all translated already, you don't need translation either.
- Don't mix Japanese and English originals in one work.

## 13. Mixing and spatial following

Once the dub exists, everything about combining it with the original is set on the **Export** step. Changing these settings only requires exporting again, never dubbing again, so feel free to experiment.

### Four kinds of result

| Result | Contains | Good for |
|---|---|---|
| Bilingual | The complete original plus the dub | Most cases. Nothing of the original is lost and the dub sits on top |
| Full dub | Lines with a dub are replaced by it, everything else stays as recorded | When you do not want to hear the original language |
| Dub track only | Only the dub, no original and no background | Mixing it yourself in other software |
| Subtitles only | No audio | When you just want translated subtitles |

Choose the first two, or Subtitles only, under **Output**. The dub track is controlled by **Audio** and is exported along with the result by default.

### Spatial following

In these works the voice often moves: from the left ear to the right, from far to near. An ordinary dub sits in the centre and sounds detached from the original.

With **Spatial following** on (under **Export → More**), the program analyses the left-right position and distance of each original line and places the matching dub line in the same spot. Older versions and some documents call this RTF (original spatial cue transfer).

![More export settings](../../assets/screenshots/en/step4-more.png)

Turning the switch on is usually enough. If it sounds wrong, adjust it under **All parameters → Spatial following parameters**:

| Parameter | What it does | How to adjust |
|---|---|---|
| Strength | Overall strength. 0 is off, 1 follows fully | Lower it if the movement is exaggerated |
| Distance strength | How much the dub gets nearer and farther with the original | Lower it if the dub volume jumps around |
| Tone coloration strength | How much of the original's tone colours the dub | Lower it if the dub sounds muffled or off |
| FFT window, FFT hop divisor | How fine the analysis is | Normally leave alone |
| Processing block | How much audio is processed at once | Lower it if you run out of memory |

Two limits:

- **The original must be stereo.** Mono audio carries no position, so the switch does nothing useful.
- If an original line is too short or too quiet to analyse, that line is placed near the centre. The log says "RTF downgraded". This is not an error.

### Dub timing

**Dub delay**: how long after the original line the dub starts. The default is 0.5 seconds, so the two voices do not land exactly on top of each other. Click **Timing** at the bottom right and change it at the top right of that panel while you listen. The parameter reference calls it **Dub offset**, in milliseconds; negative values bring the dub forward.

**If dub is longer** (under **Export → More**): a translation is often longer than the original line, so the next line is due before this one finishes. There are three ways to handle it:

- **Speed up a little, then delay only if it still does not fit** (default): the line speaks faster up to the cap (**Max speed-up**, 1.4× by default). If it still does not fit, the next line is pushed back so the two never overlap, and later lines return to their original time once there is a gap.
- **Keep timing and speed up if needed**: each line starts at its original time and speaks faster if it would not fit. Past the cap, the line overlaps the next one slightly.
- **Continue after the preceding sentence**: no speed-up and no overlap. Later lines are pushed back, so the dub drifts further behind the original and the result can be longer than the source.

The first mode suits most cases. If many lines are sped up noticeably, the better fix is to go back to the translation step and shorten the translations.

### Volume

If everything is too loud or too quiet, change **Dub volume** on the **Export** step. The unit is decibels: positive is louder, negative quieter.

**All parameters → Volume → Volume processing** has three modes:

- **Follow the original** (default): a quiet original line gets a quiet dub, a loud one a loud dub. This sounds the most natural.
- **Uniform volume**: every dub line is brought to the same level. Use it when the original's volume swings wildly and drags the dub with it.
- **Keep original volume**: the dub stays as loud as the model produced it.

To change one line only, see [Editing lines](#8-editing-lines).

**Output protection** holds the peak limiter that prevents clipping. You rarely need to touch it.

### What needs redoing

| You changed | Redo |
|---|---|
| Spatial following, dub timing, volume, output protection | Export only |
| Bilingual to Full dub | Export only (the first time waits for separation) |
| Whether the original voice of a line is kept or removed | Export only |
| Reference audio quality, pause handling, dub check, the translation | Regenerate the dub of the affected lines |
| Turned vocal separation on or off | Running recognition again is recommended, because the audio it listens to has changed |

## 14. Full dub

Lines with a dub are replaced by it. Everything else is identical to the original file, including breaths, mouth sounds and effects.

### Making a full dub

1. **Download a vocal separation model.** Under **Settings → Models**, in the **Optional** group, take the one marked **Recommended**.
2. **Set Output to Full dub** when you create the work. In an existing work, change **Output** on the **Export** step.
3. **Export.** The first time, the voice is separated first, which takes a while.

The timing is set separately for each version: in the bilingual version the dub starts 0.5 seconds late by default, in the full dub it starts with the original line.

### Lines that are too long

After dubbing with a local voice model, lines that don't fit get a shorter translation and are dubbed again. Only what still doesn't fit is sped up, by 1.25× at most. This needs an LLM service or offline translation, and leaves lines you edited alone. To stop this, turn off **Shorten the translation and dub again when a line is too long** under **All parameters**.

### Automatic dub check

Every dubbed line is checked for silence, missing words, extra content and clipping. With the **Dub check** model installed, every line is also listened to. Lines that fail are redone, and marked in the table if they still fail.

### Keeping or removing the original in one line

**⋯ → Line settings → Original** has three choices:

- **Auto**: replaced if there is a dub, kept otherwise.
- **Keep**: this line keeps the original voice, so the dub is not heard.
- **Remove**: always takes the original voice out.

After an export, lines in which you may still hear the original are marked **Original voice may remain**, with **Keep the original voice** when you open them. This is an estimate from sound energy. It only tells you where listening is worthwhile.

The list next to the player then also has **Full dub**. Switching between it and the original keeps the position, and the loop button repeats the selected line.

### Limits

- **Lines that recognition missed keep the original voice.** Very soft whispers are the most likely. Insert the line by hand, or recognize again with another model.
- **Separation is never perfectly clean.** A replaced line may carry a trace of the original, and background effects may change slightly.
- **Whispers are simulated.** Where the original whispers, the dub is made breathy. It sounds like whispering, but can be drier than the real thing.
- **The dub has no room reverb.** It only follows left and right, near and far.
- **Laughter, sighs and kisses keep the original voice** and are not dubbed.

### Separating in the cloud

Without a GPU, separation can be sent to a cloud service (Replicate, or an endpoint you host). Under **Settings → Advanced → Vocal separation**, set **Method** to Replicate or your own API, and enter the key at the bottom of **Settings → Online services**. This uploads your audio to that service and may cost money.

## 15. Multi-model review

> This is experimental and not necessarily better than using one model. You don't need it for ordinary use.

Recognition models mishear things. With multi-model review, one or two more models listen to the same audio, the places where they wrote something different are picked out, and you decide who is right.

It suits people who need very accurate recognition and don't mind checking each place. It doesn't make the result better by itself; it only helps you find likely mistakes faster.

### What you need

At least two recognition models. For example, Parakeet as the main model, and Kotoba-Whisper or Faster-Whisper for the review. Download them under **Settings → Models**.

### Turn it on

On the **Recognition** step of a work, expand **More → All parameters** and find **Multi-model review**:

1. Turn on the **Multi-model review** switch.
2. Under **Review models**, choose the models that do the review.
3. Leave **Review handling** on **Suggest changes**.

Then run recognition. The main model runs as usual, and the others listen to the same audio afterwards.

If the work is recognized already, you don't have to do it again: click **Review again** in the window described below.

### Go through the differences

Click **Multi-model review (experimental)** under **Recognition → More**.

For each difference:

1. Choose a **Part**.
2. Choose a **Candidate**. What differs from the current text is shown below.
3. Play that part of the original.
4. Decide:
   - The candidate is right: **Use candidate**.
   - The current text is right: **Keep current**.
   - Neither: close the window and fix it in the table.

**Undo last** takes back a wrong click.

What the labels mean:

| Label | Meaning |
|---|---|
| Same text | The models wrote the same thing. They may still all be wrong |
| Different text | They wrote different things; listen to it |
| Not enough evidence | The other models gave nothing reliable, so the current text stays |
| Check the split | The line is split in the wrong place and can't be replaced here; fix it in the table |

Listen twice to numbers and to negations ("is" and "is not"). Those are where models go wrong most often.

### The other buttons

- **Allow re-recognition**: lines you confirmed or replaced are locked, so recognizing again won't overwrite them. This unlocks them.
- **Review again**: runs only the review and leaves the main result alone.
- **Align again**: works out the start and end of each line again once the text is right. Needs the Qwen3 alignment model.

### Automatic changes

With **Review handling** set to **Apply conservative changes**, the program replaces text by itself when it is very sure. The conditions are strict: models of different types must agree on exactly the same text, with no numbers or negations involved.

It can still be wrong. You can undo it like any other change.

### Afterwards

When the original text of a line changes, its translation and dub may no longer fit. Check the translation, edit it or click **Retranslate**, then click **Redub**.

## 16. Settings and storage

### Where to change settings

| Where | What it affects |
|---|---|
| The right side of a work | **Only that work** |
| **Settings → General** and **Settings → Advanced** | **Only works created afterwards.** Existing ones stay as they are |

A new work gets its own copy of the defaults, and from then on the two are separate. To change both, change each of them.

Settings save by themselves. Numbers and text are saved when you click somewhere else.

### General

![General settings](../../assets/screenshots/en/settings-general.png)

| Setting | Notes |
|---|---|
| Interface language | 中文 or English. Only the interface; recognition and dubbing are not affected |
| Theme | System, light or dark |
| Works folder | Where new works are stored. By default inside the program folder. Move it to another drive if space is tight |
| Notify when done | Shows a notification when a task finishes while the window is out of sight |
| Show the interface in | Its own window (default) or the browser. Takes effect at the next start |

**Defaults for new works** are the starting choices for a new work: output, languages, quality, recognition model and voice model.

**Quality** has three levels. **Best quality** is the default. **Fast** is quicker and uses less video memory: shorter chunks, less context for the translation, no check for bad readings, and fewer finishing steps in a full dub. Changing the level never changes the models.

### Advanced

![Advanced settings](../../assets/screenshots/en/advanced.png)

All parameters, on six pages that follow the steps. The recommended value is next to each one. Values you changed are bold, and the arrow puts them back. You can search by name or key, or show **Changed only**.

Some parameters only appear with the matching model or switch. The [parameter reference](PARAMETERS.md) has the meaning and range of each.

A work has its own copy of all of them: **More → All parameters** on the right.

### API keys

Enter them under **Settings → Online services**. All works share them. Online services for recognition, dubbing and vocal separation are further down the same page.

![Online services](../../assets/screenshots/en/keys.png)

Keys are stored as plain text in `.asmr-dubber/config/secrets.json`. Delete that file before you give the program folder to anyone.

[Models and services](BACKENDS.md) covers how to get a key and which model names to use.

### Freeing disk space

![Storage](../../assets/screenshots/en/storage.png)

**Settings → Storage** shows where the space goes. IndexTTS, vocal separation and MOSS each bring their own environment of about 3–9 GB, listed as **Model environments**. Don't delete those or the **Main program environment** by hand.

Three things can be cleared:

| Category | After clearing |
|---|---|
| Temporary files | No effect |
| Export intermediates | The next export takes a few minutes longer |
| Separation results | The next full dub has to separate the voice again, which is slow |

**Clear** first lists what it would delete and asks you to confirm. Originals, lines, translations, dubs and exports are never touched. You can't clear anything while a task is running.

Delete models you don't use under **Settings → Models**. Delete a work with **⋯ → Delete** in the list; on Windows it goes to the recycle bin.

### Where your data is

By default everything is in `.asmr-dubber` inside the program folder:

```text
.asmr-dubber/
  projects/   your works, one folder each
  config/     settings and API keys
  models/     models
  runtimes/   the environment of each model
  cache/      download cache
  logs/       logs
  temp/       temporary files
```

A work's folder holds a copy of the original, the lines and translations (`project.json`), the dub of every line, and the exported audio and subtitles.

**To back up one work**, copy its whole folder; `project.json` alone is not enough. **To back up everything**, copy all of `.asmr-dubber`. If you moved the works folder, back that up as well.

To open a work you copied back from somewhere else, use **⋯ → Open an existing work** above the list.

### Access from another computer

By default only this computer can open the interface. To use it from another device on your network, say the program runs on a desktop with a GPU and you work on a laptop, give it an address to listen on:

```bash
# Linux
bash scripts/linux/run-ui.sh --host 0.0.0.0
```

```powershell
# Windows
.\scripts\windows\run-cli.ps1 ui --host 0.0.0.0 --port 7860
```

A username and password are then required. The username is `asmr` by default, and a random password is printed in the terminal at startup. For a fixed password, set `ASMR_DUBBER_UI_USERNAME` and `ASMR_DUBBER_UI_PASSWORD` before starting.

Do not expose it directly to the public internet.

### Environment variables

For custom setups. Most people never need these.

| Variable | Purpose |
|---|---|
| `ASMR_DUBBER_HOME` | Move the whole data folder elsewhere |
| `ASMR_DUBBER_PROJECTS` | Move only the works folder |
| `ASMR_DUBBER_FFMPEG` | Use a specific FFmpeg |
| `ASMR_DUBBER_ALLOW_EXTERNAL_DOWNLOADS=1` | Allow international download sources for this run |
| `ASMR_DUBBER_UI_USERNAME`, `ASMR_DUBBER_UI_PASSWORD` | Username and password for remote access |
| `MODELSCOPE_API_TOKEN` | Token for private model repositories |

## 17. Downloading and managing models

The [README](../../README.en.md#which-models-to-download) explains which models to download. These are the remaining details.

### Models you rarely need

- **ASMR voice activity detection**: finds the parts where someone speaks before recognition. Good for recordings with long silences. Comes with anime-whisper.
- **Qwen3 alignment**: works out the start and end of each line again. Comes with anime-whisper.
- **Parakeet**: a lighter Japanese recognition model, about 5 GB. New works use it until anime-whisper is installed.
- **Kotoba-Whisper**: another Japanese recognition model, for comparison and review.
- **Qwen3-ASR** (experimental), **Cohere Transcribe 2.0** and **MOSS**: other recognition models. See [Models and services](BACKENDS.md) for the differences.

If you had IndexTTS2 and add IndexTTS-2.5, **Full dub** switches to it for new works. To use it for bilingual works too, change it under **Settings → General**.

### Pausing, switching sources and deleting

You can **Pause** a download at any time and **Resume** later; the same goes for a dropped connection. **Download sources** at the bottom of the page switches between **China mirrors** (ModelScope) and **International sources** (Hugging Face and GitHub).

Installed models have a **Delete** link. It never touches your works or exports. IndexTTS2 and IndexTTS-2.5 also remove their own environments (about 9 GB each). You can't delete a model while a task is running.

### Offline installation

On a computer without internet access, put ASMR Dubber model packs (ZIP files) into the `model-packs` folder inside the program folder, then click **Settings → Models → Import offline model packs**. Don't extract or rename them.

### Paths that are too long

"The file is there but cannot be found" usually means the path is too long. Move the program to a shorter path and turn on "Enable long paths" in Windows (Settings → System → Advanced → File Explorer):

![The Windows long paths switch](../../assets/windows-enable-long-paths.png)

### Updating and moving

When updating from 3.0.x, the button is at the bottom left of the old interface. Afterwards close the black console window first, then open `ASMR-Dubber.exe` again. The new version has its own window instead of a browser tab.

To update by hand, extract the new version over the old folder, or into a new folder and copy all of `.asmr-dubber` from the old one. To move the program, close it and move the whole folder. The first start after an update or a move checks everything again and is slower than usual.

