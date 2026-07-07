from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

LCD_WIDTH = 16
MENU_PAGES = ("Overview", "CPU", "GPU", "Memory", "Disk", "Network", "System")


def lcd_line(text: Any) -> str:
    value = "" if text is None else str(text)
    return value[:LCD_WIDTH].ljust(LCD_WIDTH)


@dataclass(frozen=True)
class LcdPreview:
    top_line1: str
    top_line2: str
    bottom_line1: str
    bottom_line2: str

    def as_payload(self) -> dict[str, Any]:
        return {
            "type": "display_frame",
            "top": {"line1": self.top_line1, "line2": self.top_line2},
            "bottom": {"line1": self.bottom_line1, "line2": self.bottom_line2},
        }


def display_frame_payload(top_line1: Any, top_line2: Any, bottom_line1: Any, bottom_line2: Any) -> dict[str, Any]:
    return LcdPreview(
        lcd_line(top_line1),
        lcd_line(top_line2),
        lcd_line(bottom_line1),
        lcd_line(bottom_line2),
    ).as_payload()


def display_notification_payload(target: str, line1: Any, line2: Any, timeout_ms: int) -> dict[str, Any]:
    target_value = str(target).lower().strip()
    if target_value not in {"top", "bottom", "both"}:
        target_value = "bottom"
    return {
        "type": "display_notification",
        "target": target_value,
        "line1": lcd_line(line1),
        "line2": lcd_line(line2),
        "timeout_ms": max(1, int(timeout_ms)),
    }


def display_backlight_payload(target: str, enabled: bool) -> dict[str, Any]:
    target_value = str(target).lower().strip()
    if target_value not in {"top", "bottom", "both"}:
        target_value = "both"
    return {"type": "display_backlight", "target": target_value, "enabled": bool(enabled)}


def serialize_display_payload(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=True, separators=(",", ":"))


def page_name(page: int) -> str:
    if 0 <= int(page) < len(MENU_PAGES):
        return MENU_PAGES[int(page)]
    return MENU_PAGES[0]


def format_na(value: Any, suffix: str = "") -> str:
    if value is None:
        return "N/A"
    return f"{value}{suffix}"
