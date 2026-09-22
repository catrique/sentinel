import os
import platform
import socket
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

import psutil
from fastapi import Depends

from app.core.config import Settings, get_settings
from app.modules.server.queries.get_server_overview.get_server_overview_schema import (
    CpuCoreMetrics,
    CpuMetrics,
    DiskMetrics,
    LoadMetrics,
    MemoryMetrics,
    NetworkMetrics,
    ServerOverviewResponse,
    SwapMetrics,
)
from app.modules.server.queries.get_top_processes.get_top_processes_schema import (
    ProcessMetrics,
)

PROCESS_CPU_SAMPLE_SECONDS = 0.1
PROCESS_ERRORS = (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess)


class SystemMetricsCollector:
    def __init__(
        self,
        settings: Annotated[Settings, Depends(get_settings)],
    ) -> None:
        self.disk_path = settings.system_disk_path or self._default_disk_path()

    def prime_cpu(self) -> None:
        """Initialize psutil's thread-local, non-blocking CPU counters."""
        psutil.cpu_percent(interval=None)
        psutil.cpu_percent(interval=None, percpu=True)

    def collect_overview(
        self,
        previous: ServerOverviewResponse | None = None,
        sample_interval_seconds: float | None = None,
    ) -> ServerOverviewResponse:
        sampled_at = datetime.now(timezone.utc)
        boot_timestamp = psutil.boot_time()
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage(str(self.disk_path))
        network = psutil.net_io_counters()
        core_percentages = psutil.cpu_percent(interval=None, percpu=True)

        return ServerOverviewResponse(
            sampled_at=sampled_at,
            sample_interval_seconds=sample_interval_seconds,
            hostname=socket.gethostname(),
            platform=platform.system(),
            platform_release=platform.release(),
            architecture=platform.machine(),
            uptime_seconds=max(0, int(sampled_at.timestamp() - boot_timestamp)),
            boot_time=datetime.fromtimestamp(boot_timestamp, timezone.utc),
            cpu=CpuMetrics(
                percent=self._bounded_percent(psutil.cpu_percent(interval=None)),
                physical_cores=psutil.cpu_count(logical=False),
                logical_cores=psutil.cpu_count(logical=True),
                cores=[
                    CpuCoreMetrics(
                        index=index,
                        percent=self._bounded_percent(percent),
                    )
                    for index, percent in enumerate(core_percentages)
                ],
            ),
            memory=MemoryMetrics(
                percent=self._bounded_percent(memory.percent),
                total_bytes=memory.total,
                used_bytes=memory.used,
                available_bytes=memory.available,
                cached_bytes=self._optional_non_negative(memory, 'cached'),
                buffers_bytes=self._optional_non_negative(memory, 'buffers'),
            ),
            swap=self._swap_metrics(),
            disk=DiskMetrics(
                path=str(self.disk_path),
                percent=self._bounded_percent(disk.percent),
                total_bytes=disk.total,
                used_bytes=disk.used,
                free_bytes=disk.free,
            ),
            load=self._load_average(),
            network=NetworkMetrics(
                bytes_sent=network.bytes_sent,
                bytes_received=network.bytes_recv,
                packets_sent=network.packets_sent,
                packets_received=network.packets_recv,
                upload_bytes_per_second=self._network_rate(
                    network.bytes_sent,
                    previous.network.bytes_sent if previous else None,
                    sample_interval_seconds,
                ),
                download_bytes_per_second=self._network_rate(
                    network.bytes_recv,
                    previous.network.bytes_received if previous else None,
                    sample_interval_seconds,
                ),
            ),
        )

    def collect_top_processes(self, limit: int) -> list[ProcessMetrics]:
        processes = list(
            psutil.process_iter(
                ['pid', 'name', 'status', 'memory_percent', 'memory_info']
            )
        )

        sampled_processes = []
        for process in processes:
            try:
                process.cpu_percent(interval=None)
                sampled_processes.append(process)
            except PROCESS_ERRORS:
                continue

        if sampled_processes:
            time.sleep(PROCESS_CPU_SAMPLE_SECONDS)

        metrics: list[ProcessMetrics] = []
        for process in sampled_processes:
            try:
                info = process.info
                memory_info = info.get('memory_info')
                metrics.append(
                    ProcessMetrics(
                        pid=info['pid'],
                        name=info.get('name') or 'Processo sem nome',
                        status=info.get('status') or 'unknown',
                        cpu_percent=max(0.0, float(process.cpu_percent(interval=None))),
                        memory_percent=self._bounded_percent(
                            float(info.get('memory_percent') or 0.0)
                        ),
                        memory_bytes=max(0, int(memory_info.rss if memory_info else 0)),
                    )
                )
            except PROCESS_ERRORS:
                continue

        metrics.sort(
            key=lambda item: (item.cpu_percent, item.memory_percent, item.memory_bytes),
            reverse=True,
        )
        return metrics[:limit]

    @staticmethod
    def _default_disk_path() -> Path:
        anchor = Path.cwd().anchor or Path(__file__).resolve().anchor
        return Path(anchor or os.path.abspath(os.sep))

    @staticmethod
    def _bounded_percent(value: float) -> float:
        return min(100.0, max(0.0, float(value)))

    @staticmethod
    def _optional_non_negative(source: object, name: str) -> int | None:
        value = getattr(source, name, None)
        return max(0, int(value)) if value is not None else None

    @staticmethod
    def _network_rate(
        current: int,
        previous: int | None,
        interval_seconds: float | None,
    ) -> float | None:
        if previous is None or interval_seconds is None or interval_seconds <= 0:
            return None
        return max(0.0, (current - previous) / interval_seconds)

    @staticmethod
    def _load_average() -> LoadMetrics | None:
        get_load_average = getattr(psutil, 'getloadavg', None)
        if get_load_average is None:
            return None
        try:
            one, five, fifteen = get_load_average()
        except (AttributeError, NotImplementedError, OSError, RuntimeError):
            return None
        return LoadMetrics(
            one_minute=one,
            five_minutes=five,
            fifteen_minutes=fifteen,
        )

    @classmethod
    def _swap_metrics(cls) -> SwapMetrics:
        try:
            swap = psutil.swap_memory()
        except (OSError, RuntimeError):
            # Windows may have system performance counters disabled. Swap is
            # optional observability data and must not take down the overview.
            return SwapMetrics(percent=0, total_bytes=0, used_bytes=0)
        return SwapMetrics(
            percent=cls._bounded_percent(swap.percent),
            total_bytes=swap.total,
            used_bytes=swap.used,
        )
