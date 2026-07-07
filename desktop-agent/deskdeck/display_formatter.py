from __future__ import annotations

from typing import Any

from deskdeck.constants import APP_VERSION
from deskdeck.display_protocol import MENU_PAGES, display_frame_payload, lcd_ascii, page_name


def _value(data: dict[str, Any], path: tuple[str, ...], default: Any = None) -> Any:
    current: Any = data
    for key in path:
        if not isinstance(current, dict) or key not in current:
            return default
        current = current[key]
    return current


def _percent(value: Any) -> str:
    try:
        return str(int(round(float(value))))
    except (TypeError, ValueError):
        return "N/A"


def _one_decimal(value: Any) -> str:
    try:
        return f"{float(value):.1f}"
    except (TypeError, ValueError):
        return "N/A"


def _int_value(value: Any) -> str:
    try:
        return str(int(round(float(value))))
    except (TypeError, ValueError):
        return "N/A"


def _temp(value: Any) -> str:
    if value is None:
        return "N/A"
    return f"{_int_value(value)}C"


def _ghz(mhz: Any) -> str:
    try:
        return f"{float(mhz) / 1000:.2f}GHz"
    except (TypeError, ValueError):
        return "N/A"


def _gb(value: Any) -> str:
    return _one_decimal(value)


def _gb_from_mb(value: Any) -> str:
    try:
        return f"{float(value) / 1024:.1f}"
    except (TypeError, ValueError):
        return "N/A"


def _bytes_to_gb(value: Any) -> float | None:
    try:
        return float(value) / (1024**3)
    except (TypeError, ValueError):
        return None


def _storage_amount_gb(gb: Any, *, decimal: bool = False) -> str:
    try:
        number = float(gb)
    except (TypeError, ValueError):
        return "N/A"
    if number >= 1024:
        return f"{number / 1024:.1f}T"
    if decimal:
        return f"{number:.1f}G"
    return f"{number:.0f}G"


def _storage_pair_gb(used_gb: Any, total_gb: Any) -> str:
    try:
        used = float(used_gb)
        total = float(total_gb)
    except (TypeError, ValueError):
        return "N/A"
    if total >= 1024:
        return f"{used / 1024:.1f}/{total / 1024:.1f}T"
    return f"{used:.0f}/{total:.0f}G"


def _disk_speed(bytes_per_second: Any) -> str:
    try:
        value = float(bytes_per_second)
    except (TypeError, ValueError):
        return "N/A"
    units = (("GB/s", 1_000_000_000), ("MB/s", 1_000_000), ("KB/s", 1_000))
    for suffix, divisor in units:
        if abs(value) >= divisor:
            return f"{value / divisor:.1f}{suffix}"
    return f"{value:.0f}B/s"


def _network_speed(bytes_per_second: Any) -> str:
    try:
        bits = float(bytes_per_second) * 8
    except (TypeError, ValueError):
        return "N/A"
    units = (("Gb/s", 1_000_000_000), ("Mb/s", 1_000_000), ("Kb/s", 1_000))
    for suffix, divisor in units:
        if abs(bits) >= divisor:
            return f"{bits / divisor:.1f}{suffix}"
    return f"{bits:.0f}b/s"


def _uptime(value: Any) -> str:
    return str(value or "N/A").upper()


def _host(value: Any) -> str:
    return lcd_ascii(str(value or "N/A").upper())


def _server_status(server: dict[str, Any]) -> str:
    return str(server.get("status") or ("online" if server.get("online") else "offline")).lower()


def _server_online(server: dict[str, Any]) -> bool:
    return _server_status(server) == "online"


def _server_auth_required(server: dict[str, Any]) -> bool:
    return _server_status(server) in {"auth_required", "authentication_required"}


def _disk_entry(server: dict[str, Any], key: str) -> dict[str, Any]:
    disks = server.get("disks", {})
    return disks.get(key, {}) if isinstance(disks, dict) and isinstance(disks.get(key), dict) else {}


def format_overview(telemetry: dict[str, Any], detail: bool) -> tuple[str, str]:
    server = telemetry.get("server", {}) if isinstance(telemetry.get("server"), dict) else {}
    pc_host = _host(_value(telemetry, ("system", "hostname"), "PC"))
    if detail:
        srv = "SRV ONLINE" if _server_online(server) else "SRV OFFLINE"
        return f"PC {pc_host}", srv

    pc_cpu = _percent(_value(telemetry, ("cpu", "percent")))
    pc_ram = _percent(_value(telemetry, ("memory", "percent")))
    if _server_online(server):
        srv_cpu = _percent(_value(server, ("cpu", "percent")))
        srv_ram = _percent(_value(server, ("memory", "percent")))
        srv_line = f"SRV C{srv_cpu}% R{srv_ram}%"
    else:
        srv_line = "SRV OFFLINE"
    return f"PC C{pc_cpu}% R{pc_ram}%", srv_line


def format_pc_cpu(telemetry: dict[str, Any], detail: bool) -> tuple[str, str]:
    if detail:
        return (
            f"CORES {_value(telemetry, ('cpu', 'logical_cores'), 'N/A')}",
            f"UP {_uptime(_value(telemetry, ('system', 'uptime'), 'N/A'))}",
        )
    cpu = _percent(_value(telemetry, ("cpu", "percent")))
    temp = _temp(_value(telemetry, ("cpu", "temperature_c")))
    freq = _ghz(_value(telemetry, ("cpu", "frequency_mhz")))
    return f"CPU {cpu}%    {temp}", f"FREQ    {freq}"


def format_pc_gpu(telemetry: dict[str, Any], detail: bool) -> tuple[str, str]:
    gpu = telemetry.get("gpu", {}) if isinstance(telemetry.get("gpu"), dict) else {}
    if not gpu.get("available"):
        return ("NO NVIDIA GPU", "CHECK PROVIDER") if detail else ("GPU NOT AVAIL", "VRAM       N/A")
    if detail:
        fan = _percent(gpu.get("fan_speed_percent"))
        power = _int_value(gpu.get("power_draw_w"))
        return f"FAN {fan}% PWR {power}W", str(gpu.get("name") or "NVIDIA GPU").upper()
    util = _percent(gpu.get("utilization_percent"))
    temp = _temp(gpu.get("temperature_c"))
    return f"GPU {util}%     {temp}", f"VRAM {_gb_from_mb(gpu.get('vram_used_mb'))}/{_gb_from_mb(gpu.get('vram_total_mb'))}G"


def format_pc_memory(telemetry: dict[str, Any], detail: bool) -> tuple[str, str]:
    if detail:
        swap_total = _value(telemetry, ("swap", "total_gb"), 0)
        try:
            has_swap = float(swap_total) > 0
        except (TypeError, ValueError):
            has_swap = False
        swap_line = (
            f"SWAP {_gb(_value(telemetry, ('swap', 'used_gb')))}/{_gb(swap_total)}G"
            if has_swap
            else "SWAP OFF"
        )
        return swap_line, f"AVAIL     {_gb(_value(telemetry, ('memory', 'available_gb')))}G"
    return (
        f"RAM {_gb(_value(telemetry, ('memory', 'used_gb')))}/{_gb(_value(telemetry, ('memory', 'total_gb')))}G",
        f"USED       {_percent(_value(telemetry, ('memory', 'percent')))}%",
    )


def format_pc_disk(telemetry: dict[str, Any], detail: bool) -> tuple[str, str]:
    if detail:
        return (
            f"READ   {_disk_speed(_value(telemetry, ('disk', 'read_bps')))}",
            f"WRITE  {_disk_speed(_value(telemetry, ('disk', 'write_bps')))}",
        )
    return (
        f"DISK {_storage_pair_gb(_value(telemetry, ('disk', 'used_gb')), _value(telemetry, ('disk', 'total_gb')))}",
        f"USED       {_percent(_value(telemetry, ('disk', 'percent')))}%",
    )


def format_pc_network(telemetry: dict[str, Any], detail: bool) -> tuple[str, str]:
    if detail:
        return (
            f"HOST {_host(_value(telemetry, ('system', 'hostname'), 'N/A'))}",
            f"IP {_value(telemetry, ('network', 'primary_ipv4'), 'N/A') or 'N/A'}",
        )
    return (
        f"DOWN  {_network_speed(_value(telemetry, ('network', 'download_bps')))}",
        f"UP    {_network_speed(_value(telemetry, ('network', 'upload_bps')))}",
    )


def format_pc_system(telemetry: dict[str, Any], detail: bool, state: dict[str, Any] | None = None) -> tuple[str, str]:
    state = state or {}
    if detail:
        firmware = state.get("firmware_version")
        if firmware:
            fw_line = f"FW  v{firmware}"
        elif state.get("serial_connected"):
            fw_line = "FW WAITING"
        else:
            fw_line = "FW OFFLINE"
        return f"APP v{state.get('app_version', APP_VERSION)}", fw_line
    return str(_value(telemetry, ("system", "os"), "N/A")).upper(), f"UP {_uptime(_value(telemetry, ('system', 'uptime'), 'N/A'))}"


def format_server(telemetry: dict[str, Any], detail: bool) -> tuple[str, str]:
    server = telemetry.get("server", {}) if isinstance(telemetry.get("server"), dict) else {}
    if _server_auth_required(server):
        return "SERVER AUTH", "PASSWORD NEEDED"
    if not _server_online(server):
        return "SERVER OFFLINE", "SSH UNAVAILABLE"
    if detail:
        load = server.get("load", [])
        load_values = list(load)[:3] if isinstance(load, (list, tuple)) else []
        load_text = " ".join(f"{float(item):.2f}".lstrip("0") for item in load_values) if len(load_values) == 3 else "N/A"
        return f"LOAD {load_text}", f"UP {_uptime(server.get('uptime'))}"
    cpu = _percent(_value(server, ("cpu", "percent")))
    temp = _temp(_value(server, ("cpu", "temperature_c")))
    return f"SRV CPU{cpu}   {temp}", f"RAM {_gb(_value(server, ('memory', 'used_gb')))}/{_gb(_value(server, ('memory', 'total_gb')))}G"


def format_server_disk(telemetry: dict[str, Any], detail: bool) -> tuple[str, str]:
    server = telemetry.get("server", {}) if isinstance(telemetry.get("server"), dict) else {}
    if not _server_online(server):
        return "SERVER DISK", "UNAVAILABLE"
    primary = _disk_entry(server, "primary")
    secondary = _disk_entry(server, "secondary")
    disk = secondary if detail and secondary.get("available") else primary
    if detail and not secondary.get("available"):
        free = _storage_amount_gb(_bytes_to_gb(primary.get("free_bytes")), decimal=True)
        return f"FREE      {free}", f"MOUNT {primary.get('mount') or primary.get('path') or '/'}"
    label = "DATA" if disk is secondary else "ROOT"
    pair = _storage_pair_gb(_bytes_to_gb(disk.get("used_bytes")), _bytes_to_gb(disk.get("total_bytes")))
    return f"{label} {pair}", f"USED       {_percent(disk.get('percent'))}%"


def format_services(telemetry: dict[str, Any], detail: bool) -> tuple[str, str]:
    server = telemetry.get("server", {}) if isinstance(telemetry.get("server"), dict) else {}
    if not _server_online(server):
        return "SERVICES", "SERVER OFFLINE"
    services = server.get("services", {}) if isinstance(server.get("services"), dict) else {}
    docker = server.get("docker", {}) if isinstance(server.get("docker"), dict) else {}
    if not detail:
        running = docker.get("running")
        total = docker.get("total")
        docker_line = f"DOCKER {running}/{total} UP" if running is not None and total is not None else "DOCKER      N/A"
        return docker_line, f"SYSTEMD {_int_value(server.get('failed_systemd_services', 0))} FAIL"

    items: list[tuple[str, str]] = []
    for name, status in services.items():
        items.append((str(name).upper(), str(status).upper()))
    items.sort(key=lambda item: (0 if item[1] == "FAILED" else 1, item[0]))
    if not items:
        items = [("SSH", "ACTIVE"), ("DOCKER", "ACTIVE" if docker.get("available") else "N/A")]
    first = items[0] if items else ("SERVICES", "N/A")
    second = items[1] if len(items) > 1 else ("SYSTEMD", f"{_int_value(server.get('failed_systemd_services', 0))} FAIL")
    return f"{first[0]} {first[1]}", f"{second[0]} {second[1]}"


def format_bottom_status(state: dict[str, Any]) -> tuple[str, str]:
    page = int(state.get("active_page", 0))
    detail = bool(state.get("detail_mode"))
    page_count = len(MENU_PAGES)
    label = page_name(page).upper()
    status = "PIN" if state.get("pinned") else ("AUTO" if state.get("auto_rotate") else "LIVE")
    suffix = " DETAIL" if detail else ""
    return f"> {label}{suffix}", f"{page + 1}/{page_count} {status}"


PAGE_FORMATTERS = (
    format_overview,
    format_pc_cpu,
    format_pc_gpu,
    format_pc_memory,
    format_pc_disk,
    format_pc_network,
    format_pc_system,
    format_server,
    format_server_disk,
    format_services,
)


def build_display_frame(telemetry: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    page = int(state.get("active_page", 0))
    if not 0 <= page < len(PAGE_FORMATTERS):
        page = 0
    detail = bool(state.get("detail_mode"))
    formatter = PAGE_FORMATTERS[page]
    if formatter is format_pc_system:
        top1, top2 = format_pc_system(telemetry, detail, state)
    else:
        top1, top2 = formatter(telemetry, detail)  # type: ignore[misc]
    bottom1, bottom2 = format_bottom_status({**state, "active_page": page})
    return display_frame_payload(top1, top2, bottom1, bottom2)
