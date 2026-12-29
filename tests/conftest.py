import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.dirname(os.path.abspath(__file__))]
if sys.platform != "win32":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from kopya.scanner import Scanner, ScanOptions  # noqa: E402


@pytest.fixture
def scan():
    def run(*roots, excludes=(), **kwargs):
        options = ScanOptions([str(r) for r in roots], [str(e) for e in excludes])
        return Scanner(options, **kwargs).run()

    return run


@pytest.fixture(scope="session")
def media(tmp_path_factory):
    import make_media

    folder = tmp_path_factory.mktemp("media")
    make_media.make_all(str(folder))
    return folder
