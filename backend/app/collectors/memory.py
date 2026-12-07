import subprocess

from app.collectors.base import Collector
from app.collectors.process import AccessDenied, ProcessNotFound
from app.models.sample import Sample

STATUS_KEYS = {
    "VmSize": "vm_size", "VmRSS": "vm_rss", "VmData": "vm_data",
    "VmStk": "vm_stack", "VmSwap": "vm_swap", "RssAnon": "rss_anon",
    "RssFile": "rss_file", "RssShmem": "rss_shmem",
}


def is_zombie(status_text):
    # "State:\tZ (zombie)": the process has exited and only waits to be reaped
    for line in status_text.splitlines():
        if line.startswith("State:"):
            return line.split()[1:2] == ["Z"]
    return False


def parse_mem_status(text):
    out = {}
    for line in text.splitlines():
        key, _, val = line.partition(":")
        if key in STATUS_KEYS:
            out[STATUS_KEYS[key]] = int(val.split()[0]) * 1024  # kB to bytes
    return out


def classify(path):
    if path == "[heap]":
        return "heap"
    if path == "[stack]" or path.startswith("[stack:"):
        return "stack"
    if path.startswith("["):
        return "other"
    if ".so" in path.split("/")[-1]:
        return "library"
    if path == "":
        return "anonymous"
    return "file"


def parse_maps(text):
    rows = []
    for line in text.splitlines():
        parts = line.split(None, 5)
        if len(parts) < 5:
            continue
        start, end = (int(x, 16) for x in parts[0].split("-"))
        path = parts[5].strip() if len(parts) == 6 else ""
        rows.append({
            "start": start, "end": end, "size": end - start,
            "perms": parts[1], "path": path, "kind": classify(path),
        })
    return rows


def summarize_maps(rows):
    out = {}
    for r in rows:
        out[r["kind"]] = out.get(r["kind"], 0) + r["size"]
    return out


def parse_pmap_total(text):
    for line in text.splitlines():
        if line.startswith("total"):
            nums = [int(x) for x in line.replace("kB", "").split() if x.isdigit()]
            if len(nums) >= 3:
                return {"kbytes": nums[0], "rss": nums[1], "dirty": nums[2]}
    return None


def read_text(pid, name):
    try:
        with open(f"/proc/{pid}/{name}") as f:
            return f.read()
    except (FileNotFoundError, ProcessLookupError):
        raise ProcessNotFound(pid)
    except PermissionError:
        raise AccessDenied(pid)


def run_pmap(pid):
    try:
        r = subprocess.run(
            ["pmap", "-x", str(pid)], capture_output=True, text=True, timeout=5
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None  # pmap missing or too slow
    if r.returncode != 0:
        return None
    return parse_pmap_total(r.stdout)


class MemoryCollector(Collector):
    source = "memory"

    def read(self, pid):
        text = read_text(pid, "status")
        if is_zombie(text):
            raise ProcessNotFound(pid)  # exited: its memory is already gone
        status = parse_mem_status(text)
        for key in STATUS_KEYS.values():
            status.setdefault(key, 0)  # kernel threads have no user memory lines
        maps = parse_maps(read_text(pid, "maps"))
        return {
            "pid": pid,
            **status,
            "map_count": len(maps),
            "by_kind": summarize_maps(maps),
        }

    def maps(self, pid):
        return parse_maps(read_text(pid, "maps"))

    def collect(self, pid):
        return [Sample(pid=pid, source=self.source, data=self.read(pid))]