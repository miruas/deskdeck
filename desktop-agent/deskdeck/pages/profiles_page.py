from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class ProfilesPage(QWidget):
    create_requested = Signal(str)
    rename_requested = Signal(str, str)
    duplicate_requested = Signal(str, str)
    delete_requested = Signal(str)
    activate_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._profile_ids: list[str] = []

        panel = QFrame()
        panel.setObjectName("Panel")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(panel)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(12)

        title = QLabel("Profiles")
        title.setObjectName("PageTitle")
        caption = QLabel("Each profile has its own 10-key configuration.")
        caption.setObjectName("MutedText")
        self.list_widget = QListWidget()

        buttons = QHBoxLayout()
        self.new_button = QPushButton("New Profile")
        self.rename_button = QPushButton("Rename")
        self.duplicate_button = QPushButton("Duplicate")
        self.delete_button = QPushButton("Delete")
        self.delete_button.setObjectName("DangerButton")
        self.activate_button = QPushButton("Set Active")
        self.activate_button.setObjectName("PrimaryButton")

        for button in (
            self.new_button,
            self.rename_button,
            self.duplicate_button,
            self.delete_button,
            self.activate_button,
        ):
            buttons.addWidget(button)
        buttons.addStretch(1)

        layout.addWidget(title)
        layout.addWidget(caption)
        layout.addWidget(self.list_widget, 1)
        layout.addLayout(buttons)

        self.new_button.clicked.connect(self._new)
        self.rename_button.clicked.connect(self._rename)
        self.duplicate_button.clicked.connect(self._duplicate)
        self.delete_button.clicked.connect(self._delete)
        self.activate_button.clicked.connect(self._activate)

    def set_profiles(self, profiles: list[tuple[str, str]], active_profile_id: str) -> None:
        self._profile_ids = []
        self.list_widget.clear()
        for profile_id, name in profiles:
            item = QListWidgetItem(f"{name}  {'(active)' if profile_id == active_profile_id else ''}")
            item.setData(256, profile_id)
            self.list_widget.addItem(item)
            self._profile_ids.append(profile_id)
            if profile_id == active_profile_id:
                self.list_widget.setCurrentItem(item)

    def _selected_id(self) -> str | None:
        item = self.list_widget.currentItem()
        return str(item.data(256)) if item is not None else None

    def _new(self) -> None:
        name, ok = QInputDialog.getText(self, "New profile", "Profile name")
        if ok and name.strip():
            self.create_requested.emit(name.strip())

    def _rename(self) -> None:
        profile_id = self._selected_id()
        if not profile_id:
            return
        name, ok = QInputDialog.getText(self, "Rename profile", "New profile name")
        if ok and name.strip():
            self.rename_requested.emit(profile_id, name.strip())

    def _duplicate(self) -> None:
        profile_id = self._selected_id()
        if not profile_id:
            return
        name, ok = QInputDialog.getText(self, "Duplicate profile", "New profile name")
        if ok and name.strip():
            self.duplicate_requested.emit(profile_id, name.strip())

    def _delete(self) -> None:
        profile_id = self._selected_id()
        if profile_id:
            self.delete_requested.emit(profile_id)

    def _activate(self) -> None:
        profile_id = self._selected_id()
        if profile_id:
            self.activate_requested.emit(profile_id)

