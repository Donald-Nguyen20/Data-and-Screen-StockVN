# combined_app.py  —  PySide6 shell only, full UI is HTML/JS
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMainWindow
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEngineSettings
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtCore import QUrl

from bridge import Bridge


class App(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PRO COMBINED — Intrinsic + VN Stock")
        self.resize(1400, 900)

        self.view = QWebEngineView()
        self.setCentralWidget(self.view)

        # Allow loading CDN scripts (Plotly.js, Tailwind…) from a local file URL
        self.view.settings().setAttribute(
            QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True
        )

        self.channel = QWebChannel()
        self.bridge = Bridge()
        self.channel.registerObject("pyBridge", self.bridge)
        self.view.page().setWebChannel(self.channel)

        html_path = Path(__file__).parent / "web" / "app.html"
        self.view.load(QUrl.fromLocalFile(str(html_path.resolve())))


def main():
    app = QApplication(sys.argv)
    win = App()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
