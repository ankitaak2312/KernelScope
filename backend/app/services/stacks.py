import re
import shutil
import subprocess

HEADER = re.compile(r"^Thread (\d+) \((.*)\):\s*$")
LWP = re.compile(r"(?:LWP|process) (\d+)")


def parse_gdb_backtrace(text):
    threads = []
    cur = None
    for line in text.splitlines():
        m = HEADER.match(line)
        if m:
            lwp = LWP.search(m.group(2))
            cur = {"num": int(m.group(1)), "tid": int(lwp.group(1)) if lwp else None,
                   "frames": []}
            threads.append(cur)
        elif cur is not None and line.startswith("#"):
            cur["frames"].append(line.strip())
    return threads


def get_stacks(pid, timeout=20):
    # pauses the process briefly, so this only runs when asked
    if shutil.which("gdb") is None:
        return {"supported": False, "reason": "gdb is not installed", "threads": []}
    try:
        r = subprocess.run(
            ["gdb", "-p", str(pid), "-batch", "-ex", "thread apply all bt"],
            capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {"supported": False, "reason": "gdb timed out", "threads": []}
    text = r.stdout + r.stderr
    if "Operation not permitted" in text or "ptrace" in text and r.returncode != 0:
        return {"supported": False, "reason": "insufficient permissions to attach", "threads": []}
    threads = parse_gdb_backtrace(r.stdout)
    if not threads:
        return {"supported": False, "reason": "gdb returned no stack traces", "threads": []}
    return {"supported": True, "reason": None, "threads": threads}