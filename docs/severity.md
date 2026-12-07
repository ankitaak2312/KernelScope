# Severity and correlation criteria

Severity is rule-based. It never changes a finding's confidence.

## Score

`score = magnitude + duration + ongoing - suspected`, floored at 0.

| Part | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| duration (end - start) | < 10 s | < 30 s | < 120 s | 120 s or more |
| ongoing | | still active at the last sample (within 3 s) | | |
| suspected | | -1 if confidence is suspected | | |

Magnitude:

| Finding | 1 | 2 | 3 |
|---|---|---|---|
| cpu_spike (mean CPU in the spike) | 70% or more | 85% or more | 95% or more |
| memory_growth (growth over the interval) | 50 MB (0 below) | 200 MB | 1000 MB |
| repeated_failures (total failures) | 50 (0 below) | 200 | 1000 |

Level: 0-1 info, 2 low, 3-4 medium, 5-6 high, 7 critical.
Caps: memory_growth and repeated_failures never go above high.

Deadlock is a special case, since it does not clear by itself: confirmed is critical, suspected is high.

## Correlation rules (app/analyzers/correlation.py)

| Rule | Fires when | Confidence |
|---|---|---|
| memory_mapping_growth | memory_growth finding, and in its window at least 5 mmap/brk/mremap calls at 0.5/s or more | suspected |
| cpu_user_space | cpu_spike, syscall rate under 100/s in the spike | suspected |
| cpu_syscall_heavy | cpu_spike, syscall rate 1000/s or more | suspected |
| deadlock_futex_idle | deadlock finding, mean CPU under 10%, two or more threads blocked in futex 2 s or more | same as the finding |
| repeated_missing_or_restricted | repeated_failures with ENOENT or EACCES | confirmed |

A rule that has no syscall data, or a rate between the low and high limits, says nothing.