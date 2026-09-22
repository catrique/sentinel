import threading
import time
from functools import lru_cache

import psutil

from app.modules.server.queries.get_filesystems.get_filesystems_schema import (
    FilesystemMetrics,
)

FILESYSTEM_CACHE_SECONDS = 30.0
IGNORED_FILESYSTEM_TYPES = {
    'autofs',
    'cgroup',
    'cgroup2',
    'configfs',
    'debugfs',
    'devfs',
    'devtmpfs',
    'fusectl',
    'hugetlbfs',
    'mqueue',
    'proc',
    'pstore',
    'rpc_pipefs',
    'securityfs',
    'sysfs',
    'tracefs',
}
EPHEMERAL_TMPFS_PREFIXES = ('/dev', '/proc', '/run', '/sys')


class FilesystemCollector:
    def __init__(self, cache_seconds: float = FILESYSTEM_CACHE_SECONDS) -> None:
        self._cache_seconds = cache_seconds
        self._cache: list[FilesystemMetrics] | None = None
        self._cached_at = 0.0
        self._lock = threading.Lock()

    def collect(self) -> list[FilesystemMetrics]:
        now = time.monotonic()
        with self._lock:
            if self._cache is not None and now - self._cached_at < self._cache_seconds:
                return list(self._cache)

        filesystems = self._collect_uncached()
        with self._lock:
            self._cache = filesystems
            self._cached_at = now
        return list(filesystems)

    def _collect_uncached(self) -> list[FilesystemMetrics]:
        try:
            partitions = psutil.disk_partitions(all=False)
        except (OSError, RuntimeError):
            return []

        filesystems: list[FilesystemMetrics] = []
        seen_mountpoints: set[str] = set()
        for partition in partitions:
            if not self.is_relevant(partition):
                continue
            if partition.mountpoint in seen_mountpoints:
                continue
            try:
                usage = psutil.disk_usage(partition.mountpoint)
            except (PermissionError, OSError):
                continue
            seen_mountpoints.add(partition.mountpoint)
            filesystems.append(
                FilesystemMetrics(
                    device=partition.device or partition.mountpoint,
                    mountpoint=partition.mountpoint,
                    filesystem_type=partition.fstype or 'unknown',
                    total_bytes=max(0, usage.total),
                    used_bytes=max(0, usage.used),
                    free_bytes=max(0, usage.free),
                    percent=min(100.0, max(0.0, float(usage.percent))),
                )
            )
        return filesystems

    @staticmethod
    def is_relevant(partition: object) -> bool:
        filesystem_type = str(getattr(partition, 'fstype', '')).lower()
        mountpoint = str(getattr(partition, 'mountpoint', ''))
        if filesystem_type in IGNORED_FILESYSTEM_TYPES:
            return False
        if filesystem_type == 'tmpfs' and mountpoint.startswith(EPHEMERAL_TMPFS_PREFIXES):
            return False
        return bool(mountpoint)


@lru_cache
def get_filesystem_collector() -> FilesystemCollector:
    return FilesystemCollector()
