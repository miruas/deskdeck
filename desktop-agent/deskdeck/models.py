from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from deskdeck.constants import ACTION_COMMAND, ACTION_HOTKEY, ACTION_LAUNCH, ACTION_NONE, ACTION_URL, BUTTON_IDS, BUTTON_LABELS


@dataclass(frozen=True)
class ValidationResult:
    valid: bool
    message: str = ""
    normalized: dict[str, Any] | None = None


@dataclass(frozen=True)
class ActionExecutionResult:
    success: bool
    message: str


@dataclass(frozen=True)
class ButtonOutcome:
    event_type: str
    button_id: int | None
    gui_label: str
    message: str
    action_config: dict[str, Any] | None = None


@dataclass(frozen=True)
class SerialPortInfo:
    port: str
    description: str
    hwid: str


def button_gui_label(button_id: int) -> str:
    return BUTTON_LABELS.get(button_id, "?")


def none_action() -> dict[str, Any]:
    return {"type": ACTION_NONE}


def default_button_config(button_id: int) -> dict[str, Any]:
    return {
        "name": f"Key {button_gui_label(button_id)}",
        "action": none_action(),
    }


def default_buttons() -> dict[str, dict[str, Any]]:
    return {str(button_id): default_button_config(button_id) for button_id in BUTTON_IDS}


def summarize_action(action: dict[str, Any] | None) -> str:
    if not isinstance(action, dict):
        return "None"

    action_type = str(action.get("type", ACTION_NONE)).lower()
    if action_type == ACTION_NONE:
        return "None"
    if action_type == ACTION_LAUNCH:
        path = str(action.get("path", "")).strip()
        return Path(path).name if path else "Launch"
    if action_type == ACTION_URL:
        url = str(action.get("url", "")).strip()
        parsed = urlparse(url)
        host = parsed.netloc.removeprefix("www.")
        return host or url or "URL"
    if action_type == ACTION_HOTKEY:
        keys = action.get("keys", [])
        if isinstance(keys, list) and keys:
            return "+".join(str(key) for key in keys)
        return "Hotkey"
    if action_type == ACTION_COMMAND:
        program = str(action.get("program", "")).strip()
        return Path(program).name if program else "Command"
    return "Unknown"
