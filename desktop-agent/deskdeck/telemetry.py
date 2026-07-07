from __future__ import annotations

import os
import platform
import shutil
import socket
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, Protocol

from PySide6.QtCore import QObject, QTimer, Signal

try:
    import psutil
except ImportError:  # pragma: no cover - runtime dependency
    psutil = None


def _clamp_percent(value: Any) -> int:
    try:
        number = round(float(value))
    except (TypeError, ValueError):
        return 0
    return max(0, min(100, int(number)))


def _format_uptime(seconds: float) -> str:
    total_minutes = max(0, int(seconds // 60))
    days = total_minutes // 1440
    hours = (total_minutes % 1440) // 60
    minutes = total_minutes % 60
    if days > 0:
        return f"{days}D {hours:02d}H {minutes:02d}M"
    if hours > 0:
        return f"{hours}H {minutes:02d}M"
    return f"{minutes}M"


def bytes_to_gb(value: float) -> float:
    return round(float(value) / (1024**3), 1)


def primary_ipv4_address() -> str | None:
    if psutil is not None:
        for addresses in psutil.net_if_addrs().values():
            for address in addresses:
                if getattr(address, "family", None) == socket.AF_INET and not str(address.address).startswith("127."):
                    return str(address.address)
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            ip = sock.getsockname()[0]
            return ip if not ip.startswith("127.") else None
    except OSError:
        return None


class CpuTemperatureProvider(Protocol):
    def read_temperature_c(self) -> float | None:
        ...


class NoCpuTemperatureProvider:
    def read_temperature_c(self) -> float | None:
        return None


@dataclass(frozen=True)
class GpuTelemetry:
    available: bool = False
    utilization_percent: int | None = None
    temperature_c: int | None = None
    vram_used_mb: int | None = None
    vram_total_mb: int | None = None
    fan_speed_percent: int | None = None
    power_draw_w: float | None = None
    name: str | None = None


class GpuProvider(Protocol):
    def collect(self) -> GpuTelemetry:
        ...


class NvidiaSmiProvider:
    QUERY_FIELDS = (
        "name",
        "utilization.gpu",
        "temperature.gpu",
        "memory.used",
        "memory.total",
        "fan.speed",
        "power.draw",
    )

    def __init__(self, executable: str | None = None) -> None:
        self.executable = executable or shutil.which("nvidia-smi")

    def collect(self) -> GpuTelemetry:
        if not self.executable:
            return GpuTelemetry()
        command = [
            self.executable,
            f"--query-gpu={','.join(self.QUERY_FIELDS)}",
            "--format=csv,noheader,nounits",
        ]
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=1.0,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.SubprocessError):
            return GpuTelemetry()
        if completed.returncode != 0:
            return GpuTelemetry()
        return self.parse_csv_line(completed.stdout.strip().splitlines()[0] if completed.stdout.strip() else "")

    @staticmethod
    def parse_csv_line(line: str) -> GpuTelemetry:
        parts = [part.strip() for part in line.split(",")]
        if len(parts) < 7:
            return GpuTelemetry()
        return GpuTelemetry(
            available=True,
            name=parts[0] or None,
            utilization_percent=_optional_int(parts[1]),
            temperature_c=_optional_int(parts[2]),
            vram_used_mb=_optional_int(parts[3]),
            vram_total_mb=_optional_int(parts[4]),
            fan_speed_percent=_optional_int(parts[5]),
            power_draw_w=_optional_float(parts[6]),
        )


def _optional_int(value: str) -> int | None:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _optional_float(value: str) -> float | None:
    try:
        return round(float(value), 1)
    except (TypeError, ValueError):
        return None


@dataclass
class CounterSample:
    timestamp: float
    read_bytes: int = 0
    write_bytes: int = 0
    sent_bytes: int = 0
    recv_bytes: int = 0


class RateCalculator:
    def __init__(self) -> None:
        self._last: CounterSample | None = None

    def disk_rates(self, sample: CounterSample) -> dict[str, float]:
        if self._last is None:
            self._last = sample
            return {"read_bps": 0.0, "write_bps": 0.0}
        elapsed = max(0.001, sample.timestamp - self._last.timestamp)
        read_bps = max(0.0, (sample.read_bytes - self._last.read_bytes) / elapsed)
        write_bps = max(0.0, (sample.write_bytes - self._last.write_bytes) / elapsed)
        self._last = sample
        return {"read_bps": read_bps, "write_bps": write_bps}

    def network_rates(self, sample: CounterSample) -> dict[str, float]:
        if self._last is None:
            self._last = sample
            return {"download_bps": 0.0, "upload_bps": 0.0}
        elapsed = max(0.001, sample.timestamp - self._last.timestamp)
        download_bps = max(0.0, (sample.recv_bytes - self._last.recv_bytes) / elapsed)
        upload_bps = max(0.0, (sample.sent_bytes - self._last.sent_bytes) / elapsed)
        self._last = sample
        return {"download_bps": download_bps, "upload_bps": upload_bps}


class TelemetryProvider:
    def __init__(
        self,
        *,
        cpu_temperature_provider: CpuTemperatureProvider | None = None,
        gpu_provider: GpuProvider | None = None,
    ) -> None:
        self.cpu_temperature_provider = cpu_temperature_provider or NoCpuTemperatureProvider()
        self.gpu_provider = gpu_provider or NvidiaSmiProvider()
        self.disk_rate = RateCalculator()
        self.network_rate = RateCalculator()

    def collect(self, disk_path: str = "C:\\") -> dict[str, Any]:
        if psutil is None:
            raise RuntimeError("psutil is not installed")

        now = time.monotonic()
        path = disk_path if disk_path and os.path.exists(disk_path) else "C:\\"
        vm = psutil.virtual_memory()
        swap = psutil.swap_memory()
        disk = psutil.disk_usage(path)
        disk_io = psutil.disk_io_counters()
        net_io = psutil.net_io_counters()
        freq = psutil.cpu_freq()
        boot_time = psutil.boot_time()
        disk_rates = self.disk_rate.disk_rates(
            CounterSample(now, read_bytes=getattr(disk_io, "read_bytes", 0), write_bytes=getattr(disk_io, "write_bytes", 0))
        )
        network_rates = self.network_rate.network_rates(
            CounterSample(now, sent_bytes=getattr(net_io, "bytes_sent", 0), recv_bytes=getattr(net_io, "bytes_recv", 0))
        )
        gpu = self.gpu_provider.collect()
        cpu_temp = self.cpu_temperature_provider.read_temperature_c()

        return {
            "cpu": {
                "percent": _clamp_percent(psutil.cpu_percent(interval=None)),
                "logical_cores": psutil.cpu_count(logical=True) or 0,
                "frequency_mhz": round(freq.current, 1) if freq else None,
                "temperature_c": round(cpu_temp, 1) if cpu_temp is not None else None,
            },
            "memory": {
                "used_gb": bytes_to_gb(vm.used),
                "available_gb": bytes_to_gb(vm.available),
                "total_gb": bytes_to_gb(vm.total),
                "percent": _clamp_percent(vm.percent),
            },
            "swap": {
                "used_gb": bytes_to_gb(swap.used),
                "total_gb": bytes_to_gb(swap.total),
                "percent": _clamp_percent(swap.percent),
            },
            "disk": {
                "path": path,
                "used_gb": bytes_to_gb(disk.used),
                "total_gb": bytes_to_gb(disk.total),
                "percent": _clamp_percent(disk.percent),
                **disk_rates,
            },
            "network": {**network_rates, "primary_ipv4": primary_ipv4_address()},
            "gpu": gpu.__dict__,
            "system": {
                "uptime": _format_uptime(time.time() - boot_time),
                "hostname": socket.gethostname().upper()[:12] or "LOCAL",
                "os": f"{platform.system()} {platform.release()}",
            },
        }


def collect_local_telemetry(disk_path: str = "C:\\") -> dict[str, Any]:
    return TelemetryProvider().collect(disk_path)


class TelemetryCollector(QObject):
    telemetry_ready = Signal(dict)
    error = Signal(str)
    running_changed = Signal(bool)

    def __init__(self, parent: QObject | None = None, provider: TelemetryProvider | None = None) -> None:
        super().__init__(parent)
        self._disk_path = "C:\\"
        self._provider = provider or TelemetryProvider()
        self._error_reported = False
        self._enabled = False
        self._pending = False
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="deskdeck-telemetry")
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._submit_poll)

    def configure(self, enabled: bool, interval_ms: int, disk_path: str = "C:\\") -> None:
        self._disk_path = str(disk_path or "C:\\")
        self.stop()
        self._enabled = bool(enabled)
        self.running_changed.emit(self._enabled)
        if not self._enabled:
            return
        interval = max(250, int(interval_ms))
        if psutil is not None:
            psutil.cpu_percent(interval=None)
        self._timer.start(interval)
        self._submit_poll()

    def stop(self) -> None:
        self._timer.stop()
        if self._enabled:
            self._enabled = False
            self.running_changed.emit(False)

    def shutdown(self) -> None:
        self.stop()
        self._executor.shutdown(wait=False, cancel_futures=True)

    def force_refresh(self) -> None:
        self._submit_poll()

    def _submit_poll(self) -> None:
        if self._pending:
            return
        self._pending = True
        future = self._executor.submit(self._provider.collect, self._disk_path)
        future.add_done_callback(self._handle_future)

    def _handle_future(self, future) -> None:  # type: ignore[no-untyped-def]
        self._pending = False
        try:
            self.telemetry_ready.emit(future.result())
        except RuntimeError as exc:
            if not self._error_reported:
                self._error_reported = True
                self.error.emit(str(exc))
        except OSError as exc:
            if not self._error_reported:
                self._error_reported = True
                self.error.emit(f"Telemetry read failed: {exc}")
