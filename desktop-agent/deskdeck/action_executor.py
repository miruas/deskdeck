from __future__ import annotations

import shlex
import subprocess
import threading
import webbrowser
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

from deskdeck.constants import (
    ACTION_COMMAND,
    ACTION_HOTKEY,
    ACTION_LAUNCH,
    ACTION_NONE,
    ACTION_TYPES,
    ACTION_URL,
)
from deskdeck.models import ActionExecutionResult, ValidationResult, summarize_action

try:
    from pynput.keyboard import Controller as KeyboardController
    from pynput.keyboard import Key
except ImportError:  # pragma: no cover - optional runtime dependency in tests
    KeyboardController = None
    Key = None


class ActionExecutor:
    """Validate and execute actions from local config only."""

    MODIFIER_ALIASES = {
        "ctrl": "ctrl",
        "control": "ctrl",
        "shift": "shift",
        "alt": "alt",
        "option": "alt",
        "cmd": "cmd",
        "command": "cmd",
        "win": "cmd",
        "windows": "cmd",
    }
    SPECIAL_KEYS = {
        "esc",
        "escape",
        "enter",
        "return",
        "tab",
        "space",
        "backspace",
        "delete",
        "del",
        "insert",
        "home",
        "end",
        "page_up",
        "page_down",
        "up",
        "down",
        "left",
        "right",
    }

    def __init__(
        self,
        *,
        dry_run: bool = False,
        popen_factory: Callable[..., Any] = subprocess.Popen,
        url_opener: Callable[[str], bool] = webbrowser.open,
        keyboard_factory: Callable[[], Any] | None = None,
        logger: Callable[[str, str], None] | None = None,
    ) -> None:
        self.dry_run = dry_run
        self.popen_factory = popen_factory
        self.url_opener = url_opener
        self.keyboard_factory = keyboard_factory
        self.logger = logger

    @staticmethod
    def split_arguments(text: str) -> list[str]:
        text = text.strip()
        if not text:
            return []
        return shlex.split(text, posix=False)

    def validate_action(self, action: dict[str, Any] | None) -> ValidationResult:
        if not isinstance(action, dict):
            return ValidationResult(False, "Action must be an object")

        action_type = str(action.get("type", ACTION_NONE)).lower().strip()
        if action_type not in ACTION_TYPES:
            return ValidationResult(False, f"Unsupported action type: {action_type}")

        if action_type == ACTION_NONE:
            return ValidationResult(True, normalized={"type": ACTION_NONE})

        if action_type == ACTION_LAUNCH:
            path = str(action.get("path", "")).strip()
            if not path:
                return ValidationResult(False, "Program or file path is required")
            args = self._validate_args(action.get("args", []))
            if args is None:
                return ValidationResult(False, "Arguments must be a list")
            return ValidationResult(True, normalized={"type": ACTION_LAUNCH, "path": path, "args": args})

        if action_type == ACTION_URL:
            url = str(action.get("url", "")).strip()
            parsed = urlparse(url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                return ValidationResult(False, "URL must start with http:// or https://")
            return ValidationResult(True, normalized={"type": ACTION_URL, "url": url})

        if action_type == ACTION_HOTKEY:
            keys = action.get("keys", [])
            parsed_keys = self.parse_hotkey(keys)
            if not parsed_keys:
                return ValidationResult(False, "Hotkey must contain at least one key")
            invalid = [key for key in parsed_keys if not self._is_supported_key(key)]
            if invalid:
                return ValidationResult(False, f"Unsupported hotkey key: {invalid[0]}")
            return ValidationResult(True, normalized={"type": ACTION_HOTKEY, "keys": parsed_keys})

        if action_type == ACTION_COMMAND:
            program = str(action.get("program", "")).strip()
            if not program:
                return ValidationResult(False, "Program is required")
            args = self._validate_args(action.get("args", []))
            if args is None:
                return ValidationResult(False, "Arguments must be a list")
            normalized = {
                "type": ACTION_COMMAND,
                "program": program,
                "args": args,
            }
            if "requires_confirmation" in action:
                normalized["requires_confirmation"] = bool(action.get("requires_confirmation"))
            return ValidationResult(True, normalized=normalized)

        return ValidationResult(False, "Unsupported action")

    def execute(
        self,
        action: dict[str, Any] | None,
        *,
        action_name: str = "",
        confirm_callback: Callable[[dict[str, Any], str], bool] | None = None,
        confirm_dangerous_actions: bool = True,
    ) -> ActionExecutionResult:
        validation = self.validate_action(action)
        if not validation.valid or validation.normalized is None:
            return ActionExecutionResult(False, validation.message)

        normalized = validation.normalized
        action_type = normalized["type"]
        label = action_name or summarize_action(normalized)

        if action_type == ACTION_NONE:
            return ActionExecutionResult(True, "No action configured")

        if self.dry_run:
            return ActionExecutionResult(True, f"Dry run: {label}")

        try:
            if action_type == ACTION_LAUNCH:
                command = [normalized["path"], *normalized.get("args", [])]
                self.popen_factory(command, shell=False)
                return ActionExecutionResult(True, f"Action started: {label}")

            if action_type == ACTION_URL:
                opened = self.url_opener(normalized["url"])
                return ActionExecutionResult(bool(opened), f"URL opened: {normalized['url']}" if opened else "URL could not be opened")

            if action_type == ACTION_HOTKEY:
                return self._execute_hotkey(normalized["keys"])

            if action_type == ACTION_COMMAND:
                if (
                    confirm_dangerous_actions
                    and normalized.get("requires_confirmation")
                    and confirm_callback is not None
                    and not confirm_callback(normalized, label)
                ):
                    return ActionExecutionResult(False, "Action cancelled")
                command = [normalized["program"], *normalized.get("args", [])]
                self.popen_factory(command, shell=False)
                return ActionExecutionResult(True, f"Action started: {label}")
        except OSError as exc:
            return ActionExecutionResult(False, f"Action failed: {exc}")
        except Exception as exc:  # pragma: no cover - defensive runtime guard
            return ActionExecutionResult(False, f"Action failed: {exc}")

        return ActionExecutionResult(False, "Unsupported action")

    def execute_async(
        self,
        action: dict[str, Any] | None,
        *,
        action_name: str = "",
        confirm_callback: Callable[[dict[str, Any], str], bool] | None = None,
        confirm_dangerous_actions: bool = True,
        finished_callback: Callable[[ActionExecutionResult], None] | None = None,
    ) -> threading.Thread:
        def runner() -> None:
            result = self.execute(
                action,
                action_name=action_name,
                confirm_callback=confirm_callback,
                confirm_dangerous_actions=confirm_dangerous_actions,
            )
            if finished_callback is not None:
                finished_callback(result)

        thread = threading.Thread(target=runner, name="DeskDeckAction", daemon=True)
        thread.start()
        return thread

    @classmethod
    def parse_hotkey(cls, keys: list[Any] | str) -> list[str]:
        if isinstance(keys, str):
            parts = keys.split("+")
        elif isinstance(keys, list):
            parts = keys
        else:
            return []
        parsed = []
        for part in parts:
            key = str(part).strip().lower().replace(" ", "_")
            if not key:
                continue
            parsed.append(cls.MODIFIER_ALIASES.get(key, key))
        return parsed

    @classmethod
    def _is_supported_key(cls, key: str) -> bool:
        if key in cls.MODIFIER_ALIASES.values() or key in cls.SPECIAL_KEYS:
            return True
        if len(key) == 1 and (key.isalnum() or key in {"-", "=", "[", "]", "\\", ";", "'", ",", ".", "/"}):
            return True
        if key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
            return True
        return False

    @staticmethod
    def _validate_args(args: Any) -> list[str] | None:
        if isinstance(args, list):
            return [str(arg) for arg in args]
        return None

    def _execute_hotkey(self, keys: list[str]) -> ActionExecutionResult:
        keyboard_factory = self.keyboard_factory
        if keyboard_factory is None:
            if KeyboardController is None:
                return ActionExecutionResult(False, "pynput is not installed")
            keyboard_factory = KeyboardController

        keyboard = keyboard_factory()
        mapped = [self._to_pynput_key(key) for key in keys]
        try:
            for key in mapped:
                keyboard.press(key)
            for key in reversed(mapped):
                keyboard.release(key)
        except Exception as exc:
            return ActionExecutionResult(False, f"Hotkey failed: {exc}")
        return ActionExecutionResult(True, f"Hotkey sent: {'+'.join(keys)}")

    @staticmethod
    def _to_pynput_key(key: str) -> Any:
        if Key is None:
            return key
        aliases = {
            "ctrl": Key.ctrl,
            "shift": Key.shift,
            "alt": Key.alt,
            "cmd": Key.cmd,
            "esc": Key.esc,
            "escape": Key.esc,
            "enter": Key.enter,
            "return": Key.enter,
            "tab": Key.tab,
            "space": Key.space,
            "backspace": Key.backspace,
            "delete": Key.delete,
            "del": Key.delete,
            "insert": Key.insert,
            "home": Key.home,
            "end": Key.end,
            "page_up": Key.page_up,
            "page_down": Key.page_down,
            "up": Key.up,
            "down": Key.down,
            "left": Key.left,
            "right": Key.right,
        }
        if key in aliases:
            return aliases[key]
        if key.startswith("f") and key[1:].isdigit():
            return getattr(Key, key)
        return key

