from PySide6.QtCore import QObject, Signal
from services.tv_symbols import fetch_top_symbols


class FetchTopWorker(QObject):
    finished = Signal(str)
    log = Signal(str)

    def __init__(self, limit=200):
        super().__init__()
        self.limit = limit

    def run(self):
        try:
            path = fetch_top_symbols(self.limit, self.log)
            self.finished.emit(str(path))
        except Exception as e:
            self.log.emit(f"❌ Lỗi FetchTopWorker: {e}")
            self.finished.emit("")
