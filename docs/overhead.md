# Monitoring overhead

Stage 1 idle (dashboard open, process list polling every 2 s):
backend CPU about 13 %, RSS about 30 MB

## strace overhead (Stage 3)

| workload | without strace (loops/s) | with strace (loops/s) | slowdown |
| --- | --- | --- | --- |
| syscall-heavy | 907,905 | 11,447 | 79.3x |
| compute-only | 101,117 | 96,276 | 1.1x |

strace stops the traced program at every syscall entry and exit, so the cost depends on the syscall rate, not CPU use. Traces are short for this reason: they stop after 20 s by default (300 s at most) and only one runs at a time.
