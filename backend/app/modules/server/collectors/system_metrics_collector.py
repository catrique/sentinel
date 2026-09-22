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
    DiskIODeviceMetrics,
    DiskIOMetrics,
    LoadMetrics,
    MemoryMetrics,
    NetworkMetrics,
    NetworkInterfaceMetrics,
    ServerOverviewResponse,
    SwapMetrics,
)
from app.modules.server.queries.get_top_processes.get_top_processes_schema import (
    ProcessMetrics,
)

PROCESS_CPU_SAMPLE_SECONDS = 0.1
PROCESS_ERRORS = (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess)
INTERFACE_STATS_CACHE_SECONDS = 10.0


class SystemMetricsCollector:
    def __init__(
        self,
        settings: Annotated[Settings, Depends(get_settings)],
    ) -> None:
        self.disk_path = settings.system_disk_path or self._default_disk_path()
        self._interface_stats: dict[str, object] = {}
        self._interface_stats_cached_at = 0.0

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
        disk_io = self._disk_io_metrics(previous, sample_interval_seconds)
        network_interfaces = self._network_interfaces(
            previous.network_interfaces if previous else [],
            sample_interval_seconds,
        )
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
            disk_io=disk_io,
            network_interfaces=network_interfaces,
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
        if current < previous:
            return None
        return (current - previous) / interval_seconds

    @classmethod
    def _disk_io_metrics(
        cls,
        previous: ServerOverviewResponse | None,
        interval_seconds: float | None,
    ) -> DiskIOMetrics | None:
        try:
            aggregate = psutil.disk_io_counters()
            per_disk = psutil.disk_io_counters(perdisk=True) or {}
        except (OSError, RuntimeError):
            return None
        if aggregate is None:
            return None

        previous_aggregate = previous.disk_io if previous else None
        previous_devices = {
            device.name: device
            for device in (previous_aggregate.devices if previous_aggregate else [])
        }
        devices = [
            cls._disk_device_metrics(
                name,
                counters,
                previous_devices.get(name),
                interval_seconds,
            )
            for name, counters in sorted(per_disk.items())
        ]
        return DiskIOMetrics(
            **cls._disk_counter_values(
                aggregate,
                previous_aggregate,
                interval_seconds,
            ),
            devices=devices,
        )

    @classmethod
    def _disk_device_metrics(
        cls,
        name: str,
        counters: object,
        previous: DiskIODeviceMetrics | None,
        interval_seconds: float | None,
    ) -> DiskIODeviceMetrics:
        return DiskIODeviceMetrics(
            name=name,
            **cls._disk_counter_values(counters, previous, interval_seconds),
        )

    @classmethod
    def _disk_counter_values(
        cls,
        counters: object,
        previous: DiskIOMetrics | DiskIODeviceMetrics | None,
        interval_seconds: float | None,
    ) -> dict[str, int | float | None]:
        read_bytes = max(0, int(getattr(counters, 'read_bytes', 0)))
        write_bytes = max(0, int(getattr(counters, 'write_bytes', 0)))
        read_count = max(0, int(getattr(counters, 'read_count', 0)))
        write_count = max(0, int(getattr(counters, 'write_count', 0)))
        return {
            'read_bytes_total': read_bytes,
            'write_bytes_total': write_bytes,
            'read_count': read_count,
            'write_count': write_count,
            'read_time': cls._optional_non_negative(counters, 'read_time'),
            'write_time': cls._optional_non_negative(counters, 'write_time'),
            'read_bytes_per_second': cls._counter_rate(
                read_bytes,
                previous.read_bytes_total if previous else None,
                interval_seconds,
            ),
            'write_bytes_per_second': cls._counter_rate(
                write_bytes,
                previous.write_bytes_total if previous else None,
                interval_seconds,
            ),
            'reads_per_second': cls._counter_rate(
                read_count,
                previous.read_count if previous else None,
                interval_seconds,
            ),
            'writes_per_second': cls._counter_rate(
                write_count,
                previous.write_count if previous else None,
                interval_seconds,
            ),
        }

    def _network_interfaces(
        self,
        previous: list[NetworkInterfaceMetrics],
        interval_seconds: float | None,
    ) -> list[NetworkInterfaceMetrics]:
        try:
            counters_by_name = psutil.net_io_counters(pernic=True) or {}
        except (OSError, RuntimeError):
            return []
        stats_by_name = self._get_interface_stats()
        previous_by_name = {interface.name: interface for interface in previous}
        interfaces: list[NetworkInterfaceMetrics] = []
        for name, counters in sorted(counters_by_name.items()):
            prior = previous_by_name.get(name)
            stats = stats_by_name.get(name)
            interfaces.append(
                NetworkInterfaceMetrics(
                    name=name,
                    is_loopback=self._is_loopback(name),
                    bytes_sent=max(0, counters.bytes_sent),
                    bytes_received=max(0, counters.bytes_recv),
                    packets_sent=max(0, counters.packets_sent),
                    packets_received=max(0, counters.packets_recv),
                    errors_in=max(0, counters.errin),
                    errors_out=max(0, counters.errout),
                    drops_in=max(0, counters.dropin),
                    drops_out=max(0, counters.dropout),
                    upload_bytes_per_second=self._counter_rate(
                        counters.bytes_sent,
                        prior.bytes_sent if prior else None,
                        interval_seconds,
                    ),
                    download_bytes_per_second=self._counter_rate(
                        counters.bytes_recv,
                        prior.bytes_received if prior else None,
                        interval_seconds,
                    ),
                    is_up=getattr(stats, 'isup', None),
                    speed_mbps=self._optional_non_negative(stats, 'speed'),
                    mtu=self._optional_non_negative(stats, 'mtu'),
                )
            )
        return interfaces

    def _get_interface_stats(self) -> dict[str, object]:
        now = time.monotonic()
        if now - self._interface_stats_cached_at < INTERFACE_STATS_CACHE_SECONDS:
            return self._interface_stats
        try:
            self._interface_stats = dict(psutil.net_if_stats())
        except (AttributeError, OSError, RuntimeError):
            # Counter data remains useful even when interface state is unavailable.
            pass
        self._interface_stats_cached_at = now
        return self._interface_stats

    @staticmethod
    def _is_loopback(name: str) -> bool:
        normalized = name.casefold()
        return normalized in {'lo', 'lo0', 'loopback'} or 'loopback' in normalized

    @staticmethod
    def _counter_rate(
        current: int,
        previous: int | None,
        interval_seconds: float | None,
    ) -> float | None:
        if previous is None or interval_seconds is None or interval_seconds <= 0:
            return None
        if current < previous:
            return None
        return (current - previous) / interval_seconds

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
            return SwapMetrics()
        return SwapMetrics(
            percent=cls._bounded_percent(swap.percent),
            total_bytes=swap.total,
            used_bytes=swap.used,
            free_bytes=swap.free,
            sin=swap.sin,
            sout=swap.sout,
        )
