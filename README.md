# KernelScope

Linux process investigation tool. It reads /proc, pmap and strace to inspect one process.

## Run (Ubuntu / WSL2)

Backend:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Backend: http://localhost:8000 (docs at /docs). Dashboard: http://localhost:5173.
