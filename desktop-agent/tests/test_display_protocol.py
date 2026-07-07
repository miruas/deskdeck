from __future__ import annotations

from deskdeck.display_formatter import _disk_speed, _network_speed, build_display_frame
from deskdeck.display_protocol import (
    MENU_PAGES,
    display_backlight_payload,
    display_frame_payload,
    display_notification_payload,
    lcd_line,
    serialize_display_payload,
)


def _telemetry(server_status: str = "online"):
    return {
        "cpu": {"percent": 42, "temperature_c": None, "logical_cores": 16},
        "memory": {"used_gb": 12.2, "available_gb": 19.8, "total_gb": 32.0, "percent": 38},
        "swap": {"used_gb": 0.4, "total_gb": 8.0, "percent": 5},
        "disk": {"used_gb": 218, "total_gb": 500, "percent": 44, "read_bps": 14_200_000, "write_bps": 7_100_000},
        "network": {"download_bps": 3_037_500, "upload_bps": 387_500, "primary_ipv4": "192.168.1.8"},
        "gpu": {"available": False},
        "system": {"uptime": "3D 04H 22M", "hostname": "DESKTOP-01", "os": "Windows 11"},
        "server": {
            "status": server_status,
            "online": server_status == "online",
            "cpu": {"percent": 12, "temperature_c": 45},
            "memory": {"used_gb": 3.2, "total_gb": 16.0, "percent": 31},
            "load": [0.10, 0.20, 0.15],
            "uptime": "12D 04H 22M",
            "disks": {
                "primary": {
                    "available": True,
                    "mount": "/",
                    "used_bytes": 42 * 1024**3,
                    "total_bytes": 120 * 1024**3,
                    "free_bytes": 78 * 1024**3,
                    "percent": 35,
                },
                "secondary": {
                    "available": True,
                    "mount": "/mnt/data",
                    "used_bytes": 1229 * 1024**3,
                    "total_bytes": 3686 * 1024**3,
                    "free_bytes": 2457 * 1024**3,
                    "percent": 33,
                },
            },
            "docker": {"available": True, "running": 12, "total": 12},
            "failed_systemd_services": 0,
            "services": {"ssh": "ACTIVE", "docker": "ACTIVE"},
        },
    }


def test_ten_menu_pages():
    assert MENU_PAGES == (
        "Overview",
        "PC CPU",
        "PC GPU",
        "PC Memory",
        "PC Disk",
        "PC Network",
        "PC System",
        "Server",
        "Server Disk",
        "Services",
    )


def test_every_formatter_line_is_exactly_16():
    for page in range(10):
        for detail in (False, True):
            frame = build_display_frame(_telemetry(), {"active_page": page, "detail_mode": detail})
            lines = [frame["top"]["line1"], frame["top"]["line2"], frame["bottom"]["line1"], frame["bottom"]["line2"]]
            assert all(len(line) == 16 for line in lines)


def test_ascii_conversion_and_padding():
    assert lcd_line("Çığ öşü ☃") == "Cig osu ?       "


def test_each_page_normal_and_detail_content():
    telemetry = _telemetry()
    expected = {
        0: ("PC C42% R38%", "PC DESKTOP-01"),
        1: ("CPU 42%    N/A", "CORES 16"),
        2: ("GPU NOT AVAIL", "NO NVIDIA GPU"),
        3: ("RAM 12.2/32.0G", "SWAP 0.4/8.0G"),
        4: ("DISK 218/500G", "READ   14.2MB/s"),
        5: ("DOWN  24.3Mb/s", "HOST DESKTOP-01"),
        6: ("WINDOWS 11", "APP v0.1.0"),
        7: ("SRV CPU12   45C", "LOAD .10 .20 .15"),
        8: ("ROOT 42/120G", "DATA 1.2/3.6T"),
        9: ("DOCKER 12/12 UP", "DOCKER ACTIVE"),
    }
    for page, (normal, detail) in expected.items():
        assert build_display_frame(telemetry, {"active_page": page})["top"]["line1"].strip() == normal
        assert build_display_frame(telemetry, {"active_page": page, "detail_mode": True})["top"]["line1"].strip() == detail


def test_bottom_status_modes():
    assert build_display_frame(_telemetry(), {"active_page": 0})["bottom"]["line1"] == "> OVERVIEW      "
    assert build_display_frame(_telemetry(), {"active_page": 1, "detail_mode": True})["bottom"]["line1"] == "> PC CPU DETAIL "
    assert build_display_frame(_telemetry(), {"active_page": 7, "pinned": True})["bottom"]["line2"] == "8/10 PIN        "
    assert build_display_frame(_telemetry(), {"active_page": 9, "auto_rotate": True})["bottom"]["line2"] == "10/10 AUTO      "


def test_server_offline_and_auth_required():
    offline = build_display_frame(_telemetry("offline"), {"active_page": 7})
    assert offline["top"]["line1"].strip() == "SERVER OFFLINE"
    auth = build_display_frame(_telemetry("auth_required"), {"active_page": 7})
    assert auth["top"]["line1"].strip() == "SERVER AUTH"


def test_server_disk_and_services_offline():
    disk = build_display_frame(_telemetry("offline"), {"active_page": 8})
    services = build_display_frame(_telemetry("offline"), {"active_page": 9})
    assert disk["top"]["line2"].strip() == "UNAVAILABLE"
    assert services["top"]["line2"].strip() == "SERVER OFFLINE"


def test_services_failed_service_has_priority():
    telemetry = _telemetry()
    telemetry["server"]["services"] = {"docker": "ACTIVE", "nginx": "FAILED"}

    frame = build_display_frame(telemetry, {"active_page": 9, "detail_mode": True})

    assert frame["top"]["line1"].strip() == "NGINX FAILED"
    assert frame["top"]["line2"].strip() == "DOCKER ACTIVE"


def test_every_formatter_line_is_16_or_less():
    telemetry = _telemetry()
    for page in range(10):
        frame = build_display_frame(telemetry, {"active_page": page})
        lines = [frame["top"]["line1"], frame["top"]["line2"], frame["bottom"]["line1"], frame["bottom"]["line2"]]
        assert all(len(line) <= 16 for line in lines)


def test_cpu_temperature_unavailable_formats_na():
    frame = build_display_frame(
        {"cpu": {"percent": 12, "temperature_c": None, "logical_cores": 8}, "gpu": {"available": False}},
        {"active_page": 1},
    )

    assert "N/A" in frame["top"]["line1"]


def test_gpu_unavailable_formats_na():
    frame = build_display_frame({"gpu": {"available": False}}, {"active_page": 2})

    assert frame["top"]["line1"].strip() == "GPU NOT AVAIL"
    assert frame["top"]["line2"].strip() == "VRAM       N/A"


def test_disk_mb_calculation_does_not_multiply_by_8():
    assert _disk_speed(14_200_000) == "14.2MB/s"


def test_network_mb_calculation_multiplies_by_8():
    assert _network_speed(3_037_500) == "24.3Mb/s"


def test_display_frame_serialization():
    payload = display_frame_payload("CPU 42%    58C", "RAM 9.2 / 32G", "> CPU Details", "Page 2/7  LIVE")
    serialized = serialize_display_payload(payload)

    assert '"type":"display_frame"' in serialized
    assert len(payload["top"]["line1"]) == 16


def test_display_notification_serialization():
    payload = display_notification_payload("bottom", "KEY 4: VS Code", "STARTED", 3000)

    assert payload == {
        "type": "display_notification",
        "target": "bottom",
        "line1": "KEY 4: VS Code  ",
        "line2": "STARTED         ",
        "timeout_ms": 3000,
    }


def test_display_backlight_serialization():
    payload = display_backlight_payload("both", True)

    assert payload == {"type": "display_backlight", "target": "both", "enabled": True}
