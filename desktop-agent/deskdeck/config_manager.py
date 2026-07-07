from __future__ import annotations

import copy
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from deskdeck.constants import (
    ACTION_COMMAND,
    ACTION_HOTKEY,
    ACTION_LAUNCH,
    ACTION_NONE,
    ACTION_TYPES,
    ACTION_URL,
    APP_VERSION,
    BUTTON_IDS,
    DEFAULT_BAUD_RATE,
    DEFAULT_CONFIG_PATH,
    DEFAULT_PROFILE_ID,
    DEFAULT_PROFILE_NAME,
    DEFAULT_RECONNECT_INTERVAL_SECONDS,
)
from deskdeck.models import default_button_config, default_buttons, none_action


class ConfigManager:
    """Load, normalize, and atomically save DeskDeck JSON config."""

    def __init__(self, path: Path | str = DEFAULT_CONFIG_PATH) -> None:
        self.path = Path(path)
        self.config: dict[str, Any] = {}
        self.last_error: str | None = None

    def load(self) -> dict[str, Any]:
        self.last_error = None
        if not self.path.exists():
            self.config = self.default_config()
            self.save()
            return self.config

        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            self.last_error = f"Config could not be loaded: {exc}"
            self.config = self.default_config()
            return self.config

        self.config = self.normalize_config(raw)
        return self.config

    def reload(self) -> dict[str, Any]:
        return self.load()

    def save(self, config: dict[str, Any] | None = None) -> None:
        if config is not None:
            self.config = self.normalize_config(config)
        else:
            self.config = self.normalize_config(self.config or self.default_config())

        self.path.parent.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(self.config, indent=2, ensure_ascii=False)

        temp_name = ""
        try:
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                dir=self.path.parent,
                delete=False,
                prefix=f".{self.path.name}.",
                suffix=".tmp",
            ) as handle:
                temp_name = handle.name
                handle.write(serialized)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, self.path)
        except OSError:
            if temp_name:
                try:
                    Path(temp_name).unlink(missing_ok=True)
                except OSError:
                    pass
            raise

    @staticmethod
    def default_config() -> dict[str, Any]:
        buttons = default_buttons()
        buttons["1"] = {
            "name": "Notepad",
            "action": {
                "type": ACTION_LAUNCH,
                "path": "notepad.exe",
                "args": [],
            },
        }
        buttons["2"] = {
            "name": "Task Manager",
            "action": {
                "type": ACTION_HOTKEY,
                "keys": ["ctrl", "shift", "esc"],
            },
        }
        for button_id in range(3, 11):
            buttons[str(button_id)] = default_button_config(button_id)
            buttons[str(button_id)]["name"] = "Unassigned"

        return {
            "application": {
                "version": APP_VERSION,
                "start_minimized": False,
                "minimize_to_tray": True,
                "auto_connect_on_startup": True,
                "confirm_dangerous_actions": True,
                "theme": "dark",
                "accent_color": "#5B8CFF",
            },
            "serial": {
                "port": None,
                "baud_rate": DEFAULT_BAUD_RATE,
                "auto_reconnect": True,
                "reconnect_interval_seconds": DEFAULT_RECONNECT_INTERVAL_SECONDS,
            },
            "telemetry": {
                "enabled": True,
                "refresh_interval_ms": 1000,
                "active_page": 0,
                "detail_mode": False,
                "pinned": False,
                "auto_rotate": False,
                "auto_rotate_interval_seconds": 5,
                "backlight_enabled": True,
                "notification_timeout_ms": 2500,
                "top_lcd_address": "0x27",
                "bottom_lcd_address": "0x27",
                "disk_path": "C:\\",
            },
            "homeserver": {
                "enabled": True,
                "shortcut_path": r"C:\Users\Administrator\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Homeserver.lnk",
                "resolved_target": "",
                "resolved_arguments": "",
                "ssh_user": "",
                "ssh_host": "",
                "ssh_port": 22,
                "identity_file": "",
                "refresh_interval_ms": 3000,
                "timeout_seconds": 5,
                "primary_disk_path": "/",
                "secondary_disk_path": "/mnt/data",
                "services": ["ssh", "docker"],
            },
            "input": {},
            "active_profile": DEFAULT_PROFILE_ID,
            "profiles": {
                DEFAULT_PROFILE_ID: {
                    "name": DEFAULT_PROFILE_NAME,
                    "buttons": buttons,
                }
            },
        }

    @classmethod
    def normalize_config(cls, raw: Any) -> dict[str, Any]:
        base = cls.default_config()
        if not isinstance(raw, dict):
            return base

        config = cls._deep_merge(base, raw)
        config["application"] = cls._normalize_application(config.get("application", {}))
        config["serial"] = cls._normalize_serial(config.get("serial", {}))
        config["telemetry"] = cls._normalize_telemetry(config.get("telemetry", {}))
        config["homeserver"] = cls._normalize_homeserver(config.get("homeserver", {}))
        config["input"] = cls._normalize_input(config.get("input", {}))
        config["profiles"] = cls._normalize_profiles(config.get("profiles", {}), config["input"])

        active = str(config.get("active_profile") or DEFAULT_PROFILE_ID)
        if active not in config["profiles"]:
            active = DEFAULT_PROFILE_ID if DEFAULT_PROFILE_ID in config["profiles"] else next(iter(config["profiles"]))
        config["active_profile"] = active
        return config

    @staticmethod
    def _deep_merge(default: Any, raw: Any) -> Any:
        if isinstance(default, dict) and isinstance(raw, dict):
            merged = copy.deepcopy(default)
            for key, value in raw.items():
                merged[key] = ConfigManager._deep_merge(merged.get(key), value)
            return merged
        return copy.deepcopy(raw) if raw is not None else copy.deepcopy(default)

    @staticmethod
    def _normalize_application(raw: dict[str, Any]) -> dict[str, Any]:
        default = ConfigManager.default_config()["application"]
        data = ConfigManager._deep_merge(default, raw if isinstance(raw, dict) else {})
        data["version"] = APP_VERSION
        data["start_minimized"] = bool(data.get("start_minimized", False))
        data["minimize_to_tray"] = bool(data.get("minimize_to_tray", True))
        data["auto_connect_on_startup"] = bool(data.get("auto_connect_on_startup", True))
        data["confirm_dangerous_actions"] = bool(data.get("confirm_dangerous_actions", True))
        data["theme"] = "dark" if str(data.get("theme", "dark")).lower() != "light" else "light"
        accent = str(data.get("accent_color", "#5B8CFF")).strip()
        data["accent_color"] = accent if accent.startswith("#") and len(accent) in {4, 7} else "#5B8CFF"
        return data

    @staticmethod
    def _normalize_serial(raw: dict[str, Any]) -> dict[str, Any]:
        default = ConfigManager.default_config()["serial"]
        data = ConfigManager._deep_merge(default, raw if isinstance(raw, dict) else {})
        port = data.get("port")
        data["port"] = str(port) if port else None
        data["baud_rate"] = ConfigManager._safe_int(data.get("baud_rate"), DEFAULT_BAUD_RATE, minimum=1200)
        data["auto_reconnect"] = bool(data.get("auto_reconnect", True))
        data["reconnect_interval_seconds"] = ConfigManager._safe_int(
            data.get("reconnect_interval_seconds"),
            DEFAULT_RECONNECT_INTERVAL_SECONDS,
            minimum=1,
        )
        return data

    @staticmethod
    def _normalize_telemetry(raw: dict[str, Any]) -> dict[str, Any]:
        default = ConfigManager.default_config()["telemetry"]
        data = ConfigManager._deep_merge(default, raw if isinstance(raw, dict) else {})
        if "interval_seconds" in data and data.get("refresh_interval_ms") == default["refresh_interval_ms"]:
            data["refresh_interval_ms"] = ConfigManager._safe_int(data.get("interval_seconds"), 1, minimum=1) * 1000
        data["enabled"] = bool(data.get("enabled", True))
        data["refresh_interval_ms"] = ConfigManager._safe_int(data.get("refresh_interval_ms"), 1000, minimum=250)
        data["active_page"] = ConfigManager._safe_int(data.get("active_page"), 0, minimum=0)
        data["active_page"] = min(9, data["active_page"])
        data["detail_mode"] = bool(data.get("detail_mode", False))
        data["pinned"] = bool(data.get("pinned", False))
        data["auto_rotate"] = bool(data.get("auto_rotate", False))
        data["auto_rotate_interval_seconds"] = ConfigManager._safe_int(
            data.get("auto_rotate_interval_seconds"),
            5,
            minimum=1,
        )
        data["backlight_enabled"] = bool(data.get("backlight_enabled", True))
        data["notification_timeout_ms"] = ConfigManager._safe_int(
            data.get("notification_timeout_ms"),
            2500,
            minimum=1,
        )
        data["top_lcd_address"] = ConfigManager._normalize_hex_address(data.get("top_lcd_address"), "0x27")
        data["bottom_lcd_address"] = ConfigManager._normalize_hex_address(data.get("bottom_lcd_address"), "0x27")
        data["disk_path"] = str(data.get("disk_path") or "C:\\").strip() or "C:\\"
        data.pop("interval_seconds", None)
        return data

    @staticmethod
    def _normalize_homeserver(raw: dict[str, Any]) -> dict[str, Any]:
        default = ConfigManager.default_config()["homeserver"]
        data = ConfigManager._deep_merge(default, raw if isinstance(raw, dict) else {})
        data["enabled"] = bool(data.get("enabled", True))
        for key in (
            "shortcut_path",
            "resolved_target",
            "resolved_arguments",
            "ssh_user",
            "ssh_host",
            "identity_file",
            "primary_disk_path",
            "secondary_disk_path",
        ):
            data[key] = str(data.get(key) or default.get(key) or "").strip()
        data["ssh_port"] = ConfigManager._safe_int(data.get("ssh_port"), 22, minimum=1)
        data["refresh_interval_ms"] = ConfigManager._safe_int(data.get("refresh_interval_ms"), 3000, minimum=500)
        data["timeout_seconds"] = ConfigManager._safe_int(data.get("timeout_seconds"), 5, minimum=1)
        services = data.get("services")
        if isinstance(services, str):
            service_list = [part.strip() for part in services.replace(",", "\n").splitlines() if part.strip()]
        elif isinstance(services, list):
            service_list = [str(item).strip() for item in services if str(item).strip()]
        else:
            service_list = []
        data["services"] = service_list or ["ssh", "docker"]
        return data

    @staticmethod
    def _normalize_input(raw: dict[str, Any]) -> dict[str, Any]:
        return {}

    @classmethod
    def _normalize_profiles(cls, raw: Any, input_config: dict[str, Any]) -> dict[str, Any]:
        profiles = raw if isinstance(raw, dict) and raw else {}
        if not profiles:
            profiles = cls.default_config()["profiles"]

        normalized: dict[str, Any] = {}
        for profile_id, profile in profiles.items():
            profile_key = str(profile_id).strip() or DEFAULT_PROFILE_ID
            if not isinstance(profile, dict):
                profile = {}
            name = str(profile.get("name") or profile_key).strip() or DEFAULT_PROFILE_NAME
            raw_buttons = profile.get("buttons") if isinstance(profile.get("buttons"), dict) else {}
            normalized[profile_key] = {
                "name": name,
                "buttons": cls._normalize_buttons(raw_buttons, input_config),
            }

        if DEFAULT_PROFILE_ID not in normalized:
            normalized[DEFAULT_PROFILE_ID] = cls.default_config()["profiles"][DEFAULT_PROFILE_ID]
        return normalized

    @classmethod
    def _normalize_buttons(cls, raw: dict[str, Any], input_config: dict[str, Any]) -> dict[str, Any]:
        buttons: dict[str, Any] = {}
        for button_id in BUTTON_IDS:
            key = str(button_id)
            base = default_button_config(button_id)
            existing = raw.get(key, {}) if isinstance(raw, dict) else {}
            button = cls._deep_merge(base, existing if isinstance(existing, dict) else {})
            button["name"] = str(button.get("name") or base["name"]).strip() or base["name"]
            action_source = None
            if isinstance(existing, dict) and isinstance(existing.get("action"), dict):
                action_source = existing.get("action")
            elif isinstance(existing, dict) and isinstance(existing.get("short_press"), dict):
                action_source = existing.get("short_press")
            else:
                action_source = button.get("action")
            button = {
                "name": button["name"],
                "action": cls._normalize_action(action_source),
            }
            buttons[key] = button
        return buttons

    @staticmethod
    def _normalize_action(raw: Any) -> dict[str, Any]:
        if not isinstance(raw, dict):
            return none_action()
        action_type = str(raw.get("type", ACTION_NONE)).lower().strip()
        if action_type not in ACTION_TYPES:
            return none_action()

        if action_type == ACTION_NONE:
            return none_action()
        if action_type == ACTION_LAUNCH:
            return {
                "type": ACTION_LAUNCH,
                "path": str(raw.get("path", "")).strip(),
                "args": ConfigManager._normalize_args(raw.get("args", [])),
            }
        if action_type == ACTION_URL:
            return {"type": ACTION_URL, "url": str(raw.get("url", "")).strip()}
        if action_type == ACTION_HOTKEY:
            keys = raw.get("keys", [])
            if isinstance(keys, str):
                keys = [part.strip().lower() for part in keys.split("+") if part.strip()]
            elif isinstance(keys, list):
                keys = [str(part).strip().lower() for part in keys if str(part).strip()]
            else:
                keys = []
            return {"type": ACTION_HOTKEY, "keys": keys}
        if action_type == ACTION_COMMAND:
            action = {
                "type": ACTION_COMMAND,
                "program": str(raw.get("program", "")).strip(),
                "args": ConfigManager._normalize_args(raw.get("args", [])),
            }
            if "requires_confirmation" in raw:
                action["requires_confirmation"] = bool(raw.get("requires_confirmation"))
            return action
        return none_action()

    @staticmethod
    def _normalize_args(raw: Any) -> list[str]:
        if isinstance(raw, list):
            return [str(item) for item in raw]
        if raw is None:
            return []
        return [str(raw)]

    @staticmethod
    def _safe_int(value: Any, default: int, minimum: int | None = None) -> int:
        try:
            number = int(value)
        except (TypeError, ValueError):
            return default
        if minimum is not None and number < minimum:
            return default
        return number

    @staticmethod
    def _normalize_hex_address(value: Any, default: str) -> str:
        text = str(value or default).strip().lower()
        try:
            number = int(text, 16)
        except ValueError:
            return default
        if not 0 <= number <= 0x7F:
            return default
        return f"0x{number:02x}"
