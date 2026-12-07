import os
import signal
import subprocess
import tempfile
import time


class TraceError(Exception):
    pass


class TracePermissionError(TraceError):
    pass


class StraceRunner:
    def __init__(self):
        self.proc = None
        self.out_path = None
        self.err_path = None
        self.launched = False
        self.offset = 0
        self.partial = b""

    def start(self, pid=None, command=None):
        if (pid is None) == (command is None):
            raise ValueError("give either a pid or a command")
        fd, self.out_path = tempfile.mkstemp(prefix="strace_", suffix=".out")
        os.close(fd)
        fd, self.err_path = tempfile.mkstemp(prefix="strace_", suffix=".err")
        os.close(fd)
        args = ["strace", "-f", "-ttt", "-T", "-o", self.out_path]
        if pid is not None:
            args += ["-p", str(pid)]
        else:
            args += list(command)
            self.launched = True
        try:
            with open(self.err_path, "w") as err:
                self.proc = subprocess.Popen(
                    args,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=err,
                    start_new_session=True,
                )
        except FileNotFoundError:
            self.cleanup()
            raise TraceError("strace is not installed (sudo apt install strace)")
        time.sleep(0.3)
        code = self.proc.poll()
        if code not in (None, 0):
            msg = self.error_text()
            self.cleanup()
            if "not permitted" in msg or "Permission denied" in msg:
                raise TracePermissionError(msg)
            raise TraceError(msg)

    def error_text(self):
        try:
            with open(self.err_path) as f:
                return f.read().strip()
        except (FileNotFoundError, TypeError):
            return ""

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def wait(self, timeout=None):
        self.proc.wait(timeout=timeout)

    def read_new(self):
        with open(self.out_path, "rb") as f:
            f.seek(self.offset)
            chunk = f.read()
            self.offset = f.tell()
        data = self.partial + chunk
        parts = data.split(b"\n")
        self.partial = parts.pop()  # last piece may be half written
        return [p.decode(errors="replace") for p in parts if p.strip()]

    def stop(self):
        if not self.alive():
            return
        try:
            os.killpg(self.proc.pid, signal.SIGINT)
            self.proc.wait(timeout=3)
        except ProcessLookupError:
            pass
        except subprocess.TimeoutExpired:
            os.killpg(self.proc.pid, signal.SIGKILL)
            self.proc.wait()

    def cleanup(self):
        for path in (self.out_path, self.err_path):
            if path:
                try:
                    os.remove(path)
                except FileNotFoundError:
                    pass