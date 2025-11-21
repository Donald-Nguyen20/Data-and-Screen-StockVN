from PySide6.QtCore import QObject, Signal
from services.finance_loader import run_finance_job


class FinanceWorker(QObject):
    finished = Signal()
    log = Signal(str)

    def __init__(self, csv_file, source):
        super().__init__()
        self.csv_file = csv_file
        self.source = source

    def run(self):
        try:
            run_finance_job(self.csv_file, self.source, self.log)
        except Exception as e:
            self.log.emit(f"❌ Lỗi FinanceWorker: {e}")
        self.finished.emit()

