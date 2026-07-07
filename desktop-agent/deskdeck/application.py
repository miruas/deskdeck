from __future__ import annotations

import sys
import tempfile

from PySide6.QtCore import QLockFile
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from deskdeck.config_manager import ConfigManager
from deskdeck.constants import APP_NAME, DEFAULT_CONFIG_PATH
from deskdeck.logger import configure_python_logging
from deskdeck.main_window import MainWindow

INSTANCE_SERVER_NAME = "DeskDeck.SingleInstance"
INSTANCE_LOCK_PATH = f"{tempfile.gettempdir()}\\DeskDeck.SingleInstance.lock"


def _notify_existing_instance(timeout_ms: int = 2000) -> bool:
    deadline = timeout_ms
    while deadline >= 0:
        socket = QLocalSocket()
        socket.connectToServer(INSTANCE_SERVER_NAME)
        if socket.waitForConnected(100):
            socket.write(b"show")
            socket.flush()
            socket.waitForBytesWritten(100)
            socket.disconnectFromServer()
            return True
        socket.abort()
        deadline -= 100
    return False


def _create_instance_server(window: MainWindow) -> QLocalServer:
    QLocalServer.removeServer(INSTANCE_SERVER_NAME)
    server = QLocalServer(window)
    if not server.listen(INSTANCE_SERVER_NAME):
        return server

    def handle_new_connection() -> None:
        while server.hasPendingConnections():
            connection = server.nextPendingConnection()
            if connection is not None:
                connection.deleteLater()
        window.show_from_tray()

    server.newConnection.connect(handle_new_connection)
    return server


def main() -> int:
    configure_python_logging()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("DeskDeck")
    app.setQuitOnLastWindowClosed(False)

    instance_lock = QLockFile(INSTANCE_LOCK_PATH)
    instance_lock.setStaleLockTime(30000)
    if not instance_lock.tryLock(100):
        _notify_existing_instance()
        return 0

    config_manager = ConfigManager(DEFAULT_CONFIG_PATH)
    config_manager.load()

    window = MainWindow(config_manager)
    window._single_instance_lock = instance_lock  # keep lock alive until the app exits
    window._single_instance_server = _create_instance_server(window)  # keep QObject alive with the window
    start_hidden = "--tray" in sys.argv or config_manager.config.get("application", {}).get("start_minimized", False)
    if not start_hidden:
        window.show()
    else:
        window.hide()
        window.show_tray_notice("DeskDeck is running in the background.")

    return app.exec()
