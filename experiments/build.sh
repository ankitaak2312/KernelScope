#!/bin/bash
set -e
cd "$(dirname "$0")"
mkdir -p bin
gcc -O0 -o bin/cpu_hog cpu_hog/cpu_hog.c
gcc -O0 -o bin/memory_growth memory_growth/memory_growth.c
gcc -O0 -o bin/memory_steady memory_steady/memory_steady.c
gcc -O0 -pthread -o bin/deadlock deadlock/deadlock.c
gcc -O0 -pthread -o bin/deadlock_free deadlock_free/deadlock_free.c
gcc -O0 -pthread -o bin/threads_busy threads_busy/threads_busy.c
echo "built in experiments/bin"
