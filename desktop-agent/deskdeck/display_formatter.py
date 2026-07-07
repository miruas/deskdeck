from __future__ import annotations

from typing import Any

from deskdeck.display_protocol import MENU_PAGES, display_frame_payload


def _value(data: dict[str, Any], path: tuple[str, ...], default: Any = None) -> Any:
    current: Any = data
    for key in path:
        if not isinstance(current, dict) or key not in current:
            return default
        current = current[key]
    return current


def _na(value: Any, suffix: str = "") -> str:
    if value is None:
        return "N/A"
    return f"{value}{suffix}"


def _mbps(bytes_per_second: Any) -> str:
    try:
        return f"{(float(bytes_per_second) * 8 / 1_000_000):.1f}M"
    except (TypeError, ValueError):
        return "N/A"


def build_display_frame(telemetry: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    page = int(state.get("active_page", 0))
    page_count = len(MENU_PAGES)
    page_label = MENU_PAGES[page] if 0 <= page < page_count else MENU_PAGES[0]
    live = "PIN" if state.get("pinned") else ("AUTO" if state.get("auto_rotate") else "LIVE")
    detail = "D" if state.get("detail_mode") else " "

    cpu_percent = _value(telemetry, ("cpu", "percent"), "N/A")
    cpu_temp = _na(_value(telemetry, ("cpu", "temperature_c")), "C")
    mem_used = _value(telemetry, ("memory", "used_gb"), "N/A")
    mem_total = _value(telemetry, ("memory", "total_gb"), "N/A")
    gpu_available = bool(_value(telemetry, ("gpu", "available"), False))
    gpu_util = _value(telemetry, ("gpu", "utilization_percent")) if gpu_available else None
    gpu_temp = _value(telemetry, ("gpu", "temperature_c")) if gpu_available else None
    disk_percent = _value(telemetry, ("disk", "percent"), "N/A")
    disk_read = _mbps(_value(telemetry, ("disk", "read_bps")))
    disk_write = _mbps(_value(telemetry, ("disk", "write_bps")))
    down = _mbps(_value(telemetry, ("network", "download_bps")))
    up = _mbps(_value(telemetry, ("network", "upload_bps")))
    uptime = _value(telemetry, ("system", "uptime"), "N/A")
    host = _value(telemetry, ("system", "hostname"), "LOCAL")
    os_info = _value(telemetry, ("system", "os"), "N/A")

    if page == 0:
        top1 = f"{host}"
        top2 = f"CPU {cpu_percent}% RAM {_value(telemetry, ('memory', 'percent'), 'N/A')}%"
    elif page == 1:
        top1 = f"CPU {cpu_percent}% {cpu_temp}"
        top2 = f"Cores {_value(telemetry, ('cpu', 'logical_cores'), 'N/A')}"
    elif page == 2:
        top1 = f"GPU {_na(gpu_util, '%')}"
        top2 = f"Temp {_na(gpu_temp, 'C')}"
    elif page == 3:
        top1 = f"RAM {mem_used}/{mem_total}G"
        top2 = f"Swap {_value(telemetry, ('swap', 'percent'), 'N/A')}%"
    elif page == 4:
        top1 = f"Disk {disk_percent}%"
        top2 = f"R {disk_read} W {disk_write}"
    elif page == 5:
        top1 = f"Down {down}"
        top2 = f"Up {up}"
    else:
        top1 = f"Up {uptime}"
        top2 = str(os_info)

    bottom1 = f">{page_label} Details" if state.get("detail_mode") else f"> {page_label}"
    bottom2 = f"Page {page + 1}/{page_count} {detail}{live}"
    return display_frame_payload(top1, top2, bottom1, bottom2)
