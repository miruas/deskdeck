from __future__ import annotations

from deskdeck.display_formatter import build_display_frame
from deskdeck.display_protocol import (
    display_backlight_payload,
    display_frame_payload,
    display_notification_payload,
    serialize_display_payload,
)


def test_every_formatter_line_is_16_or_less():
    telemetry = {
        "cpu": {"percent": 42, "temperature_c": None, "logical_cores": 16},
        "memory": {"used_gb": 9.2, "total_gb": 32.0, "percent": 58},
        "swap": {"percent": 0},
        "disk": {"percent": 61, "read_bps": 1000, "write_bps": 2000},
        "network": {"download_bps": 3000, "upload_bps": 4000},
        "gpu": {"available": False},
        "system": {"uptime": "3h 12m", "hostname": "DESKTOP", "os": "Windows 11"},
    }

    for page in range(7):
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

    assert "N/A" in frame["top"]["line1"]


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
