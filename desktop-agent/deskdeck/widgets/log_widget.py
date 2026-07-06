from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QPlainTextEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from deskdeck.logger import AppLogRecord, LogStore


class LogWidget(QWidget):
    def __init__(self, log_store: LogStore) -> None:
        super().__init__()
        self.log_store = log_store
        self.log_store.subscribe(self._append_record)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        controls = QHBoxLayout()
        controls.setSpacing(8)
        self.auto_scroll = QCheckBox("Auto Scroll")
        self.auto_scroll.setChecked(True)
        self.clear_button = QPushButton("Clear Logs")
        self.copy_button = QPushButton("Copy Selected")
        self.level_filter = QComboBox()
        self.level_filter.addItems(LogStore.LEVELS)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search logs")
        self.max_lines = QSpinBox()
        self.max_lines.setRange(100, 10000)
        self.max_lines.setValue(log_store.max_lines)
        self.max_lines.setSuffix(" lines")

        controls.addWidget(self.auto_scroll)
        controls.addWidget(self.clear_button)
        controls.addWidget(self.copy_button)
        controls.addWidget(self.level_filter)
        controls.addWidget(self.search, 1)
        controls.addWidget(self.max_lines)

        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.text.setObjectName("LogText")

        layout.addLayout(controls)
        layout.addWidget(self.text, 1)

        self.clear_button.clicked.connect(self._clear)
        self.copy_button.clicked.connect(self._copy_selected)
        self.level_filter.currentTextChanged.connect(self.refresh)
        self.search.textChanged.connect(self.refresh)
        self.max_lines.valueChanged.connect(self._max_lines_changed)
        self.refresh()

    def refresh(self) -> None:
        lines = list(self.log_store.formatted(self.level_filter.currentText(), self.search.text()))
        self.text.setPlainText("\n".join(lines))
        if self.auto_scroll.isChecked():
            self._scroll_bottom()

    def _append_record(self, record: AppLogRecord) -> None:
        minimum = self.level_filter.currentText()
        if LogStore.LEVELS.index(record.level) < LogStore.LEVELS.index(minimum):
            return
        needle = self.search.text().lower().strip()
        if needle and needle not in record.message.lower() and needle not in record.level.lower():
            return
        self.text.appendPlainText(record.format())
        if self.auto_scroll.isChecked():
            self._scroll_bottom()

    def _clear(self) -> None:
        self.log_store.clear()
        self.text.clear()

    def _copy_selected(self) -> None:
        cursor = self.text.textCursor()
        selected = cursor.selectedText().replace("\u2029", "\n")
        QApplication.clipboard().setText(selected or self.text.toPlainText())

    def _max_lines_changed(self, value: int) -> None:
        self.log_store.max_lines = value

    def _scroll_bottom(self) -> None:
        scrollbar = self.text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

