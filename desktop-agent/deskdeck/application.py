from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from deskdeck.config_manager import ConfigManager
from deskdeck.constants import APP_NAME, DEFAULT_CONFIG_PATH
from deskdeck.logger import configure_python_logging
from deskdeck.main_window import MainWindow


def main() -> int:
    configure_python_logging()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("DeskDeck")
    app.setQuitOnLastWindowClosed(False)

    config_manager = ConfigManager(DEFAULT_CONFIG_PATH)
    config_manager.load()

    window = MainWindow(config_manager)
    start_hidden = "--tray" in sys.argv or config_manager.config.get("application", {}).get("start_minimized", False)
    if not start_hidden:
        window.show()
    else:
        window.hide()
        window.show_tray_notice("DeskDeck is running in the background.")

    return app.exec()
