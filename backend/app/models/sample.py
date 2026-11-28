from typing import Any

from pydantic import BaseModel, Field

from app.services.clock import now


class Sample(BaseModel):
    timestamp: float = Field(default_factory=now)
    pid: int
    source: str  # process, memory, syscall or thread
    data: dict[str, Any]