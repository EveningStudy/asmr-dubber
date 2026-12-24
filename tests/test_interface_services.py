"""Server side of the works list, the listening timeline, one-go runs and undo."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from asmr_dubber import pipeline
from asmr_dubber.api import API
from asmr_dubber.audio import probe_audio
from asmr_dubber.errors import ProjectError
from asmr_dubber.models import DubProject, Sentence, load_project, save_project
from asmr_dubber.services import project_operations, settings
from asmr_dubber.services import projects as projects_module
from asmr_dubber.services.application import Application
from asmr_dubber.tts import tts_cache_key

RATE = 16_000


def _tone(path: Path, seconds: float, level: float = 0.2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wave = level * np.sin(2 * np.pi * 220 * np.arange(round(seconds * RATE)) / RATE)
    sf.write(path, wave.astype("float32"), RATE)


def _work(root: Path, name: str, *, lines: int = 3, dubbed: int = 3) -> Path:
    """A work with sentences of 1.5 s every 2 s; the dubs of the first ones exist."""
    folder = root / name
    _tone(folder / "source.wav", lines * 2 + 1)
    sentences = [
        Sentence(
            id=f"s{i:06d}",
            start_seconds=i * 2.0,
            end_seconds=i * 2.0 + 1.5,
            source_text=f"テスト{i}",
            target_text=f"测试{i}",
            status="translated",
        )
        for i in range(lines)
    ]
    project = DubProject(source=probe_audio(folder / "source.wav"), sentences=sentences)
    for sentence in sentences[:dubbed]:
        sentence.tts_attempt = 1
        sentence.tts_file = f"dub/{sentence.id}_1.wav"
        sentence.tts_duration_seconds = 1.2
        sentence.status = "synthesized"
        _tone(folder / sentence.tts_file, 1.2)
        sentence.tts_cache_key = tts_cache_key(project, sentence)
    save_project(project, folder)
    return folder / "project.json"


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("ASMR_DUBBER_HOME", str(tmp_path / "home"))
    (tmp_path / "works").mkdir()
    settings.update({"projects_root": str(tmp_path / "works")})
    return Application(tmp_path / "tasks.json")


def _finished(app, task):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        latest = app.tasks.get(task["id"])
        if latest["status"] not in {"queued", "running", "cancelling"}:
            return latest
        time.sleep(0.01)
    pytest.fail("the task did not finish")


def _start(app, manifest, kind, **extra):
    revision = load_project(manifest)[0].revision
    request = {"kind": kind, "project": str(manifest), "revision": revision, **extra}
    return _finished(app, API(app).call("tasks/start", request))


def test_undo_brings_the_dub_back_only_while_it_still_fits(app, tmp_path):
    manifest = _work(tmp_path / "works", "one")
    before = app.projects.get(str(manifest))
    dub, row = before["sentences"][0], list(before["rows"][0])

    row[5] = "改过的译文"
    edited = app.save_sentence(str(manifest), row, before["revision"])
    assert edited["row"]["tts_file"] is None

    # Handing the old dub to a line that says something else must not attach it.
    kept_out = app.save_sentence(str(manifest), row, edited["revision"], [dub])
    assert kept_out["row"]["tts_file"] is None

    row[5] = dub["target_text"]
    restored = app.save_sentence(str(manifest), row, kept_out["revision"], [dub])
    assert restored["row"]["tts_file"] == dub["tts_file"]
    assert restored["row"]["status"] == "synthesized"
    assert restored["row"]["tts_url"]

    # The same for the whole list, after a merge or a deletion was undone.
    rows = restored["rows"]
    shorter = app.save_table(str(manifest), rows[1:], restored["revision"])
    dubs = [{**dub, "tts_file": "../outside.wav"}, dub]
    whole = app.save_table(str(manifest), rows, shorter["revision"], dubs)
    assert whole["sentences"][0]["tts_file"] == dub["tts_file"]


def test_the_works_list_counts_what_is_left_to_do(app, tmp_path):
    manifest = _work(tmp_path / "works", "book_20260101T000000Z", dubbed=2)
    broken = tmp_path / "works" / "broken" / "project.json"
    broken.parent.mkdir()
    broken.write_text("{", encoding="utf-8")

    listed = {Path(item["manifest"]).parent.name: item for item in app.projects.list()}
    work = listed["book_20260101T000000Z"]
    assert work["title"] == "book"
    counts = ("lines", "translated", "synthesized", "undubbed", "problems")
    assert [work[key] for key in counts] == [3, 3, 2, 1, 0]
    assert work["content"] == "dubbing" and work["exported"] is False
    # One damaged work is named instead of hiding the others.
    assert listed["broken"]["error"]

    project, folder = load_project(manifest)
    project.sentences[0].enabled = False
    project.sentences[1].translation_warning = "译文 15 超出时长预算 11 的 20% 以上"
    save_project(project, folder)
    changed = next(item for item in app.projects.list() if item["title"] == "book")
    assert (changed["lines"], changed["problems"]) == (2, 1)


def test_only_listed_works_go_to_the_recycle_bin(app, tmp_path, monkeypatch):
    recycled = []
    monkeypatch.setattr(projects_module, "recycle", recycled.append)
    manifest = _work(tmp_path / "works", "one", lines=1, dubbed=0)
    elsewhere = _work(tmp_path / "other", "two", lines=1, dubbed=0)
    with pytest.raises(ValueError, match="作品列表"):
        app.delete_project(str(elsewhere))
    assert recycled == []
    assert app.delete_project(str(manifest)) == {"deleted": True}
    assert recycled == [manifest.parent.resolve()]


def test_the_timeline_matches_what_the_mix_will_play(app, tmp_path):
    manifest = _work(tmp_path / "works", "one")
    active, folder = load_project(manifest)
    offset = active.settings.chinese_dubbing_offset_ms / 1000
    active.sentences[1].chinese_audio_gain_db = -6
    save_project(active, folder)

    whole = app.projects.timeline(str(manifest), 0, 3.4)
    assert whole["offset"] == pytest.approx(offset)
    first, second, third = whole["dubs"]
    assert first["start"] == pytest.approx(offset, abs=0.01)
    assert first["duration"] == pytest.approx(1.2, abs=0.01) and first["delay"] == 0
    assert len(first["peaks"]) == 96 and first["skip"] == 0
    # The gain of one line is on top of what the mix does to all of them.
    assert second["gain"] == pytest.approx(first["gain"] - 6, abs=0.1)
    # Dubs outside the asked range are placed but carry no sound.
    assert third["start"] > 3.4 and "peaks" not in third


def test_raw_peaks_can_be_compared_between_ranges(app, tmp_path):
    manifest = _work(tmp_path / "works", "one")
    source = manifest.parent / "source.wav"
    data, rate = sf.read(source)
    data[: rate * 2] *= 0.1
    project, folder = load_project(manifest)
    sf.write(source, data, rate, subtype="FLOAT")
    project.source = probe_audio(source)
    save_project(project, folder)

    def loudest(start, end, **options):
        return max(app.projects.waveform(str(manifest), start, end, 32, **options)["peaks"])

    assert loudest(0, 2) == pytest.approx(loudest(3, 5), rel=0.05)
    assert loudest(0, 2, absolute=True) == pytest.approx(
        0.1 * loudest(3, 5, absolute=True), rel=0.1
    )


def test_one_go_runs_only_the_missing_steps(app, tmp_path, monkeypatch):
    manifest = _work(tmp_path / "works", "one", dubbed=1)
    ran = []
    monkeypatch.setattr(
        app.projects,
        "action",
        lambda request, report, token: ran.append(request["kind"]) or {},
    )
    assert app.projects.pending_stages(str(manifest), "export") == ["synthesize", "export"]
    assert app.projects.pending_stages(str(manifest), "translate") == []
    done = _start(app, manifest, "auto", until="export")
    assert done["status"] == "completed", done
    assert ran == ["synthesize", "export"]

    project, folder = load_project(manifest)
    project.sentences[2].target_text = ""
    project.settings.export_audio = False
    save_project(project, folder)
    assert app.projects.pending_stages(str(manifest), "export") == ["translate", "export"]
    project.sentences = []
    save_project(project, folder)
    assert app.projects.pending_stages(str(manifest), "analyze") == ["analyze"]
    assert app.projects.pending_stages(str(manifest), "translate") == ["analyze", "translate"]


def test_exporting_with_undubbed_lines_needs_the_users_word(app, tmp_path):
    manifest = _work(tmp_path / "works", "one", dubbed=2)
    refused = _start(app, manifest, "export", language="none")
    assert refused["status"] == "failed" and "s000002" in refused["error"]

    done = _start(app, manifest, "export", language="none", allow_missing=True)
    assert done["status"] == "completed", done
    project, folder = load_project(manifest)
    assert project.output_file and (folder / project.output_file).is_file()
    with pytest.raises(ProjectError):
        pipeline.mix_project(project, folder)


def test_a_new_line_with_a_translation_is_ready_to_be_dubbed(app, tmp_path):
    manifest = _work(tmp_path / "works", "one")
    rows = app.projects.get(str(manifest))["rows"]
    added = ["new", True, 5.6, 6.4, "", "新句子", "default", 0.0, True, 0.0]
    project_operations.save_table(str(manifest), [*rows, added])
    line = next(s for s in load_project(manifest)[0].sentences if s.id == "new")
    assert line.status == "translated"
