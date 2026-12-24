"""Starting the list runs only what is not finished; saving a work puts it back in line."""

import pytest

from asmr_dubber.services import batch as batch_module
from asmr_dubber.services.batch import Batch


@pytest.fixture
def service(monkeypatch):
    item = Batch.__new__(Batch)
    monkeypatch.setattr(item, "list", lambda: [{"plan_id": "a"}, {"plan_id": "b"}], raising=False)
    return item


@pytest.mark.parametrize(
    ("request_", "expected"),
    [({}, ["a", "b"]), ({"plans": ["b"]}, ["b"]), ({"plan": "a", "plans": ["b"]}, ["a"])],
)
def test_only_the_wanted_works_run(service, request_, expected):
    assert [item["plan_id"] for item in service.chosen(request_)] == expected


def test_saving_marks_when_the_work_was_put_in_line(service, monkeypatch):
    import threading

    saved = []
    service.lock = threading.RLock()
    monkeypatch.setattr(service, "_save", saved.append, raising=False)
    monkeypatch.setattr(
        batch_module.batch_plan, "build_plan_for_ui", lambda *a, **k: {"plan_id": "a"}
    )
    monkeypatch.setattr(
        batch_module.batch_queue, "replace_plan_in_queue", lambda q, old, new: [new]
    )
    service.save("x", "", [], "audio", "merged", rebuild=True, editing="a")
    assert saved[0][0]["saved_at"] > 0


def test_a_damaged_file_is_named_in_plain_words(monkeypatch, tmp_path):
    from types import SimpleNamespace

    from asmr_dubber.autoflow import processes
    from asmr_dubber.autoflow.errors import VideoPreparerError
    from asmr_dubber.errors import classify_error

    def run(command, *, cwd=None, tail=None):
        tail.append("Error opening input file D:/works/01.mp3.")
        tail.append("Error opening input files: Invalid data found when processing input")
        raise VideoPreparerError("命令执行失败（退出码 3199971401）：ffmpeg.exe")

    monkeypatch.setattr(processes, "run_process", run)
    with pytest.raises(VideoPreparerError, match=r"无法读取“01\.mp3”") as caught:
        processes.run_ffmpeg(SimpleNamespace(ffmpeg="ffmpeg"), ["-i", "01.mp3"])
    assert classify_error(caught.value)[0] == "MEDIA_UNREADABLE"
    # Digits inside a longer number are not an HTTP status.
    assert classify_error(RuntimeError("退出码 3199971401"))[0] == "INTERNAL_ERROR"
