English | [中文](../ARCHITECTURE.md)

[← Back to the README](../../README.en.md)

# Native interface and service architecture

The interface is native HTML/CSS/JS, without frontend build tooling or Gradio. User operations are in the [guide](USER_GUIDE.md).

```text
EXE (launcher/windows: WebView2 window, tray, service watchdog)/scripts → ui.py → http_server.py → API contracts/routes
            → services → pipeline/ASR/translation/TTS/audio/autoflow
            → project and portable state
frontend JSON → API → services → core
CLI → core workflows
```

API validates/routes requests; interface-independent services compose core behavior/persistence. Browser uses token-protected JSON and registered media capabilities. Revision/locks protect concurrent changes.

| Modules | Responsibility |
|---|---|
| launcher/windows | Prepares the runtime, starts and watches the service, shows the window; talks to the page only through the `desktop.js` messages (progress/notify/theme/drop/quit/restart) |
| frontend index/styles | Shell/layout |
| resume/desktop | Returns to the same place after a reload, renews the session after a restart; reports progress and notifications to the window |
| works/new_work/batch*/task_panel | List of works, new work, batch queue, task state |
| projects/project_* | The four steps of a work, imports/review, revising translations, warnings and takes |
| sentence_*/reference/speaker_voices | Table of lines, line settings, merge/split/insert, reference and speaker voices |
| player/wave/timing_panel/dub_timing | Player, waveform, timing panel; `dub_timing` fetches where each dub really lands |
| forms | Catalog-driven controls/autosave |
| session/app | Requests/save queue/polling/navigation/localization |
| models/settings/wizard/updates | Models, settings/cleanup/diagnostics, first setup, updates |
| api_contract/api_contracts/api | Request types/validation/routes |
| services parameters/layout | Single catalog composed from domain types/defaults and layout/conditions |
| services settings/projects/project_* | Scoped configuration/project views/edits/actions/references |
| services project_list/files/native_dialog | List of works, local file pickers and opening files |
| services dub_preview/dub_restore | Dub placement for the timing panel, bringing back a dub on undo |
| services gpu_usage/power | Other programs using video memory, staying awake during tasks |
| services review/models/model_status | Review operations, runtime/model integrity and management |
| services batch* / tasks | Plans/queue/checkpoints, start/progress/cancel/resume/history |
| models/lifecycle/storage | Schema/revision/invalidation/locks/atomic persistence |
| indextts2_worker/indextts25_worker/gpt_batch | Dubbing processes in isolated runtimes; `gpt_batch` decodes speech tokens for several lines together and shrinks the group when video memory runs short |
| registry/runtime manager | Capabilities/install contracts |

Defaults copy at creation. Keys are separate, not in task snapshots; project task results store manifest and UI reloads. Consumed uploads are removed; abandoned uploads expire. Media registration indexes canonical paths. History keeps 50 finished tasks.

Long-operation exclusion protects runtime changes; token/process cancellation preserves completed core checkpoints. Restart marks active tasks interrupted. Cache signatures include relevant text/time/reference/engine/parameters. Cleanup fingerprints cross JSON as strings to preserve precision and are rechecked with locks. Complete recorded model files determine readiness/removal.

Loopback Host allow-list; remote Basic authentication; write token/Origin checks; registered media paths; request/upload limits. It is not an arbitrary file/public anonymous server.

Validate with pytest/Ruff/Pyright and optional real browser regressions native_viewport.cjs/native_cleanup.cjs. Contracts do not prove inference/listening quality. Runtime prompts remain code assets; [PROMPTS](#built-in-prompts).

## How the full dub works

1. **Recognise, translate and dub first**, as for the bilingual version (**Full dub** recommends IndexTTS-2.5 when installed and fits source duration natively during synthesis via `tts_fit_source_duration`). A vocal separation model then splits the original into voice and background.
2. **The voice is removed only inside dubbed sentences.** A span is the sentence start and end with a little room on each side. Its edges snap to the quietest point of the separated voice and fade over 30 ms, and spans less than 150 ms apart are merged. Outside the spans the result is identical, sample for sample, to the original file, so breaths, mouth sounds, effects and the room between sentences stay as recorded.
3. **Following the end of the line.** Recognition often ends a line too early, and a soft tail would leak through. The span follows the separated voice until the line really ends (at most 1.5 s later) and back to its real start (at most 0.6 s earlier), never crossing a neighbouring sentence.
4. **Noise-floor refill and optional residual suppression.** Separation files room and microphone noise under "voice", so a span would otherwise drop to digital silence. The program adds back the missing part of the recording's own noise floor and can apply gentle vocal-band Wiener suppression (`replacement_residual_suppression`).
5. **Dual voice anchors and acoustic matching.** With `tts_dual_voice_anchor` enabled, separate voiced and whispered anchors are selected automatically; during mixing, spectral shape and `60–260 Hz` proximity EQ match the original line, highs above 11 kHz are restored, and harmonic-selective whisper conversion turns voiced harmonics breathy where the original whispers. Spatial following looks only at the separated voice.
6. **Timing and tempo.** Leading/trailing silence is trimmed first, then the dub sits on the original onset; any remaining speed adjustment uses FFmpeg `atempo`, which keeps the pitch (`0.90×–1.25×`). It sounded cleaner than the in-tree phase-locked vocoder in blind listening, so it stays.

### Leftover-voice report

Each time the full dub is exported with the scope **Only dubbed sentences**, the project gets `mix/replacement-report.json`. For every replaced sentence it gives:

- `residual_db`: the energy of "original file minus separated voice" inside the span, relative to the energy of the separated voice, in dB. A larger number means more sound is left after the replacement.
- `uncovered_before_seconds`, `uncovered_after_seconds`: how long, within 2 s just before and after the span, the separated voice is active while no sentence covers it. This usually means recognition missed a line.

A sentence over the threshold has `exceeds` set, is flagged in the table, and offers **Keep the original voice** when you open it. The thresholds are rules of thumb: a residual above −9 dB that is also at least 8 dB above the median replaced sentence, or 0.8 s of voice activity that no sentence covers. They were chosen by trying a few recordings and have not been calibrated on labelled data.

**The report is an energy estimate, not a recognition result.** The program does not run recognition on the original again, so it cannot say whether what remains is speech; it may just as well be an effect the separator left behind. It only tells you where listening is worthwhile.

## Built-in prompts

`src/asmr_dubber/prompts/*.md` are runtime assets, not ordinary documentation. Editing them changes model requests. Do not add documentation language-navigation links to these templates.

| File | Contract |
|---|---|
| `translation.md` | Every input ID once, original order, with `kind` (`speech` or `sound`); the `zh` of a `sound` item follows the sound policy setting |
| `translation-structure.md` | `translations` array with `id`, `zh` and optional `kind`; required placeholders |
| `script-reconciliation.md` | `corrections` ordered by recognition ID; literal `script_quotes`, unchanged audio intervals |

Script quotes contain `id`, exact `quote` and optional literal `skip_before`. Python computes offsets; the model does not count characters. Skips are recorded. Overlap, backward allocation and invented text are rejected. Legacy `script_spans`/`script_ids` responses remain supported under their strict validators.

Malformed batches retry, then retry sentence by sentence. Unresolved items preserve prior recognition/translation and receive a persistent manual-review note. Network/auth/output-limit failures are not relabeled as successful correction. Normal empty matches and failed-validation fallback are distinct.

Reports under `imports/script-reconciliation*-error.json` contain private script text and model responses. Review before sharing. Multi-model audio review does not use these prompts.

Test placeholders, ID order, empty responses, repeated text, skipped directions, cancellation and both source languages. Schema tests establish format safety, not translation accuracy.
