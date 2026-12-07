# KernelScope

A Linux tool that investigates one running process. It reads `/proc`, `pmap` and
`strace`, stores timestamped samples in SQLite, and looks for CPU spikes, memory
growth, repeated failing system calls and deadlocks. Every finding comes with
its evidence, a confidence (`confirmed` for a measured fact, `suspected` for a
pattern that needs follow-up), a severity and suggested next steps. The diagnosis
is rule-based, not AI. KernelScope is read-only toward the process it watches and
never needs root.

## Requirements

- Linux (Ubuntu 22.04+ or WSL2)
- Python 3.11+ with `venv`
- Node.js 20.19+ or 22.12+
- `gcc` (builds the experiment programs), `strace` (system-call tracing),
  `procps` (`pmap`, `ps`), and optionally `gdb` (stack traces)

```bash
sudo apt install python3-venv gcc strace procps gdb
cat /proc/sys/kernel/yama/ptrace_scope   # 0 or "No such file" is fine; 1 limits strace, see docs/ptrace.md
```

## Set up and run

```bash
git clone <repo-url> kernelscope && cd kernelscope

# experiment programs (test targets): built into experiments/bin/
bash experiments/build.sh

# backend: http://localhost:8000 (API docs at /docs)
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

In a second terminal:

```bash
# dashboard: http://localhost:5173
cd frontend
npm install
npm run dev
```

In the dashboard, search for a process, click it, and use the tabs: Overview,
Memory, System calls, Threads and **Investigation** (all collectors together on
one timeline, with findings and a downloadable report).

## Test

From `backend/` with the virtualenv active:

```bash
pytest              # unit tests: parsers, detectors, rules and API (no root needed, about 15 s)
pytest -m e2e -v    # end to end: builds and runs the experiments, investigates each (about 80 s)
```

The end-to-end test checks that `cpu_hog`, `memory_growth` and `deadlock` produce
their findings, and that the controls `memory_steady`, `deadlock_free` and
`threads_busy` produce none. If strace cannot attach on your machine, the two
syscall checks are skipped with the reason and everything else still runs.

## Demo

Follow [`docs/demo-script.md`](docs/demo-script.md): three experiments with their
negative controls, step by step, with the expected result for each.

## Overhead

```bash
source backend/.venv/bin/activate
python experiments/overhead/bench.py      # about 4 minutes, prints Markdown tables
```

Results and the reason the default sampling interval is 1 s:
[`docs/overhead.md`](docs/overhead.md).

## Docker

```bash
docker compose up --build -d              # dashboard http://localhost:5173, API http://localhost:8000
docker compose exec -d backend cpu_hog    # experiments run inside the backend container
```

The backend can only see processes in its own container, so start the
experiments there (see the top of `docker-compose.yml`). Compose adds the
`SYS_PTRACE` capability so strace and gdb work. Investigation history lives in
the `kernelscope-data` volume.

## Project layout

```
backend/      FastAPI app (collectors, analyzers, services, api), tests, fixtures
frontend/     React + TypeScript + ECharts dashboard
experiments/  C test programs (cpu_hog, memory_growth, memory_steady, deadlock,
              deadlock_free, threads_busy) and the overhead benchmark
docs/         design notes and results
```

## Docs

| File | Contents |
| --- | --- |
| [architecture.md](docs/architecture.md) | data flow, and which module handles which OS concept |
| [limitations.md](docs/limitations.md) | ptrace restrictions, lock-ownership availability, sampling gaps |
| [demo-script.md](docs/demo-script.md) | the three-experiment demo |
| [overhead.md](docs/overhead.md) | measured monitoring cost and the default interval |
| [thresholds.md](docs/thresholds.md) | memory-growth detector settings |
| [severity.md](docs/severity.md) | severity scoring and correlation rules |
| [ptrace.md](docs/ptrace.md) | launch and attach tracing, `ptrace_scope` |
