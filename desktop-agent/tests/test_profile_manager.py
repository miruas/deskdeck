from __future__ import annotations

from deskdeck.config_manager import ConfigManager
from deskdeck.profile_manager import ProfileManager


def test_create_profile():
    config = ConfigManager.default_config()
    manager = ProfileManager(config)

    profile_id = manager.create_profile("Work")

    assert profile_id == "work"
    assert config["profiles"]["work"]["name"] == "Work"


def test_duplicate_profile():
    config = ConfigManager.default_config()
    manager = ProfileManager(config)

    profile_id = manager.duplicate_profile("default", "Default Copy")

    assert profile_id == "default_copy"
    assert config["profiles"][profile_id]["buttons"]["1"]["name"] == "Notepad"


def test_switch_profile():
    config = ConfigManager.default_config()
    manager = ProfileManager(config)
    profile_id = manager.create_profile("Work")

    manager.set_active_profile(profile_id)

    assert manager.active_profile_id() == profile_id
    assert manager.active_profile_name() == "Work"


def test_delete_profile_safety():
    config = ConfigManager.default_config()
    manager = ProfileManager(config)

    assert manager.delete_profile("default") is False
    profile_id = manager.create_profile("Temp")
    manager.set_active_profile(profile_id)

    assert manager.delete_profile(profile_id) is True
    assert manager.active_profile_id() == "default"
    assert "temp" not in config["profiles"]

