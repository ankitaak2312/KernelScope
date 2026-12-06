# ptrace and strace

strace uses ptrace. Two modes are supported.

launch: we start the command under strace. Works for any command you can run.
attach: strace -p PID. Works for your own processes. Other users' processes are denied without root.

This WSL kernel has no yama ptrace_scope file, so only the normal rules apply.
On other systems check /proc/sys/kernel/yama/ptrace_scope (1 means children only).
strace slows the traced program, so traces are short and stopped when done.