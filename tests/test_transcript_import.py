import json
from pathlib import Path

import pytest

import asmr_dubber.pipeline as pipeline
from asmr_dubber.audio import sha256_file
from asmr_dubber.errors import ProjectError
from asmr_dubber.models import AudioInfo, DubProject, Sentence
from asmr_dubber.transcript_import import parse_transcript


def test_imports_srt_timeline_without_asr(tmp_path: Path) -> None:
    source = tmp_path / "script.srt"
    source.write_text(
        "1\n00:00:01,250 --> 00:00:03,500\nこんにちは。\n\n"
        "2\n00:00:05,000 --> 00:00:07,000\n大丈夫？\n",
        encoding="utf-8",
    )

    parsed = parse_transcript(duration_seconds=10, path=source)

    assert parsed.timed is True
    assert parsed.source_format == "SRT"
    assert [item.ja_text for item in parsed.sentences] == ["こんにちは。", "大丈夫？"]
    assert parsed.sentences[0].start_seconds == pytest.approx(1.25)
    assert parsed.sentences[1].end_seconds == pytest.approx(7.0)


def test_imports_ass_and_removes_style_overrides(tmp_path: Path) -> None:
    source = tmp_path / "script.ass"
    source.write_text(
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        "Dialogue: 0,0:00:02.00,0:00:04.20,Default,,0,0,0,,{\\i1}囁き\\Nです。\n",
        encoding="utf-8",
    )

    parsed = parse_transcript(duration_seconds=8, path=source)

    assert parsed.timed is True
    assert parsed.sentences[0].ja_text == "囁き です。"
    assert parsed.sentences[0].end_seconds == pytest.approx(4.2)


def test_imports_lrc_and_derives_end_times() -> None:
    parsed = parse_transcript(
        duration_seconds=20,
        pasted_text="[00:01.00]一行目\n[00:04.50]二行目\n",
    )

    assert parsed.source_format == "LRC"
    assert parsed.sentences[0].end_seconds == pytest.approx(4.5)
    assert parsed.sentences[1].end_seconds == pytest.approx(8.0)


def test_timed_subtitle_can_be_read_as_untimed_script() -> None:
    parsed = parse_transcript(
        duration_seconds=20,
        pasted_text="[00:01.00]第一句\n[00:04.50]第二句\n",
        language="zh",
        use_embedded_timing=False,
    )

    assert parsed.timed is False
    assert parsed.source_format == "LRC（仅文字）"
    assert [item.zh_text for item in parsed.sentences] == ["第一句", "第二句"]
    assert parsed.sentences[0].start_seconds == pytest.approx(0.0)


def test_plain_script_uses_each_line_and_estimates_by_text_length() -> None:
    parsed = parse_transcript(
        duration_seconds=12,
        pasted_text="短い。\nこれは少し長い台詞です。",
    )

    assert parsed.timed is False
    assert len(parsed.sentences) == 2
    assert parsed.sentences[0].end_seconds < 6
    assert parsed.sentences[-1].end_seconds == pytest.approx(12)


def test_english_single_paragraph_splits_on_ascii_full_stops() -> None:
    parsed = parse_transcript(
        duration_seconds=12,
        pasted_text="Hello there. Please make yourself comfortable.",
        language="en",
    )

    assert [item.source_text for item in parsed.sentences] == [
        "Hello there.",
        "Please make yourself comfortable.",
    ]


def test_reads_shift_jis_dlsite_script(tmp_path: Path) -> None:
    source = tmp_path / "台本.txt"
    source.write_bytes("一行目です。\n二行目です。".encode("cp932"))

    parsed = parse_transcript(duration_seconds=10, path=source)

    assert [item.ja_text for item in parsed.sentences] == ["一行目です。", "二行目です。"]


def test_imports_chinese_srt_as_ready_to_synthesize_text(tmp_path: Path) -> None:
    source = tmp_path / "translated.srt"
    source.write_text(
        "1\n00:00:01,250 --> 00:00:03,500\n你好。\n\n"
        "2\n00:00:05,000 --> 00:00:07,000\n没问题吗？\n",
        encoding="utf-8",
    )

    parsed = parse_transcript(duration_seconds=10, path=source, language="zh")

    assert parsed.language == "zh"
    assert parsed.timed is True
    assert [item.ja_text for item in parsed.sentences] == ["", ""]
    assert [item.zh_text for item in parsed.sentences] == ["你好。", "没问题吗？"]
    assert all(item.status == "translated" for item in parsed.sentences)
    assert parsed.sentences[0].start_seconds == pytest.approx(1.25)
    assert parsed.sentences[1].end_seconds == pytest.approx(7.0)


def test_chinese_plain_script_estimates_timeline_by_text_length() -> None:
    parsed = parse_transcript(
        duration_seconds=12,
        pasted_text="短句。\n这是一句稍微长一些的中文配音台词。",
        language="zh",
    )

    assert parsed.language == "zh"
    assert parsed.timed is False
    assert [item.ja_text for item in parsed.sentences] == ["", ""]
    assert [item.zh_text for item in parsed.sentences] == [
        "短句。",
        "这是一句稍微长一些的中文配音台词。",
    ]
    assert parsed.sentences[0].end_seconds < 6
    assert parsed.sentences[-1].end_seconds == pytest.approx(12)


def _import_project(tmp_path: Path) -> DubProject:
    source = tmp_path / "source.wav"
    source.write_bytes(b"test source")
    return DubProject(
        source=AudioInfo(
            path=source.name,
            sha256=sha256_file(source),
            duration_seconds=10,
            sample_rate=16_000,
            channels=1,
        )
    )


def test_project_import_marks_chinese_script_as_direct_tts_input(tmp_path: Path) -> None:
    project = _import_project(tmp_path)

    result = pipeline.import_project_transcript(
        project,
        tmp_path,
        pasted_text="第一句。\n第二句。",
        script_language="zh",
    )

    assert result["language"] == "zh"
    assert project.asr_language == "中文 (imported 纯文本)"
    assert [item.ja_text for item in project.sentences] == ["", ""]
    assert [item.zh_text for item in project.sentences] == ["第一句。", "第二句。"]
    report = json.loads(
        (tmp_path / "imports" / "latest-transcript.json").read_text(encoding="utf-8")
    )
    assert report["language"] == "zh"
    assert report["plain_timing"] == "estimate"


def test_project_import_marks_english_script_and_uses_existing_faster_whisper(
    tmp_path: Path,
) -> None:
    project = _import_project(tmp_path)

    result = pipeline.import_project_transcript(
        project,
        tmp_path,
        pasted_text="Good evening.\nAre you comfortable?",
        script_language="en",
    )

    assert result["language"] == "en"
    assert project.source_language == "en"
    assert project.settings.asr_backend == "faster_whisper"
    assert project.settings.asr_model == "large-v2"
    assert [item.source_text for item in project.sentences] == [
        "Good evening.",
        "Are you comfortable?",
    ]
    assert project.asr_language == "英语 (imported 纯文本)"


def test_project_import_rejects_qwen_alignment_for_chinese_script(tmp_path: Path) -> None:
    project = _import_project(tmp_path)

    with pytest.raises(ProjectError, match="中文纯台本不能使用 Qwen3"):
        pipeline.import_project_transcript(
            project,
            tmp_path,
            pasted_text="这是中文配音台词。",
            plain_timing="qwen",
            script_language="zh",
        )


def test_untimed_source_script_reuses_asr_timing_and_reconciles_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _import_project(tmp_path)

    def fake_analyze(working: DubProject, *_args: object, **_kwargs: object) -> None:
        from asmr_dubber.models import Sentence

        working.sentences = [
            Sentence(id="s000001", start_seconds=1.0, end_seconds=2.5, source_text="识别错误。")
        ]

    def fake_reconcile(*_args: object, **_kwargs: object) -> tuple[dict[str, str], list[dict]]:
        return {"s000001": "台本正确文本。"}, [{"recognized_ids": ["s000001"]}]

    monkeypatch.setattr(pipeline, "_analyze_project_impl", fake_analyze)
    monkeypatch.setattr(pipeline, "reconcile_script_sentences", fake_reconcile)
    monkeypatch.setattr(pipeline, "resolve_api_key", lambda *_args, **_kwargs: "test-key")

    result = pipeline.import_project_transcript(
        project,
        tmp_path,
        pasted_text="台本正确文本。",
        plain_timing="script_review",
        script_language="ja",
    )

    assert result["script_reconciled"] is True
    assert project.source_language == "ja"
    assert project.asr_language == "日语（ASR + 台本校对）"
    assert project.sentences[0].source_text == "台本正确文本。"
    assert project.sentences[0].start_seconds == pytest.approx(1.0)
    assert project.sentences[0].end_seconds == pytest.approx(2.5)
    report = json.loads(
        (tmp_path / "imports" / "latest-transcript.json").read_text(encoding="utf-8")
    )
    assert report["script_reconciled"] is True


def test_timed_subtitle_stays_direct_even_when_smart_script_mode_is_selected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _import_project(tmp_path)

    def unexpected_reconcile(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("timed subtitles must not invoke smart script reconciliation")

    monkeypatch.setattr(pipeline, "_reconcile_untimed_script", unexpected_reconcile)
    result = pipeline.import_project_transcript(
        project,
        tmp_path,
        pasted_text="1\n00:00:01,000 --> 00:00:02,000\n台本字幕。\n",
        plain_timing="script_review",
        script_language="ja",
    )

    assert result["timed"] is True
    assert result["script_reconciled"] is False
    assert project.sentences[0].source_text == "台本字幕。"
    assert project.sentences[0].start_seconds == pytest.approx(1.0)


def test_untimed_chinese_script_reconciles_translation_without_changing_source_language(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _import_project(tmp_path)

    def fake_analyze(working: DubProject, *_args: object, **_kwargs: object) -> None:
        from asmr_dubber.models import Sentence

        working.sentences = [
            Sentence(id="s000001", start_seconds=2.0, end_seconds=4.0, source_text="おやすみ。")
        ]

    def unexpected_translate(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("中文台本校对不应先完整翻译 ASR 结果")

    def fake_reconcile(*_args: object, **_kwargs: object) -> tuple[dict[str, str], list[dict]]:
        return {"s000001": "好好休息，晚安。"}, []

    monkeypatch.setattr(pipeline, "_analyze_project_impl", fake_analyze)
    monkeypatch.setattr(pipeline, "_translate_project_impl", unexpected_translate)
    monkeypatch.setattr(pipeline, "reconcile_script_sentences", fake_reconcile)
    monkeypatch.setattr(pipeline, "resolve_api_key", lambda *_args, **_kwargs: "test-key")

    result = pipeline.import_project_transcript(
        project,
        tmp_path,
        pasted_text="好好休息，晚安。",
        plain_timing="script_review",
        script_language="zh",
    )

    assert result["script_reconciled"] is True
    assert project.source_language == "ja"
    assert project.sentences[0].source_text == "おやすみ。"
    assert project.sentences[0].zh_text == "好好休息，晚安。"
    assert project.sentences[0].start_seconds == pytest.approx(2.0)


def test_chinese_script_reconciliation_reports_text_that_cannot_fit_window(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = _import_project(tmp_path)
    project.sentences = [
        Sentence(
            id="s000001",
            start_seconds=0.0,
            end_seconds=1.0,
            source_text="短い台詞。",
        )
    ]
    transcript = tmp_path / "script.txt"
    transcript.write_text("这是一句明显无法在一秒时间窗口内正常说完的中文台词。", encoding="utf-8")
    monkeypatch.setattr(
        pipeline,
        "reconcile_script_sentences",
        lambda *_args, **_kwargs: (
            {"s000001": "这是一句明显无法在一秒时间窗口内正常说完的中文台词。"},
            [],
        ),
    )
    monkeypatch.setattr(pipeline, "resolve_api_key", lambda *_args, **_kwargs: "test-key")

    result = pipeline.reconcile_analyzed_project_script(
        project,
        tmp_path,
        transcript_path=transcript,
        script_language="zh",
        start_seconds=0.0,
        end_seconds=2.0,
    )

    assert result["timing_warning_ids"] == ["s000001"]
    assert project.sentences[0].source_text == "短い台詞。"
    assert project.sentences[0].zh_text == "这是一句明显无法在一秒时间窗口内正常说完的中文台词。"


def test_failed_script_review_preserves_sentence_and_marks_diagnostics(tmp_path, monkeypatch):
    from asmr_dubber.services.project_records import diagnostics

    project = _import_project(tmp_path)
    project.sentences = [
        Sentence(
            id="s000001",
            start_seconds=0,
            end_seconds=1,
            source_text="元の台詞",
            zh_text="已有译文",
            tts_file="tts/kept.wav",
        )
    ]
    transcript = tmp_path / "script.txt"
    transcript.write_text("台本", encoding="utf-8")
    monkeypatch.setattr(
        pipeline,
        "reconcile_script_sentences",
        lambda *a, **kw: (
            {"s000001": "元の台詞"},
            [{"needs_review_ids": ["s000001"]}],
        ),
    )
    monkeypatch.setattr(pipeline, "resolve_api_key", lambda *a, **kw: "test")
    result = pipeline.reconcile_analyzed_project_script(
        project,
        tmp_path,
        transcript_path=transcript,
        script_language="ja",
        start_seconds=0,
        end_seconds=2,
    )
    assert result["matched_sentences"] == 0
    assert result["unmatched_ids"] == ["s000001"]
    assert project.sentences[0].zh_text == "已有译文"
    assert project.sentences[0].tts_file == "tts/kept.wav"
    assert "台本待人工校对" in diagnostics(project)


SOURCE_SRT = (
    "1\n00:00:01,000 --> 00:00:03,000\nこんばんは\n\n2\n00:00:03,500 --> 00:00:05,000\nおやすみ\n"
)
TARGET_SRT = "1\n00:00:01,100 --> 00:00:03,100\n晚上好\n\n2\n00:00:03,400 --> 00:00:05,000\n晚安\n"


@pytest.mark.parametrize("order", [("source", "zh"), ("zh", "source")])
def test_timed_subtitles_in_two_languages_are_joined(tmp_path: Path, order) -> None:
    project = _import_project(tmp_path)
    for kind in order:
        path = tmp_path / f"{kind}.srt"
        path.write_text(SOURCE_SRT if kind == "source" else TARGET_SRT, encoding="utf-8")
        pipeline.import_project_transcript(
            project,
            tmp_path,
            transcript_path=path,
            script_language=project.source_language if kind == "source" else "zh",
            script_kind=kind,
        )

    assert [(item.source_text, item.zh_text) for item in project.sentences] == [
        ("こんばんは", "晚上好"),
        ("おやすみ", "晚安"),
    ]
    assert project.source_language == "ja"


def test_a_corrected_original_drops_the_old_translation(tmp_path: Path) -> None:
    project = _import_project(tmp_path)
    for kind, text in (("source", SOURCE_SRT), ("zh", TARGET_SRT), ("source", SOURCE_SRT)):
        path = tmp_path / "lines.srt"
        path.write_text(text, encoding="utf-8")
        pipeline.import_project_transcript(
            project,
            tmp_path,
            transcript_path=path,
            script_language="ja" if kind == "source" else "zh",
            script_kind=kind,
        )
    assert [item.zh_text for item in project.sentences] == ["", ""]
