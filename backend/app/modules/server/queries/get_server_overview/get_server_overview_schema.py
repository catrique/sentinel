from datetime import datetime

from pydantic import BaseModel, Field


class CpuMetrics(BaseModel):
    percent: float = Field(ge=0, le=100)
    physical_cores: int | None = Field(default=None, ge=1)
    logical_cores: int | None = Field(default=None, ge=1)


class MemoryMetrics(BaseModel):
    percent: float = Field(ge=0, le=100)
    total_bytes: int = Field(ge=0)
    used_bytes: int = Field(ge=0)
    available_bytes: int = Field(ge=0)


class SwapMetrics(BaseModel):
    percent: float = Field(ge=0, le=100)
    total_bytes: int = Field(ge=0)
    used_bytes: int = Field(ge=0)


class DiskMetrics(BaseModel):
    path: str
    percent: float = Field(ge=0, le=100)
    total_bytes: int = Field(ge=0)
    used_bytes: int = Field(ge=0)
    free_bytes: int = Field(ge=0)


class LoadMetrics(BaseModel):
    one_minute: float
    five_minutes: float
    fifteen_minutes: float


class NetworkMetrics(BaseModel):
    bytes_sent: int = Field(ge=0)
    bytes_received: int = Field(ge=0)
    packets_sent: int = Field(ge=0)
    packets_received: int = Field(ge=0)


class ServerOverviewResponse(BaseModel):
    timestamp: datetime
    hostname: str
    platform: str
    platform_release: str
    architecture: str
    uptime_seconds: int = Field(ge=0)
    boot_time: datetime
    cpu: CpuMetrics
    memory: MemoryMetrics
    swap: SwapMetrics
    disk: DiskMetrics
    load: LoadMetrics | None
    network: NetworkMetrics
