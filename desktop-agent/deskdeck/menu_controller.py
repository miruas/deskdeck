from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal

from deskdeck.display_protocol import MENU_PAGES

DEFAULT_LONG_PRESS_THRESHOLD_MS = 700


@dataclass
class MenuState:
    active_page: int = 0
    detail_mode: bool = False
    pinned: bool = False
    auto_rotate: bool = False
    backlight_enabled: bool = True
    last_pot_value: int = 0
    last_pot_normalized: float = 0.0
    control_states: dict[str, bool] | None = None

    def __post_init__(self) -> None:
        if self.control_states is None:
            self.control_states = {"select": False, "back": False, "mode": False}


class MenuController(QObject):
    state_changed = Signal(object)
    backlight_changed = Signal(bool)
    force_frame_requested = Signal()

    def __init__(
        self,
        *,
        long_press_threshold_ms: int = DEFAULT_LONG_PRESS_THRESHOLD_MS,
        auto_rotate_interval_seconds: int = 5,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.state = MenuState()
        self.long_press_threshold_ms = int(long_press_threshold_ms)
        self.auto_rotate_interval_seconds = max(1, int(auto_rotate_interval_seconds))
        self._press_times: dict[str, float] = {}
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._auto_rotate_tick)
        self._timer.start(self.auto_rotate_interval_seconds * 1000)

    def configure(self, config: dict[str, Any]) -> None:
        self.long_press_threshold_ms = int(config.get("long_press_threshold_ms", DEFAULT_LONG_PRESS_THRESHOLD_MS))
        self.auto_rotate_interval_seconds = max(1, int(config.get("auto_rotate_interval_seconds", 5)))
        self.state.active_page = self._valid_page(config.get("active_page", self.state.active_page))
        self.state.detail_mode = bool(config.get("detail_mode", self.state.detail_mode))
        self.state.pinned = bool(config.get("pinned", self.state.pinned))
        self.state.auto_rotate = bool(config.get("auto_rotate", self.state.auto_rotate))
        self.state.backlight_enabled = bool(config.get("backlight_enabled", self.state.backlight_enabled))
        self._timer.start(self.auto_rotate_interval_seconds * 1000)
        self._emit()

    def snapshot(self) -> dict[str, Any]:
        return {
            "active_page": self.state.active_page,
            "detail_mode": self.state.detail_mode,
            "pinned": self.state.pinned,
            "auto_rotate": self.state.auto_rotate,
            "backlight_enabled": self.state.backlight_enabled,
            "last_pot_value": self.state.last_pot_value,
            "last_pot_normalized": self.state.last_pot_normalized,
            "control_states": dict(self.state.control_states or {}),
        }

    def handle_control_event(self, payload: dict[str, Any], now: float | None = None) -> str | None:
        if not isinstance(payload, dict) or payload.get("type") != "control":
            return None
        control = str(payload.get("control", "")).lower().strip()
        action = str(payload.get("action", "")).lower().strip()
        if control not in {"select", "back", "mode"} or action not in {"pressed", "released"}:
            return None

        current = time.monotonic() if now is None else float(now)
        self.state.control_states[control] = action == "pressed"  # type: ignore[index]
        if action == "pressed":
            self._press_times[control] = current
            self._emit()
            return None

        started = self._press_times.pop(control, current)
        duration_ms = int((current - started) * 1000)
        press_type = "long" if duration_ms >= self.long_press_threshold_ms else "short"
        result = f"{control}_{press_type}"
        self._apply_control(control, press_type)
        return result

    def handle_pot_event(self, payload: dict[str, Any]) -> bool:
        if not isinstance(payload, dict) or payload.get("type") != "menu":
            return False
        if payload.get("control") != "pot" or payload.get("action") != "page_changed":
            return False

        page = self._valid_page(payload.get("page", self.state.active_page))
        self.state.last_pot_value = int(payload.get("raw", self.state.last_pot_value))
        self.state.last_pot_normalized = float(payload.get("normalized", self.state.last_pot_normalized))
        if not self.state.pinned:
            self.state.active_page = page
            self.state.detail_mode = False
        self._timer.start(self.auto_rotate_interval_seconds * 1000)
        self._emit()
        return True

    def set_active_page(self, page: int) -> None:
        if self.state.pinned:
            return
        self.state.active_page = self._valid_page(page)
        self.state.detail_mode = False
        self._timer.start(self.auto_rotate_interval_seconds * 1000)
        self._emit()

    def set_telemetry_running(self, running: bool) -> None:
        self.state.auto_rotate = bool(running) and self.state.auto_rotate
        self._emit()

    def toggle_auto_rotate(self) -> None:
        self.state.auto_rotate = not self.state.auto_rotate
        self._timer.start(self.auto_rotate_interval_seconds * 1000)
        self._emit()

    def toggle_backlight(self) -> None:
        self.state.backlight_enabled = not self.state.backlight_enabled
        self.backlight_changed.emit(self.state.backlight_enabled)
        self._emit()

    def reset(self) -> None:
        backlight = self.state.backlight_enabled
        self.state = MenuState(backlight_enabled=backlight)
        self._press_times.clear()
        self._timer.start(self.auto_rotate_interval_seconds * 1000)
        self._emit()

    def _apply_control(self, control: str, press_type: str) -> None:
        if control == "select" and press_type == "short":
            self.state.detail_mode = not self.state.detail_mode
        elif control == "select" and press_type == "long":
            self.state.pinned = not self.state.pinned
        elif control == "back" and press_type == "short":
            self.state.active_page = 0
            self.state.detail_mode = False
        elif control == "back" and press_type == "long":
            self.reset()
            return
        elif control == "mode" and press_type == "short":
            self.toggle_auto_rotate()
            return
        elif control == "mode" and press_type == "long":
            self.toggle_backlight()
            return
        self._emit()

    def _auto_rotate_tick(self) -> None:
        if not self.state.auto_rotate or self.state.pinned:
            return
        self.state.active_page = (self.state.active_page + 1) % len(MENU_PAGES)
        self._emit()

    @staticmethod
    def _valid_page(value: Any) -> int:
        try:
            page = int(value)
        except (TypeError, ValueError):
            return 0
        return max(0, min(len(MENU_PAGES) - 1, page))

    def _emit(self) -> None:
        self.state_changed.emit(self.state)
        self.force_frame_requested.emit()
