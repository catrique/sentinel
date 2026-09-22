from datetime import datetime

from pydantic import BaseModel, Field


class CpuCoreMetrics(BaseModel):
    index: int = Field(ge=0)
    percent: float = Field(ge=0, le=100)


class CpuMetrics(BaseModel):
    percent: float = Field(ge=0, le=100)
    physical_cores: int | None = Field(default=None, ge=1)
    logical_cores: int | None = Field(default=None, ge=1)
    cores: list[CpuCoreMetrics]


class MemoryMetrics(BaseModel):
    percent: float = Field(ge=0, le=100)
    total_bytes: int = Field(ge=0)
    used_bytes: int = Field(ge=0)
    available_bytes: int = Field(ge=0)
    cached_bytes: int | None = Field(default=None, ge=0)
    buffers_bytes: int | None = Field(default=None, ge=0)


class SwapMetrics(BaseModel):
    percent: float | None = Field(default=None, ge=0, le=100)
    total_bytes: int | None = Field(default=None, ge=0)
    used_bytes: int | None = Field(default=None, ge=0)
    free_bytes: int | None = Field(default=None, ge=0)
    sin: int | None = Field(default=None, ge=0)
    sout: int | None = Field(default=None, ge=0)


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
    upload_bytes_per_second: float | None = Field(default=None, ge=0)
    download_bytes_per_second: float | None = Field(default=None, ge=0)


class DiskIODeviceMetrics(BaseModel):
    name: str
    read_bytes_total: int = Field(ge=0)
    write_bytes_total: int = Field(ge=0)
    read_count: int = Field(ge=0)
    write_count: int = Field(ge=0)
    read_time: int | None = Field(default=None, ge=0)
    write_time: int | None = Field(default=None, ge=0)
    read_bytes_per_second: float | None = Field(default=None, ge=0)
    write_bytes_per_second: float | None = Field(default=None, ge=0)
    reads_per_second: float | None = Field(default=None, ge=0)
    writes_per_second: float | None = Field(default=None, ge=0)


class DiskIOMetrics(BaseModel):
    read_bytes_total: int = Field(ge=0)
    write_bytes_total: int = Field(ge=0)
    read_count: int = Field(ge=0)
    write_count: int = Field(ge=0)
    read_time: int | None = Field(default=None, ge=0)
    write_time: int | None = Field(default=None, ge=0)
    read_bytes_per_second: float | None = Field(default=None, ge=0)
    write_bytes_per_second: float | None = Field(default=None, ge=0)
    reads_per_second: float | None = Field(default=None, ge=0)
    writes_per_second: float | None = Field(default=None, ge=0)
    devices: list[DiskIODeviceMetrics]


class NetworkInterfaceMetrics(BaseModel):
    name: str
    is_loopback: bool
    bytes_sent: int = Field(ge=0)
    bytes_received: int = Field(ge=0)
    packets_sent: int = Field(ge=0)
    packets_received: int = Field(ge=0)
    errors_in: int = Field(ge=0)
    errors_out: int = Field(ge=0)
    drops_in: int = Field(ge=0)
    drops_out: int = Field(ge=0)
    upload_bytes_per_second: float | None = Field(default=None, ge=0)
    download_bytes_per_second: float | None = Field(default=None, ge=0)
    is_up: bool | None = None
    speed_mbps: int | None = Field(default=None, ge=0)
    mtu: int | None = Field(default=None, ge=0)


class ServerOverviewResponse(BaseModel):
    sampled_at: datetime
    sample_interval_seconds: float | None = Field(default=None, gt=0)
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
    disk_io: DiskIOMetrics | None
    network_interfaces: list[NetworkInterfaceMetrics] = Field(
        default_factory=list,
        exclude=True,
    )
