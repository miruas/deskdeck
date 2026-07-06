from __future__ import annotations

from pathlib import Path

APP_NAME = "DeskDeck"
APP_VERSION = "0.1.0"
DEVICE_NAME = "Arduino Mega 2560"

BUTTON_COUNT = 10
BUTTON_IDS = tuple(range(1, BUTTON_COUNT + 1))
BUTTON_LABELS = {button_id: str(button_id) for button_id in range(1, 10)}
BUTTON_LABELS[10] = "0"

DEFAULT_PROFILE_ID = "default"
DEFAULT_PROFILE_NAME = "Default"
DEFAULT_BAUD_RATE = 115200
DEFAULT_LONG_PRESS_THRESHOLD_MS = 700
DEFAULT_RECONNECT_INTERVAL_SECONDS = 2
DEFAULT_MAX_LOG_LINES = 1000

ACTION_NONE = "none"
ACTION_LAUNCH = "launch"
ACTION_URL = "url"
ACTION_HOTKEY = "hotkey"
ACTION_COMMAND = "command"

ACTION_TYPES = (
    ACTION_NONE,
    ACTION_LAUNCH,
    ACTION_URL,
    ACTION_HOTKEY,
    ACTION_COMMAND,
)

ACTION_LABELS = {
    ACTION_NONE: "None",
    ACTION_LAUNCH: "Launch Program",
    ACTION_URL: "Open URL",
    ACTION_HOTKEY: "Hotkey",
    ACTION_COMMAND: "Run Command",
}
ACTION_TYPES_BY_LABEL = {label: key for key, label in ACTION_LABELS.items()}

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.json"

