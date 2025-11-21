# combined_app.py
import sys
from PySide6.QtWidgets import QApplication, QWidget, QTabWidget, QVBoxLayout

# --- Import 2 ứng dụng gốc ---
from gui1.main_window import MainWindow as IntrictMainWindow
from gui.main_window import MainWindow as StockMainWindow


class IntrictScreen(QWidget):
    """Wrapper để nhúng IntrictScreen vào Tab."""
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)

        self.window = IntrictMainWindow()   # giữ UI cũ
        layout.addWidget(self.window)


class VnStockTest(QWidget):
    """Wrapper để nhúng VN Stock Test vào Tab."""
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)

        self.window = StockMainWindow()     # giữ UI cũ
        layout.addWidget(self.window)


class CombinedApp(QWidget):
    """Ứng dụng tổng hợp gồm 2 Tab."""
    def __init__(self):
        super().__init__()

        self.setWindowTitle("PRO COMBINED — Intrict + VN Stock Test")
        self.resize(1400, 900)

        layout = QVBoxLayout(self)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        # ----- TAB 1 -----
        self.tab_intrict = IntrictScreen()
        self.tabs.addTab(self.tab_intrict, "Intrict Screen")

        # ----- TAB 2 -----
        self.tab_stock = VnStockTest()
        self.tabs.addTab(self.tab_stock, "VN Stock Test")


def main():
    app = QApplication(sys.argv)
    win = CombinedApp()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
