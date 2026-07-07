from __future__ import annotations

import logging
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Iterable

from deskdeck.constants import DEFAULT_MAX_LOG_LINES, PROJECT_ROOT


@dataclass(frozen=True)
class AppLogRecord:
    timestamp: datetime
    level: str
    message: str

    def format(self) -> str:
        return f"[{self.timestamp:%H:%M:%S}] {self.level:<7} {self.message}"


class LogStore:
    """Bounded in-memory log stream used by the GUI and tests."""

    LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")

    def __init__(self, max_lines: int = DEFAULT_MAX_LOG_LINES) -> None:
        self.max_lines = max(100, int(max_lines))
        self._records: deque[AppLogRecord] = deque(maxlen=self.max_lines)
        self._subscribers: list[Callable[[AppLogRecord], None]] = []

    def subscribe(self, callback: Callable[[AppLogRecord], None]) -> None:
        self._subscribers.append(callback)

    def add(self, level: str, message: str) -> AppLogRecord:
        level_name = level.upper()
        if level_name not in self.LEVELS:
            level_name = "INFO"
        record = AppLogRecord(datetime.now(), level_name, message)
        self._records.append(record)
        logging.getLogger("deskdeck").log(getattr(logging, level_name), message)
        for callback in list(self._subscribers):
            callback(record)
        return record

    def clear(self) -> None:
        self._records.clear()

    def records(self, minimum_level: str = "DEBUG", query: str = "") -> list[AppLogRecord]:
        minimum_level = minimum_level.upper()
        if minimum_level not in self.LEVELS:
            minimum_level = "DEBUG"
        min_index = self.LEVELS.index(minimum_level)
        needle = query.lower().strip()
        result: list[AppLogRecord] = []
        for record in self._records:
            if self.LEVELS.index(record.level) < min_index:
                continue
            if needle and needle not in record.message.lower() and needle not in record.level.lower():
                continue
            result.append(record)
        return result

    def formatted(self, minimum_level: str = "DEBUG", query: str = "") -> Iterable[str]:
        for record in self.records(minimum_level, query):
            yield record.format()


def configure_python_logging() -> None:
    log_path = PROJECT_ROOT / "deskdeck.log"
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(),
        ],
        force=True,
    )
