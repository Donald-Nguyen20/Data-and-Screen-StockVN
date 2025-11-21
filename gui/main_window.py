from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel,
    QHBoxLayout, QLineEdit, QTextEdit,QComboBox 
)
from PySide6.QtCore import Qt, QThread

from workers.fetch_top_worker import FetchTopWorker
from workers.fetch_finance_worker import FinanceWorker


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Stock Data Fetcher PRO — v3.3")
        self.resize(700, 550)

        self._build_ui()
        
    def _build_ui(self):
        layout = QVBoxLayout(self)

        # ---------------- TOP BAR ----------------
        bar = QHBoxLayout()
        layout.addLayout(bar)


        self.edCount = QLineEdit()
        self.edCount.setPlaceholderText("Số mã muốn lấy (vd: 200)")
        self.edCount.setFixedWidth(180)
        bar.addWidget(self.edCount)
                # ComboBox chọn nguồn dữ liệu
        self.cbSource = QComboBox()
        self.cbSource.addItems(["VCI", "TCBS", "SSI"])
        self.cbSource.setFixedWidth(120)
        bar.addWidget(self.cbSource)
        self.btnUpdate = QPushButton("UPDATE")
        self.btnUpdate.clicked.connect(self.on_update)
        bar.addWidget(self.btnUpdate)

        bar.addStretch()

        # ---------------- LOG VIEW ----------------
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.log)

    # =======================
    #        HANDLERS
    # =======================

    def log_msg(self, msg):
        self.log.append(msg)

    def on_update(self):
        self.source = self.cbSource.currentText()      # 👈 LƯU THÀNH self.source
        self.log_msg(f"📌 Source = {self.source}")


        count = self.edCount.text().strip()
        if not count.isdigit():
            self.log_msg("❌ Vui lòng nhập số lượng hợp lệ.")
            return

        n = int(count)

        self.log_msg(f"🚀 Bắt đầu lấy Top {n} mã theo MarketCap...")

        # 1) Fetch top N TraderView
        self.thread_top = QThread()
        self.worker_top = FetchTopWorker(limit=n)
        self.worker_top.moveToThread(self.thread_top)

        self.thread_top.started.connect(self.worker_top.run)
        self.worker_top.finished.connect(self.on_top_done)
        self.worker_top.log.connect(self.log_msg)
        self.worker_top.finished.connect(self.thread_top.quit)

        self.thread_top.start()

    def on_top_done(self, symbols_csv):
        self.log_msg("✅ Lấy danh sách mã xong.")
        self.log_msg("🚀 Bắt đầu tải dữ liệu tài chính...")

        self.thread_fin = QThread()
        self.worker_fin = FinanceWorker(symbols_csv, self.source)

        self.worker_fin.moveToThread(self.thread_fin)

        self.thread_fin.started.connect(self.worker_fin.run)
        self.worker_fin.log.connect(self.log_msg)
        self.worker_fin.finished.connect(self.on_fin_done)
        self.worker_fin.finished.connect(self.thread_fin.quit)

        self.thread_fin.start()

    def on_fin_done(self):
        self.log_msg("🎉 HOÀN TẤT ALL DATA!")
