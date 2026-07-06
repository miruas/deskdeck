from __future__ import annotations

from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from deskdeck.action_executor import ActionExecutor
from deskdeck.constants import ACTION_LABELS, ACTION_NONE


class ActionSection(QWidget):
    changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._fields: dict[str, QLineEdit] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.combo = QComboBox()
        for action_type, label in ACTION_LABELS.items():
            self.combo.addItem(label, action_type)

        self.form = QFormLayout()
        self.form.setContentsMargins(0, 0, 0, 0)
        self.form.setSpacing(10)

        layout.addWidget(self.combo)
        layout.addLayout(self.form)

        self.combo.currentIndexChanged.connect(self._rebuild)
        self._rebuild()

    def set_action(self, action: dict[str, Any]) -> None:
        action_type = str(action.get("type", ACTION_NONE)).lower()
        index = self.combo.findData(action_type)
        self.combo.setCurrentIndex(index if index >= 0 else 0)
        self._rebuild()
        if action_type == "launch":
            self._fields["path"].setText(str(action.get("path", "")))
            self._fields["args"].setText(" ".join(str(arg) for arg in action.get("args", [])))
        elif action_type == "url":
            self._fields["url"].setText(str(action.get("url", "")))
        elif action_type == "hotkey":
            self._fields["keys"].setText("+".join(str(key) for key in action.get("keys", [])))
        elif action_type == "command":
            self._fields["program"].setText(str(action.get("program", "")))
            self._fields["args"].setText(" ".join(str(arg) for arg in action.get("args", [])))
            self._fields["requires_confirmation"].setText("true" if action.get("requires_confirmation") else "")

    def action(self) -> dict[str, Any]:
        action_type = str(self.combo.currentData())
        if action_type == "none":
            return {"type": "none"}
        if action_type == "launch":
            return {
                "type": "launch",
                "path": self._fields["path"].text().strip(),
                "args": ActionExecutor.split_arguments(self._fields["args"].text()),
            }
        if action_type == "url":
            return {"type": "url", "url": self._fields["url"].text().strip()}
        if action_type == "hotkey":
            return {"type": "hotkey", "keys": ActionExecutor.parse_hotkey(self._fields["keys"].text())}
        if action_type == "command":
            action = {
                "type": "command",
                "program": self._fields["program"].text().strip(),
                "args": ActionExecutor.split_arguments(self._fields["args"].text()),
            }
            confirmation = self._fields["requires_confirmation"].text().strip().lower()
            if confirmation in {"1", "true", "yes", "on"}:
                action["requires_confirmation"] = True
            return action
        return {"type": "none"}

    def _rebuild(self) -> None:
        while self.form.rowCount():
            self.form.removeRow(0)
        self._fields = {}
        action_type = str(self.combo.currentData())

        if action_type == "launch":
            path_row = QWidget()
            row_layout = QHBoxLayout(path_row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            path = QLineEdit()
            path.setPlaceholderText("notepad.exe or C:/Tools/app.exe")
            browse = QPushButton("Browse")
            browse.clicked.connect(lambda: self._browse(path))
            row_layout.addWidget(path, 1)
            row_layout.addWidget(browse)
            args = QLineEdit()
            args.setPlaceholderText("optional arguments")
            self.form.addRow("Program or file", path_row)
            self.form.addRow("Arguments", args)
            self._fields = {"path": path, "args": args}
        elif action_type == "url":
            url = QLineEdit()
            url.setPlaceholderText("https://example.com")
            self.form.addRow("URL", url)
            self._fields = {"url": url}
        elif action_type == "hotkey":
            keys = QLineEdit()
            keys.setPlaceholderText("ctrl+shift+esc")
            self.form.addRow("Keys", keys)
            self._fields = {"keys": keys}
        elif action_type == "command":
            program = QLineEdit()
            program.setPlaceholderText("python")
            args = QLineEdit()
            args.setPlaceholderText("C:/scripts/test.py")
            confirm = QLineEdit()
            confirm.setPlaceholderText("true for confirmation")
            self.form.addRow("Program", program)
            self.form.addRow("Arguments", args)
            self.form.addRow("Confirm", confirm)
            self._fields = {"program": program, "args": args, "requires_confirmation": confirm}

        for field in self._fields.values():
            field.textChanged.connect(self.changed)
        self.changed.emit()

    def _browse(self, target: QLineEdit) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select program or file")
        if path:
            target.setText(path)


class ActionEditor(QFrame):
    save_requested = Signal(int, dict)
    reset_requested = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("Panel")
        self.setMinimumWidth(360)
        self.setMaximumWidth(430)
        self._button_id: int | None = None
        self._validator = ActionExecutor(dry_run=True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(14)

        self.title = QLabel("Key Configuration")
        self.title.setObjectName("PageTitle")
        self.display_name = QLineEdit()
        self.display_name.setPlaceholderText("Display name")

        form = QFormLayout()
        form.setSpacing(10)
        form.addRow("Name", self.display_name)

        action_title = QLabel("Action")
        action_title.setObjectName("SectionTitle")
        self.action_section = ActionSection()

        self.validation = QLabel("")
        self.validation.setObjectName("MutedText")
        self.validation.setWordWrap(True)

        buttons = QHBoxLayout()
        self.reset = QPushButton("Reset")
        self.reset.setObjectName("DangerButton")
        self.save = QPushButton("Save")
        self.save.setObjectName("PrimaryButton")
        buttons.addStretch(1)
        buttons.addWidget(self.reset)
        buttons.addWidget(self.save)

        layout.addWidget(self.title)
        layout.addLayout(form)
        layout.addWidget(action_title)
        layout.addWidget(self.action_section)
        layout.addWidget(self.validation)
        layout.addStretch(1)
        layout.addLayout(buttons)

        self.save.clicked.connect(self._save)
        self.reset.clicked.connect(self._reset)

    def load_button(self, button_id: int, button_config: dict[str, Any]) -> None:
        self._button_id = button_id
        label = "0" if button_id == 10 else str(button_id)
        self.title.setText(f"Key {label}")
        self.display_name.setText(str(button_config.get("name", "Unassigned")))
        self.action_section.set_action(button_config.get("action", {"type": "none"}))
        self.validation.setText("")

    def current_button_config(self) -> dict[str, Any]:
        return {
            "name": self.display_name.text().strip() or "Unassigned",
            "action": self.action_section.action(),
        }

    def _save(self) -> None:
        if self._button_id is None:
            return
        config = self.current_button_config()
        result = self._validator.validate_action(config["action"])
        if not result.valid:
            self.validation.setText(result.message)
            return
        config["action"] = result.normalized
        self.validation.setText("Ready")
        self.save_requested.emit(self._button_id, config)

    def _reset(self) -> None:
        if self._button_id is not None:
            self.reset_requested.emit(self._button_id)
