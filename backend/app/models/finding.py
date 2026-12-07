from typing import Any

from pydantic import BaseModel, Field


class Finding(BaseModel):
    type: str          # memory_growth, cpu_spike, repeated_failures, deadlock
    confidence: str    # confirmed (measured fact) or suspected (needs follow-up)
    start_ts: float
    end_ts: float
    summary: str
    evidence: dict[str, Any] = Field(default_factory=dict)
    severity: str = "info"
    severity_reason: str = ""
    suggestions: list[str] = Field(default_factory=list)
    rule: str = ""         # correlation rule that explained this finding, if any
    explanation: str = ""  # what that rule concluded