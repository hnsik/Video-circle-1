import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import shiboken6
from PySide6.QtCore import QLockFile, QStandardPaths, QTimer, Qt, QUrl
from PySide6.QtGui import QFontDatabase, QGuiApplication, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterType
from PySide6.QtQuickControls2 import QQuickStyle

from core import runtime

from circle_editor.app.controller import Controller
from circle_editor.app.core.model import ROOT
from circle_editor.app.disc import Disc
from circle_editor.app.modules.circle_maze.controller import MazeController
from circle_editor.app.modules.circle_maze.qt_item import MazeView


def _notify_open_editor(key: str, source: str) -> bool:
    socket = QLocalSocket()
    socket.connectToServer(key)
    if not socket.waitForConnected(3000):
        return False
    socket.write(json.dumps(source).encode("utf-8") + b"\n")
    return socket.waitForBytesWritten(3000)


def main() -> int:
    if os.name == "nt":
        os.environ.setdefault("QT_MEDIA_BACKEND", "windows")
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="")
    parser.add_argument("--maze", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--ready-file", type=Path)
    args = parser.parse_args()

    def signal_ready() -> None:
        if args.ready_file:
            try:
                args.ready_file.touch()
            except FileNotFoundError:
                pass
    app = QGuiApplication([sys.argv[0]])
    app.setApplicationName("Video Circle Studio")
    app.setOrganizationName("Video Circle Studio")
    app.setWindowIcon(QIcon(str(runtime.icon_path())))
    root = Path(os.getenv("VCS_DATA") or QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
    root.mkdir(parents=True, exist_ok=True)
    socket_key = "bocut-circle-" + hashlib.sha256(os.fsencode(root.resolve())).hexdigest()[:24]
    lock = QLockFile(str(root / "bocut-circle.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        if not _notify_open_editor(socket_key, args.source):
            return 2
        signal_ready()
        return 0

    server = QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    QLocalServer.removeServer(socket_key)
    if not server.listen(socket_key):
        lock.unlock()
        return 2

    QQuickStyle.setStyle("Basic")
    qmlRegisterType(Disc, "Studio.Editor", 1, 0, "Disc")
    qmlRegisterType(MazeView, "Studio.Maze", 1, 0, "MazeView")
    for font in runtime.fonts_dir().glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(font))

    bridge = Controller(root)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("studio", bridge)
    maze = MazeController(bridge)
    engine.rootContext().setContextProperty("maze", maze)
    engine.load(QUrl.fromLocalFile(str(ROOT / "app" / "ui" / "Main.qml")))
    try:
        if not engine.rootObjects():
            return 2
        window = engine.rootObjects()[0]

        def show_source(source: str) -> None:
            if window.windowState() == Qt.WindowState.WindowMinimized:
                window.showNormal()
            elif not window.isVisible():
                window.show()
            window.raise_()
            window.requestActivate()
            if source:
                bridge.import_media("source", [source], select=True)

        def receive_sources() -> None:
            while server.hasPendingConnections():
                socket = server.nextPendingConnection()

                def read(sock=socket):
                    if sock.bytesAvailable() > 256 * 1024:
                        sock.abort()
                    elif sock.canReadLine():
                        try:
                            source = json.loads(bytes(sock.readLine()))
                        except (ValueError, UnicodeError):
                            sock.abort()
                            return
                        if isinstance(source, str):
                            show_source(source)
                        sock.disconnectFromServer()

                socket.readyRead.connect(read)
                socket.disconnected.connect(socket.deleteLater)
                read()

        server.newConnection.connect(receive_sources)
        QTimer.singleShot(350, bridge.warnMissing)
        def show_main_window() -> None:
            show_source(args.source)
            if window.isVisible():
                signal_ready()

        QTimer.singleShot(0, show_main_window)
        if args.maze:
            QTimer.singleShot(400, window.openMaze)
        if args.smoke:
            QTimer.singleShot(1800, app.quit)
        return app.exec()
    finally:
        server.close()
        shiboken6.delete(engine)
        bridge.close()
        lock.unlock()


if __name__ == "__main__":
    sys.exit(main())
