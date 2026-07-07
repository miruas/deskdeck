from __future__ import annotations

import json

from deskdeck.config_manager import ConfigManager


def test_config_missing_creates_default(tmp_path):
    path = tmp_path / "config.json"
    manager = ConfigManager(path)

    config = manager.load()

    assert path.exists()
    assert config["application"]["version"] == "0.1.0"
    assert config["serial"]["baud_rate"] == 115200
    assert config["telemetry"]["enabled"] is True
    assert config["telemetry"]["refresh_interval_ms"] == 1000
    assert config["telemetry"]["auto_rotate_interval_seconds"] == 5
    assert config["telemetry"]["bottom_lcd_address"] == "0x27"
    assert config["homeserver"]["refresh_interval_ms"] == 3000
    assert config["homeserver"]["primary_disk_path"] == "/"
    assert list(config["profiles"]["default"]["buttons"].keys()) == [str(i) for i in range(1, 11)]


def test_broken_json_uses_defaults_without_crashing(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{ broken json", encoding="utf-8")
    manager = ConfigManager(path)

    config = manager.load()

    assert manager.last_error is not None
    assert config["active_profile"] == "default"
    assert config["profiles"]["default"]["name"] == "Default"


def test_missing_button_fields_are_completed(tmp_path):
    path = tmp_path / "config.json"
    raw = {
        "profiles": {
            "default": {
                "name": "Default",
                "buttons": {
                    "10": {"name": "Last Key"}
                },
            }
        }
    }
    path.write_text(json.dumps(raw), encoding="utf-8")
    manager = ConfigManager(path)

    config = manager.load()
    buttons = config["profiles"]["default"]["buttons"]

    assert len(buttons) == 10
    assert buttons["10"]["name"] == "Last Key"
    assert buttons["10"]["action"] == {"type": "none"}
    assert buttons["1"]["action"]["type"] == "launch"


def test_atomic_save_writes_valid_json(tmp_path):
    path = tmp_path / "config.json"
    manager = ConfigManager(path)
    config = manager.load()
    config["serial"]["port"] = "COM4"

    manager.save(config)

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["serial"]["port"] == "COM4"
    assert not list(tmp_path.glob("*.tmp"))


def test_profile_data_is_preserved(tmp_path):
    path = tmp_path / "config.json"
    raw = ConfigManager.default_config()
    raw["profiles"]["work"] = {
        "name": "Work",
        "buttons": {
            "10": {
                "name": "Deploy",
                "short_press": {"type": "command", "program": "python", "args": ["deploy.py"]},
                "long_press": {"type": "none"},
            }
        },
    }
    raw["active_profile"] = "work"
    path.write_text(json.dumps(raw), encoding="utf-8")
    manager = ConfigManager(path)

    config = manager.load()

    assert config["active_profile"] == "work"
    assert config["profiles"]["work"]["buttons"]["10"]["name"] == "Deploy"
    assert config["profiles"]["work"]["buttons"]["10"]["action"]["args"] == ["deploy.py"]


def test_old_telemetry_interval_seconds_is_migrated(tmp_path):
    path = tmp_path / "config.json"
    raw = ConfigManager.default_config()
    raw["telemetry"] = {"enabled": True, "interval_seconds": 2}
    path.write_text(json.dumps(raw), encoding="utf-8")
    manager = ConfigManager(path)

    config = manager.load()

    assert config["telemetry"]["refresh_interval_ms"] == 2000
    assert "interval_seconds" not in config["telemetry"]


def test_telemetry_active_page_allows_ten_pages(tmp_path):
    path = tmp_path / "config.json"
    raw = ConfigManager.default_config()
    raw["telemetry"]["active_page"] = 99
    path.write_text(json.dumps(raw), encoding="utf-8")
    manager = ConfigManager(path)

    config = manager.load()

    assert config["telemetry"]["active_page"] == 9
