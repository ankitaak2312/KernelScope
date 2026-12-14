import os
import pwd
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import investigations, memory, processes, syscalls, threads
from app.database.db import init_db
from app.services import registry, syscall_session, thread_watch


def _current_user():
    try:
        return pwd.getpwuid(os.getuid()).pw_name
    except KeyError:
        return str(os.getuid())


@asynccontextmanager
async def lifespan(app):
    init_db()
    yield
    registry.stop_all()
    syscall_session.stop_all()
    thread_watch.stop_all()


app = FastAPI(title="KernelScope", version="0.1.0", lifespan=lifespan)

# allow the frontend to call the api
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(processes.router)
app.include_router(memory.router)
app.include_router(syscalls.router)
app.include_router(threads.router)
app.include_router(investigations.router)


@app.get("/api/health")
def health():
    # the frontend uses "user" to offer a "mine" filter on the process list
    return {"status": "ok", "service": "kernelscope", "user": _current_user()}