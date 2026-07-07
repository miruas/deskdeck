from __future__ import annotations

import json
import re
import shlex
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal

from deskdeck.telemetry import _clamp_percent, _format_uptime, bytes_to_gb

DEFAULT_SHORTCUT_PATH = (
    r"C:\Users\Administrator\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Homeserver.lnk"
)


@dataclass
class HomeserverSettings:
    shortcut_path: str = DEFAULT_SHORTCUT_PATH
    resolved_target: str = ""
    resolved_arguments: str = ""
    ssh_user: str = ""
    ssh_host: str = ""
    ssh_port: int = 22
    identity_file: str = ""
    refresh_interval_ms: int = 3000
    timeout_seconds: int = 5
    primary_disk_path: str = "/"
    secondary_disk_path: str = "/mnt/data"
    services: list[str] | None = None

    def normalized_services(self) -> list[str]:
        values = self.services or ["ssh", "docker"]
        cleaned = []
        for service in values:
            name = str(service).strip()
            if name and re.fullmatch(r"[A-Za-z0-9_.@-]+", name):
                cleaned.append(name)
        return cleaned or ["ssh", "docker"]

    def as_config(self) -> dict[str, Any]:
        data = asdict(self)
        data["services"] = self.normalized_services()
        return data


def resolve_shortcut(path: str = DEFAULT_SHORTCUT_PATH) -> dict[str, str]:
    shortcut = str(path or DEFAULT_SHORTCUT_PATH)
    ps = (
        "$shell = New-Object -ComObject WScript.Shell; "
        f"$sc = $shell.CreateShortcut({json.dumps(shortcut)}); "
        "[pscustomobject]@{TargetPath=$sc.TargetPath;Arguments=$sc.Arguments;"
        "WorkingDirectory=$sc.WorkingDirectory;Description=$sc.Description} | ConvertTo-Json -Compress"
    )
    try:
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return {"TargetPath": "", "Arguments": ""}
    if completed.returncode != 0 or not completed.stdout.strip():
        return {"TargetPath": "", "Arguments": ""}
    try:
        data = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return {"TargetPath": "", "Arguments": ""}
    return {str(key): str(value or "") for key, value in data.items()}


def parse_ssh_arguments(target: str, arguments: str) -> dict[str, Any]:
    command_text = f"{target} {arguments}".strip()
    ssh_text = command_text
    marker = "ssh "
    if marker in command_text.lower():
        index = command_text.lower().find(marker)
        ssh_text = command_text[index:].strip()
        if ssh_text.endswith('"') or ssh_text.endswith("'"):
            ssh_text = ssh_text[:-1]
    try:
        parts = [_strip_quotes(part) for part in shlex.split(ssh_text, posix=False)]
    except ValueError:
        parts = [_strip_quotes(part) for part in ssh_text.split()]
    if parts and Path(parts[0]).name.lower() != "ssh":
        parts = parts[1:]

    parsed: dict[str, Any] = {"ssh_user": "", "ssh_host": "", "ssh_port": 22, "identity_file": ""}
    index = 1 if parts and Path(parts[0]).name.lower() == "ssh" else 0
    while index < len(parts):
        part = parts[index]
        if part == "-i" and index + 1 < len(parts):
            parsed["identity_file"] = parts[index + 1]
            index += 2
            continue
        if part == "-p" and index + 1 < len(parts):
            try:
                parsed["ssh_port"] = int(parts[index + 1])
            except ValueError:
                parsed["ssh_port"] = 22
            index += 2
            continue
        if part in {"-o", "-F", "-J", "-l"}:
            index += 2
            continue
        if part.startswith("-"):
            index += 1
            continue
        destination = part
        if "@" in destination:
            user, host = destination.rsplit("@", 1)
            parsed["ssh_user"] = user
            parsed["ssh_host"] = host
        else:
            parsed["ssh_host"] = destination
        break
    return parsed


def _strip_quotes(value: str) -> str:
    text = str(value).strip()
    while len(text) >= 2 and text[0] == text[-1] and text[0] in {"'", '"'}:
        text = text[1:-1].strip()
    return text


def settings_from_config(raw: dict[str, Any] | None) -> HomeserverSettings:
    data = raw if isinstance(raw, dict) else {}
    shortcut_path = str(data.get("shortcut_path") or DEFAULT_SHORTCUT_PATH)
    resolved = resolve_shortcut(shortcut_path)
    parsed = parse_ssh_arguments(resolved.get("TargetPath", ""), resolved.get("Arguments", ""))
    return HomeserverSettings(
        shortcut_path=shortcut_path,
        resolved_target=str(data.get("resolved_target") or resolved.get("TargetPath", "")),
        resolved_arguments=str(data.get("resolved_arguments") or resolved.get("Arguments", "")),
        ssh_user=str(data.get("ssh_user") or parsed.get("ssh_user") or ""),
        ssh_host=str(data.get("ssh_host") or parsed.get("ssh_host") or ""),
        ssh_port=_safe_int(data.get("ssh_port"), int(parsed.get("ssh_port") or 22), minimum=1),
        identity_file=str(data.get("identity_file") or parsed.get("identity_file") or ""),
        refresh_interval_ms=_safe_int(data.get("refresh_interval_ms"), 3000, minimum=500),
        timeout_seconds=_safe_int(data.get("timeout_seconds"), 5, minimum=1),
        primary_disk_path=str(data.get("primary_disk_path") or "/"),
        secondary_disk_path=str(data.get("secondary_disk_path") or "/mnt/data"),
        services=_normalize_services(data.get("services")),
    )


def _safe_int(value: Any, default: int, minimum: int | None = None) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    if minimum is not None and number < minimum:
        return default
    return number


def _normalize_services(raw: Any) -> list[str]:
    if isinstance(raw, str):
        values = re.split(r"[\n,]+", raw)
    elif isinstance(raw, list):
        values = [str(item) for item in raw]
    else:
        values = ["ssh", "docker"]
    return [value.strip() for value in values if value.strip()]


class HomeserverProvider:
    def __init__(self, settings: HomeserverSettings) -> None:
        self.settings = settings

    def collect(self) -> dict[str, Any]:
        if not self.settings.ssh_host or not self.settings.ssh_user:
            return self._status("offline", "SSH host or user is not configured")
        ssh = shutil.which("ssh") or "ssh"
        destination = f"{self.settings.ssh_user}@{self.settings.ssh_host}"
        command = [
            ssh,
            "-o",
            "BatchMode=yes",
            "-o",
            "IdentitiesOnly=yes",
            "-o",
            "StrictHostKeyChecking=accept-new",
            "-o",
            f"ConnectTimeout={self.settings.timeout_seconds}",
            "-p",
            str(self.settings.ssh_port),
        ]
        if self.settings.identity_file:
            command.extend(["-i", self.settings.identity_file])
        command.extend([destination, "sh", "-s"])

        started = time.monotonic()
        try:
            completed = subprocess.run(
                command,
                input=self._remote_script().replace("\r\n", "\n").encode("utf-8"),
                capture_output=True,
                text=False,
                timeout=max(1, self.settings.timeout_seconds) + 2,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired:
            return self._status("offline", "SSH telemetry timed out")
        except OSError as exc:
            return self._status("offline", f"SSH failed: {exc}")

        latency_ms = int((time.monotonic() - started) * 1000)
        stdout = completed.stdout.decode("utf-8", errors="replace")
        stderr = completed.stderr.decode("utf-8", errors="replace")
        if completed.returncode != 0:
            error = (stderr or stdout or "SSH failed").strip()
            lowered = error.lower()
            if "permission denied" in lowered or "auth" in lowered:
                return self._status("auth_required", error, latency_ms=latency_ms)
            return self._status("offline", error, latency_ms=latency_ms)
        return self._parse_output(stdout, latency_ms)

    def _status(self, status: str, error: str, *, latency_ms: int | None = None) -> dict[str, Any]:
        return {
            "status": status,
            "online": False,
            "last_error": error,
            "last_update": datetime.now().isoformat(timespec="seconds"),
            "latency_ms": latency_ms,
        }

    def _remote_script(self) -> str:
        services = " ".join(shlex.quote(service) for service in self.settings.normalized_services())
        primary = shlex.quote(self.settings.primary_disk_path or "/")
        secondary = shlex.quote(self.settings.secondary_disk_path or "/mnt/data")
        return f"""
emit() {{ printf '%s\\t%s\\n' "$1" "$2"; }}
cpu_line() {{ awk '/^cpu /{{idle=$5+$6; total=0; for(i=2;i<=NF;i++) total+=$i; print idle,total}}' /proc/stat; }}
set -- $(cpu_line); idle1=$1; total1=$2
sleep 0.2
set -- $(cpu_line); idle2=$1; total2=$2
cpu_percent=$(awk -v i1="$idle1" -v t1="$total1" -v i2="$idle2" -v t2="$total2" 'BEGIN{{dt=t2-t1; di=i2-i1; if(dt<=0) print "0"; else printf "%.0f", (100*(dt-di)/dt)}}')
emit HOSTNAME "$(hostname 2>/dev/null)"
if [ -r /etc/os-release ]; then . /etc/os-release; emit OS "${{PRETTY_NAME:-}}"; else emit OS "$(uname -s)"; fi
emit KERNEL "$(uname -r 2>/dev/null)"
emit PRIMARY_IP "$(hostname -I 2>/dev/null | awk '{{print $1}}')"
emit CPU_PERCENT "$cpu_percent"
emit CPU_CORES "$(getconf _NPROCESSORS_ONLN 2>/dev/null || nproc 2>/dev/null)"
emit LOAD "$(cut -d' ' -f1-3 /proc/loadavg 2>/dev/null)"
temp=""
for f in /sys/class/thermal/thermal_zone*/temp /sys/class/hwmon/hwmon*/temp*_input; do
  [ -r "$f" ] || continue
  v=$(cat "$f" 2>/dev/null)
  case "$v" in ''|*[!0-9-]*) continue;; esac
  if [ "$v" -gt 0 ]; then temp=$(awk -v v="$v" 'BEGIN{{printf "%.0f", v/1000}}'); break; fi
done
emit CPU_TEMP "$temp"
awk '/^(MemTotal|MemAvailable|SwapTotal|SwapFree):/ {{print $1,$2}}' /proc/meminfo | while read key value; do emit "$key" "$value"; done
emit UPTIME_SECONDS "$(cut -d. -f1 /proc/uptime 2>/dev/null)"
disk_info() {{
  label="$1"; path="$2"
  if [ -e "$path" ]; then
    df -B1 -P "$path" 2>/dev/null | awk -v label="$label" 'NR==2{{gsub("%","",$5); print "DISK_" label "_AVAILABLE\\t1"; print "DISK_" label "_MOUNT\\t"$6; print "DISK_" label "_TOTAL\\t"$2; print "DISK_" label "_USED\\t"$3; print "DISK_" label "_FREE\\t"$4; print "DISK_" label "_PERCENT\\t"$5}}'
  else
    emit "DISK_${{label}}_AVAILABLE" "0"
  fi
}}
disk_info PRIMARY {primary}
disk_info SECONDARY {secondary}
awk 'BEGIN{{rx=0; tx=0}} $1 !~ /lo:/ && $1 ~ /:/ {{gsub(":","",$1); rx+=$2; tx+=$10}} END{{print "NET_RX\\t"rx; print "NET_TX\\t"tx}}' /proc/net/dev 2>/dev/null
if command -v docker >/dev/null 2>&1; then
  running=$(docker ps -q 2>/dev/null | wc -l | tr -d ' ')
  total=$(docker ps -a -q 2>/dev/null | wc -l | tr -d ' ')
  if [ -n "$running" ] && [ -n "$total" ]; then emit DOCKER_AVAILABLE 1; emit DOCKER_RUNNING "$running"; emit DOCKER_TOTAL "$total"; else emit DOCKER_AVAILABLE 0; fi
else
  emit DOCKER_AVAILABLE 0
fi
if command -v systemctl >/dev/null 2>&1; then
  failed=$(systemctl --failed --type=service --no-legend --plain 2>/dev/null | awk 'NF{{c++}} END{{print c+0}}')
  emit SYSTEMD_FAILED "$failed"
  for svc in {services}; do
    status=$(systemctl is-active "$svc" 2>/dev/null || true)
    [ -n "$status" ] || status="unknown"
    emit "SERVICE_$svc" "$status"
  done
else
  emit SYSTEMD_FAILED 0
  for svc in {services}; do emit "SERVICE_$svc" "unknown"; done
fi
"""

    def _parse_output(self, output: str, latency_ms: int) -> dict[str, Any]:
        data: dict[str, str] = {}
        for line in output.splitlines():
            if "\t" not in line:
                continue
            key, value = line.split("\t", 1)
            data[key.strip()] = value.strip()

        mem_total_kb = _float(data.get("MemTotal:"))
        mem_available_kb = _float(data.get("MemAvailable:"))
        swap_total_kb = _float(data.get("SwapTotal:"))
        swap_free_kb = _float(data.get("SwapFree:"))
        mem_used_kb = max(0.0, (mem_total_kb or 0) - (mem_available_kb or 0))
        swap_used_kb = max(0.0, (swap_total_kb or 0) - (swap_free_kb or 0))
        services = {
            key.removeprefix("SERVICE_"): _normalize_status(value)
            for key, value in data.items()
            if key.startswith("SERVICE_")
        }
        return {
            "status": "online",
            "online": True,
            "hostname": data.get("HOSTNAME") or "homeserver",
            "os": data.get("OS") or "N/A",
            "kernel": data.get("KERNEL") or "N/A",
            "primary_ip": data.get("PRIMARY_IP") or "N/A",
            "last_update": datetime.now().isoformat(timespec="seconds"),
            "latency_ms": latency_ms,
            "last_error": "",
            "cpu": {
                "percent": _clamp_percent(data.get("CPU_PERCENT")),
                "logical_cores": _safe_int(data.get("CPU_CORES"), 0, minimum=0),
                "temperature_c": _optional_float(data.get("CPU_TEMP")),
            },
            "load": [_optional_float(item) or 0.0 for item in str(data.get("LOAD") or "0 0 0").split()[:3]],
            "memory": {
                "used_gb": bytes_to_gb(mem_used_kb * 1024),
                "available_gb": bytes_to_gb((mem_available_kb or 0) * 1024),
                "total_gb": bytes_to_gb((mem_total_kb or 0) * 1024),
                "percent": _clamp_percent((mem_used_kb / mem_total_kb * 100) if mem_total_kb else None),
            },
            "swap": {
                "used_gb": bytes_to_gb(swap_used_kb * 1024),
                "total_gb": bytes_to_gb((swap_total_kb or 0) * 1024),
            },
            "uptime": _format_uptime((_float(data.get("UPTIME_SECONDS")) or 0)),
            "disks": {
                "primary": _parse_disk(data, "PRIMARY", self.settings.primary_disk_path),
                "secondary": _parse_disk(data, "SECONDARY", self.settings.secondary_disk_path),
            },
            "network": {
                "rx_bytes": _safe_int(data.get("NET_RX"), 0, minimum=0),
                "tx_bytes": _safe_int(data.get("NET_TX"), 0, minimum=0),
            },
            "docker": {
                "available": data.get("DOCKER_AVAILABLE") == "1",
                "running": _optional_int(data.get("DOCKER_RUNNING")),
                "total": _optional_int(data.get("DOCKER_TOTAL")),
            },
            "failed_systemd_services": _safe_int(data.get("SYSTEMD_FAILED"), 0, minimum=0),
            "services": services,
        }


def _parse_disk(data: dict[str, str], label: str, path: str) -> dict[str, Any]:
    prefix = f"DISK_{label}_"
    available = data.get(prefix + "AVAILABLE") == "1"
    return {
        "available": available,
        "path": path,
        "mount": data.get(prefix + "MOUNT") or path,
        "total_bytes": _safe_int(data.get(prefix + "TOTAL"), 0, minimum=0),
        "used_bytes": _safe_int(data.get(prefix + "USED"), 0, minimum=0),
        "free_bytes": _safe_int(data.get(prefix + "FREE"), 0, minimum=0),
        "percent": _safe_int(data.get(prefix + "PERCENT"), 0, minimum=0),
    }


def _float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _optional_float(value: Any) -> float | None:
    number = _float(value)
    return round(number, 2) if number is not None else None


def _optional_int(value: Any) -> int | None:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _normalize_status(status: str) -> str:
    value = str(status or "unknown").strip().upper()
    if value == "ACTIVE":
        return "ACTIVE"
    if value == "FAILED":
        return "FAILED"
    if value == "INACTIVE":
        return "INACTIVE"
    return value or "UNKNOWN"


class HomeserverCollector(QObject):
    telemetry_ready = Signal(dict)
    status_changed = Signal(dict)
    error = Signal(str)
    running_changed = Signal(bool)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.settings = settings_from_config({})
        self._provider = HomeserverProvider(self.settings)
        self._enabled = False
        self._pending = False
        self._last_status: str | None = None
        self._last_error: str | None = None
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="deskdeck-homeserver")
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._submit_poll)

    def configure(self, enabled: bool, raw_settings: dict[str, Any] | None) -> HomeserverSettings:
        self.settings = settings_from_config(raw_settings)
        self._provider = HomeserverProvider(self.settings)
        self.stop()
        self._enabled = bool(enabled)
        self.running_changed.emit(self._enabled)
        if self._enabled:
            self._timer.start(max(500, self.settings.refresh_interval_ms))
            self._submit_poll()
        return self.settings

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
        future = self._executor.submit(self._provider.collect)
        future.add_done_callback(self._handle_future)

    def _handle_future(self, future) -> None:  # type: ignore[no-untyped-def]
        self._pending = False
        try:
            payload = future.result()
        except Exception as exc:  # pragma: no cover - defensive thread guard
            payload = {"status": "offline", "online": False, "last_error": str(exc)}
        status = str(payload.get("status") or "offline")
        error = str(payload.get("last_error") or "")
        self.telemetry_ready.emit(payload)
        if status != self._last_status:
            self._last_status = status
            self.status_changed.emit(payload)
        if error and error != self._last_error:
            self._last_error = error
            self.error.emit(error)
