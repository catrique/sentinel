from pydantic import BaseModel, Field


class ProcessMetrics(BaseModel):
    pid: int = Field(ge=0)
    name: str
    status: str
    cpu_percent: float = Field(ge=0)
    memory_percent: float = Field(ge=0, le=100)
    memory_bytes: int = Field(ge=0)
