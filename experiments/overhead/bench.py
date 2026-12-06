import subprocess
import sys

SECONDS = 5

WORKERS = {
    "syscall-heavy": (
        "import os, time\n"
        "n = 0\n"
        "end = time.time() + {d}\n"
        "while time.time() < end:\n"
        "    os.stat('/etc/hostname')\n"
        "    n += 1\n"
        "print(n)\n"
    ),
    "compute-only": (
        "import time\n"
        "n = 0\n"
        "end = time.time() + {d}\n"
        "while time.time() < end:\n"
        "    sum(range(1000))\n"
        "    n += 1\n"
        "print(n)\n"
    ),
}

STRACE = ["strace", "-f", "-ttt", "-T", "-o", "/dev/null"]


def rate(prefix, code):
    out = subprocess.run(
        prefix + [sys.executable, "-c", code],
        capture_output=True, text=True,
    ).stdout.strip().splitlines()
    return int(out[-1]) / SECONDS


def main():
    print("| workload | without strace (loops/s) | with strace (loops/s) | slowdown |")
    print("| --- | --- | --- | --- |")
    for name, template in WORKERS.items():
        code = template.format(d=SECONDS)
        plain = rate([], code)
        traced = rate(STRACE, code)
        print(f"| {name} | {plain:,.0f} | {traced:,.0f} | {plain / traced:.1f}x |")


main()