from __future__ import annotations

from deskdeck.action_executor import ActionExecutor


def test_none_validation():
    executor = ActionExecutor(dry_run=True)

    result = executor.validate_action({"type": "none"})

    assert result.valid
    assert result.normalized == {"type": "none"}


def test_launch_validation():
    executor = ActionExecutor(dry_run=True)

    assert executor.validate_action({"type": "launch", "path": "notepad.exe", "args": []}).valid
    assert not executor.validate_action({"type": "launch", "path": "", "args": []}).valid


def test_url_validation():
    executor = ActionExecutor(dry_run=True)

    assert executor.validate_action({"type": "url", "url": "https://example.com"}).valid
    assert not executor.validate_action({"type": "url", "url": "example.com"}).valid


def test_hotkey_parsing():
    executor = ActionExecutor(dry_run=True)

    result = executor.validate_action({"type": "hotkey", "keys": "ctrl+shift+esc"})

    assert result.valid
    assert result.normalized["keys"] == ["ctrl", "shift", "esc"]


def test_command_validation():
    executor = ActionExecutor(dry_run=True)

    result = executor.validate_action({"type": "command", "program": "python", "args": ["script.py"]})

    assert result.valid
    assert result.normalized["program"] == "python"
    assert not executor.validate_action({"type": "command", "program": "", "args": []}).valid


def test_command_execution_does_not_use_shell_true():
    calls = []

    def fake_popen(command, **kwargs):
        calls.append((command, kwargs))
        return object()

    executor = ActionExecutor(popen_factory=fake_popen)
    result = executor.execute({"type": "command", "program": "python", "args": ["script.py"]})

    assert result.success
    assert calls == [(["python", "script.py"], {"shell": False})]

