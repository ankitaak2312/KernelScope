from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import memory, processes, syscalls
from app.database.db import init_db
from app.services import registry, syscall_session


@asynccontextmanager
async def lifespan(app):
    init_db()
    yield
    registry.stop_all()
    syscall_session.stop_all()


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


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "kernelscope"}