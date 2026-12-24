import os
import sys
from types import SimpleNamespace

import pytest

from asmr_dubber.cuda_memory import can_allocate, release_cuda_memory


def test_workspaces_are_cleared_before_the_cache(monkeypatch) -> None:
    """A workspace left behind pins the block that held the model (3.2 GB measured)."""
    calls: list[str] = []
    cuda = SimpleNamespace(
        is_available=lambda: True,
        synchronize=lambda: calls.append("wait"),
        empty_cache=lambda: calls.append("cache"),
    )
    internals = SimpleNamespace(_cuda_clearCublasWorkspaces=lambda: calls.append("workspaces"))
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(cuda=cuda, _C=internals))
    release_cuda_memory()
    assert calls == ["wait", "workspaces", "cache"]


def test_can_allocate_answers_without_keeping_the_memory() -> None:
    for _ in range(50):
        assert can_allocate(0.1)


@pytest.mark.skipif(os.name != "nt", reason="Linux grants memory it does not have")
def test_can_allocate_refuses_what_the_system_cannot_give() -> None:
    assert not can_allocate(64 * 1024)
