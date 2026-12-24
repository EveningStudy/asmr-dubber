"""Keep test runs away from the developer's own projects, settings and models."""

from __future__ import annotations

import logging
import os
import shutil
import tempfile

# Set before any test module imports the package, which resolves its folders on import.
_HOME = tempfile.mkdtemp(prefix="asmr-dubber-tests-")
os.environ["ASMR_DUBBER_HOME"] = _HOME


def pytest_unconfigure() -> None:
    logging.shutdown()  # Windows cannot delete a log file that is still open.
    shutil.rmtree(_HOME, ignore_errors=True)
