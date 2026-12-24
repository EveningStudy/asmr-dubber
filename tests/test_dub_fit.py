"""Full dubs shorten a translation that is too long instead of only speeding it up."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from asmr_dubber import dub_fit, pipeline
from asmr_dubber.audio import probe_audio
from asmr_dubber.errors import OperationCancelledError, TranslationError
from asmr_dubber.models import DubProject, ProjectSettings, Sentence, save_project

LONG = "这是一句非常非常非常长的中文配音台词"


def _tone(path: Path, seconds: float, rate: int = 16_000) -> None:
    time = np.arange(round(rate * seconds)) / rate
    sf.write(path, (0.2 * np.sin(2 * np.pi * 220 * time)).astype(np.float32), rate)


@pytest.fixture
def project(tmp_path: Path) -> DubProject:
    _tone(tmp_path / "source.wav", 12.0)
    made = DubProject(
        source=probe_audio(tmp_path / "source.wav"),
        settings=ProjectSettings(
            tts_backend="indextts2_5", separation_enabled=True, separation_mix_mode="replace"
        ),
    )
    for number, (start, text, seconds) in enumerate(
        ((0.0, "你好呀大家", 1.0), (2.0, LONG, 4.0), (4.0, LONG, 4.0), (7.0, "嗯", 1.0)), 1
    ):
        name = f"s{number:06d}"
        _tone(tmp_path / f"{name}.wav", seconds)
        made.sentences.append(
            Sentence(
                id=name,
                start_seconds=start,
                end_seconds=start + 1.5,
                source_text="長い台詞",
                target_text=text,
                status="synthesized",
                tts_file=f"{name}.wav",
                tts_duration_seconds=seconds,
            )
        )
    save_project(made, tmp_path)
    return made


def test_only_lines_that_do_not_fit_are_shortened(project, tmp_path, monkeypatch) -> None:
    project.sentences[2].review_locked = True  # edited by hand
    lines, rate = dub_fit.long_lines(project, tmp_path)
    assert [line.id for line in lines] == ["s000002"]
    assert rate == pytest.approx(len(LONG) / 4.0, abs=0.6)

    def translate(_project, _directory, *, sentence_ids, compress, spoken_rate, **_options):
        assert compress and spoken_rate == pytest.approx(rate)
        assert sentence_ids == ["s000002"]
        project.sentences[1].target_text = "这句很长"

    monkeypatch.setattr(pipeline, "_translate_project_impl", translate)
    everything = {sentence.id for sentence in project.sentences}
    assert dub_fit.shorten_long_lines(project, tmp_path, everything) == ["s000002"]
    assert dub_fit.shorten_long_lines(project, tmp_path, {"s000001"}) == []


def test_a_failed_translation_keeps_the_dub_but_cancelling_stops(
    project, tmp_path, monkeypatch
) -> None:
    def fail_with(error):
        def translate(*_args, **_options):
            raise error

        monkeypatch.setattr(pipeline, "_translate_project_impl", translate)
        return dub_fit.shorten_long_lines(project, tmp_path, {"s000002"})

    assert fail_with(TranslationError("没有网络")) == []
    with pytest.raises(OperationCancelledError):
        fail_with(OperationCancelledError("已取消"))


@pytest.mark.parametrize(
    "changes",
    [
        {"separation_mix_mode": "bilingual"},
        {"tts_backend": "edge_tts"},  # online voices are not asked twice
        {"translation_provider": "deepl"},
        {"replacement_shorten_long_lines": False},
    ],
)
def test_when_lines_are_left_alone(project, changes) -> None:
    assert dub_fit.shortens_long_lines(project)
    for name, value in changes.items():
        setattr(project.settings, name, value)
    assert not dub_fit.shortens_long_lines(project)


def test_shortened_lines_are_dubbed_again_once(project, tmp_path, monkeypatch) -> None:
    dubbed = []

    def synthesize(_project, _directory, sentence_ids=None, **_options):
        dubbed.append(sentence_ids)
        if sentence_ids is None:
            project.sentences[1].tts_cache_key = f"take-{len(dubbed)}"

    seen = []
    monkeypatch.setattr(pipeline, "_synthesize_project_impl", synthesize)
    monkeypatch.setattr(
        dub_fit,
        "shorten_long_lines",
        lambda _project, _directory, fresh, **_options: seen.append(fresh) or ["s000002"],
    )
    pipeline.synthesize_project(project, tmp_path)
    assert dubbed == [None, ["s000002"]] and seen == [{"s000002"}]
    pipeline.synthesize_project(project, tmp_path, sentence_ids=["s000001"])
    assert dubbed[2:] == [["s000001"]]
