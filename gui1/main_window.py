# gui/main_window.py
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit,
    QComboBox, QPushButton, QTableView, QMessageBox,
    QTabWidget, QLabel, QFormLayout, QDoubleSpinBox, QGroupBox
)
from gui1.table_model import PandasModel
import pandas as pd


YEAR_FILE = "output_year.csv"
QUARTER_FILE = "output_quarter.csv"


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Stock Data Viewer PRO — Intrinsic Value")
        self.resize(1300, 780)

        self._build_ui()
        self._load_data()

    # ============================================================
    #                           UI
    # ============================================================
    def _build_ui(self):
        layout = QVBoxLayout(self)

        # ---------------- TOP SEARCH BAR ----------------
        top = QHBoxLayout()
        self.edSymbol = QLineEdit()
        self.edSymbol.setPlaceholderText("Nhập mã (vd: FPT)")
        self.edSymbol.returnPressed.connect(self.on_search)

        self.cbPeriod = QComboBox()
        self.cbPeriod.addItems(["year", "quarter"])

        btn = QPushButton("Search")
        btn.clicked.connect(self.on_search)

        top.addWidget(self.edSymbol)
        top.addWidget(self.cbPeriod)
        top.addWidget(btn)

        # ---------------- TAB WIDGET ----------------
        self.tabs = QTabWidget()
        self.tab_table = QWidget()
        self.tab_intrinsic = QWidget()

        self.tabs.addTab(self.tab_table, "Thông số")
        self.tabs.addTab(self.tab_intrinsic, "Intrinsic Value")

        # ============================================================
        #                  TAB 1 – TABLE VIEW
        # ============================================================
        tab1_layout = QVBoxLayout(self.tab_table)
        self.table = QTableView()
        self.table.horizontalHeader().setStretchLastSection(True)
        tab1_layout.addWidget(self.table)

        # ============================================================
        #                  TAB 2 – INTRINSIC VALUE
        # ============================================================
        tab2_layout = QVBoxLayout(self.tab_intrinsic)
        h_models = QHBoxLayout()

        # ================================
        # 1) DCF PANEL
        # ================================
        gb_dcf = QGroupBox("1. DCF Discounted Cash Flow")
        v_dcf = QVBoxLayout()
        form_dcf = QFormLayout()

        self.in_growth = QDoubleSpinBox()
        self.in_growth.setDecimals(2)

        self.in_discount = QDoubleSpinBox(); self.in_discount.setValue(12)
        self.in_terminal = QDoubleSpinBox(); self.in_terminal.setValue(3)

        form_dcf.addRow("Growth Rate (%)", self.in_growth)
        form_dcf.addRow("Discount Rate (%)", self.in_discount)
        form_dcf.addRow("Terminal Growth (%)", self.in_terminal)

        v_dcf.addLayout(form_dcf)

        btn_dcf = QPushButton("Tính DCF")
        btn_dcf.clicked.connect(self.calc_dcf)
        v_dcf.addWidget(btn_dcf)

        self.lbl_dcf = QLabel("Kết quả: ---")
        v_dcf.addWidget(self.lbl_dcf)

        gb_dcf.setLayout(v_dcf)

        # ================================
        # 2) P/E PANEL
        # ================================
        gb_pe = QGroupBox("2. P/E Valuation")
        v_pe = QVBoxLayout()
        form_pe = QFormLayout()

        self.in_eps = QDoubleSpinBox(); self.in_eps.setDecimals(2)
        self.in_pe = QDoubleSpinBox(); self.in_pe.setValue(12)

        form_pe.addRow("EPS hiện tại", self.in_eps)
        form_pe.addRow("P/E mục tiêu", self.in_pe)

        v_pe.addLayout(form_pe)

        btn_pe = QPushButton("Tính P/E Fair Value")
        btn_pe.clicked.connect(self.calc_pe)
        v_pe.addWidget(btn_pe)

        self.lbl_pe = QLabel("Kết quả: ---")
        v_pe.addWidget(self.lbl_pe)

        gb_pe.setLayout(v_pe)

        # ================================
        # 3) FCF PANEL
        # ================================
        gb_fcf = QGroupBox("3. FCF Valuation")
        v_fcf = QVBoxLayout()
        form_fcf = QFormLayout()

        self.in_fcf = QDoubleSpinBox(); self.in_fcf.setDecimals(2)
        self.in_fcf_growth = QDoubleSpinBox(); self.in_fcf_growth.setDecimals(2)

        form_fcf.addRow("FCF hiện tại", self.in_fcf)
        form_fcf.addRow("FCF Growth (%)", self.in_fcf_growth)

        v_fcf.addLayout(form_fcf)

        btn_fcf = QPushButton("Tính FCF Fair Value")
        btn_fcf.clicked.connect(self.calc_fcf)
        v_fcf.addWidget(btn_fcf)

        self.lbl_fcf = QLabel("Kết quả: ---")
        v_fcf.addWidget(self.lbl_fcf)

        gb_fcf.setLayout(v_fcf)

        # add 3 models horizontally
        h_models.addWidget(gb_dcf)
        h_models.addWidget(gb_pe)
        h_models.addWidget(gb_fcf)

        tab2_layout.addLayout(h_models)
        tab2_layout.addStretch()

        layout.addLayout(top)
        layout.addWidget(self.tabs)

    # ============================================================
    #                   LOAD CSV
    # ============================================================
    def _load_data(self):
        try:
            self.df_year = pd.read_csv(YEAR_FILE)
        except:
            self.df_year = pd.DataFrame()

        try:
            self.df_quarter = pd.read_csv(QUARTER_FILE)
        except:
            self.df_quarter = pd.DataFrame()

    # ============================================================
    #                        SEARCH
    # ============================================================
    def on_search(self):
        symbol = self.edSymbol.text().strip().upper()
        if not symbol:
            QMessageBox.warning(self, "Lỗi", "Vui lòng nhập mã.")
            return

        period = self.cbPeriod.currentText()
        df = self.df_year if period == "year" else self.df_quarter

        if df.empty:
            QMessageBox.critical(self, "Lỗi", f"Không tìm thấy file CSV {period}.")
            return

        df_sym = df[df["symbol"] == symbol]

        if df_sym.empty:
            QMessageBox.information(self, "Thông báo", f"Không có dữ liệu cho {symbol}.")
            return

        self.table.setModel(PandasModel(df_sym))
        self.tabs.setCurrentIndex(0)

        # lấy dòng mới nhất
        row = df_sym.iloc[-1].copy()

        def clean(x):
            if isinstance(x, str):
                x = x.replace(",", "").replace(" ", "")
            return pd.to_numeric(x, errors="coerce")

        row = row.apply(clean)
        self.current_row = row

        # ============= AUTO-FILL ====================
        eps = row.get("EPS", 0)
        eps_grow = row.get("EPS_Grow", 0)
        fcf = row.get("FCF", 0)

        if not pd.isna(row.get("Revenue_Gr")):
            fcf_grow = row["Revenue_Gr"]
        elif not pd.isna(row.get("NetProfit_Gr")):
            fcf_grow = row["NetProfit_Gr"]
        else:
            fcf_grow = 0

        # Fill vào các ô UIs
        self.in_eps.setValue(eps)
        self.in_growth.setValue(eps_grow)
        self.in_fcf.setValue(fcf)
        self.in_fcf_growth.setValue(fcf_grow)

    # ============================================================
    #                   INTRINSIC CALCULATIONS
    # ============================================================
    def calc_dcf(self):
        g = self.in_growth.value() / 100
        d = self.in_discount.value() / 100
        t = self.in_terminal.value() / 100

        base = self.in_fcf.value()
        if base == 0:
            base = self.in_eps.value()

        fair = base * (1 + g) / max(d - t, 0.0001)
        self.lbl_dcf.setText(f"Giá trị hợp lý (DCF): {fair:,.0f} VND")

    def calc_pe(self):
        fair = self.in_eps.value() * self.in_pe.value()
        self.lbl_pe.setText(f"Giá trị hợp lý (P/E): {fair:,.0f} VND")

    def calc_fcf(self):
        fair = self.in_fcf.value() * (1 + self.in_fcf_growth.value()/100) * 10
        self.lbl_fcf.setText(f"Giá trị hợp lý (FCF): {fair:,.0f} VND")
