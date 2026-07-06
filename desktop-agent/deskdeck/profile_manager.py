from __future__ import annotations

import copy
import re
from typing import Any, Callable

from deskdeck.config_manager import ConfigManager
from deskdeck.constants import BUTTON_IDS, DEFAULT_PROFILE_ID, DEFAULT_PROFILE_NAME
from deskdeck.models import default_buttons


class ProfileManager:
    """Manage profile lifecycle over the loaded config dictionary."""

    def __init__(self, config: dict[str, Any], save_callback: Callable[[], None] | None = None) -> None:
        self.config = config
        self.save_callback = save_callback

    def list_profiles(self) -> list[tuple[str, str]]:
        return [(profile_id, profile["name"]) for profile_id, profile in self.config["profiles"].items()]

    def active_profile_id(self) -> str:
        return str(self.config.get("active_profile", DEFAULT_PROFILE_ID))

    def active_profile_name(self) -> str:
        return self.config["profiles"][self.active_profile_id()]["name"]

    def active_profile(self) -> dict[str, Any]:
        return self.config["profiles"][self.active_profile_id()]

    def create_profile(self, name: str) -> str:
        clean_name = self._clean_name(name, fallback="New Profile")
        profile_id = self._unique_profile_id(clean_name)
        template = copy.deepcopy(self.active_profile()) if self.config.get("profiles") else {
            "name": clean_name,
            "buttons": default_buttons(),
        }
        template["name"] = clean_name
        self.config["profiles"][profile_id] = template
        self._save()
        return profile_id

    def duplicate_profile(self, source_profile_id: str, new_name: str | None = None) -> str:
        if source_profile_id not in self.config["profiles"]:
            raise KeyError(f"Profile not found: {source_profile_id}")
        source = self.config["profiles"][source_profile_id]
        clean_name = self._clean_name(new_name or f"{source['name']} Copy", fallback="Profile Copy")
        profile_id = self._unique_profile_id(clean_name)
        self.config["profiles"][profile_id] = copy.deepcopy(source)
        self.config["profiles"][profile_id]["name"] = clean_name
        self._save()
        return profile_id

    def rename_profile(self, profile_id: str, new_name: str) -> None:
        if profile_id not in self.config["profiles"]:
            raise KeyError(f"Profile not found: {profile_id}")
        self.config["profiles"][profile_id]["name"] = self._clean_name(new_name, fallback=DEFAULT_PROFILE_NAME)
        self._save()

    def set_active_profile(self, profile_id: str) -> None:
        if profile_id not in self.config["profiles"]:
            raise KeyError(f"Profile not found: {profile_id}")
        self.config["active_profile"] = profile_id
        self._save()

    def delete_profile(self, profile_id: str) -> bool:
        profiles = self.config["profiles"]
        if profile_id == DEFAULT_PROFILE_ID or profile_id not in profiles or len(profiles) <= 1:
            return False

        del profiles[profile_id]
        if self.config.get("active_profile") == profile_id:
            self.config["active_profile"] = DEFAULT_PROFILE_ID if DEFAULT_PROFILE_ID in profiles else next(iter(profiles))
        self._save()
        return True

    def get_button_config(self, button_id: int) -> dict[str, Any]:
        key = self._button_key(button_id)
        return self.active_profile()["buttons"][key]

    def update_button_config(self, button_id: int, button_config: dict[str, Any]) -> None:
        key = self._button_key(button_id)
        profile = self.active_profile()
        profile["buttons"][key] = ConfigManager._normalize_buttons({key: button_config}, self.config["input"])[key]
        self._save()

    def reset_button(self, button_id: int) -> None:
        key = self._button_key(button_id)
        profile = self.active_profile()
        profile["buttons"][key] = ConfigManager._normalize_buttons({key: {"name": "Unassigned"}}, self.config["input"])[key]
        profile["buttons"][key]["name"] = "Unassigned"
        self._save()

    @staticmethod
    def _button_key(button_id: int) -> str:
        if button_id not in BUTTON_IDS:
            raise ValueError(f"Invalid button id: {button_id}")
        return str(button_id)

    def _unique_profile_id(self, name: str) -> str:
        base = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "profile"
        candidate = base
        index = 2
        while candidate in self.config["profiles"]:
            candidate = f"{base}_{index}"
            index += 1
        return candidate

    @staticmethod
    def _clean_name(name: str | None, fallback: str) -> str:
        clean = str(name or "").strip()
        return clean or fallback

    def _save(self) -> None:
        if self.save_callback is not None:
            self.save_callback()

