import shutil

import pytest

from app.collectors.strace_parser import StraceParser
from app.collectors.syscalls import StraceRunner, TraceError

pytestmark = pytest.mark.skipif(
    shutil.which("strace") is None, reason="strace not installed"
)


def test_launch_ls():
    r = StraceRunner()
    r.start(command=["ls", "/tmp"])
    r.wait(timeout=5)
    lines = r.read_new()
    r.cleanup()
    p = StraceParser()
    names = [c["name"] for c in (p.feed(l) for l in lines) if c and c["kind"] == "call"]
    assert names[0] == "execve"
    assert "openat" in names


def test_bad_command():
    r = StraceRunner()
    with pytest.raises(TraceError):
        r.start(command=["/no/such/program"])