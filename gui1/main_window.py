from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit,
    QComboBox, QPushButton, QTableView, QMessageBox,
    QTabWidget, QLabel, QFormLayout, QDoubleSpinBox, QGroupBox
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from gui1.table_model import PandasModel
from Function_modules.Trend import generate_trend_html
import pandas as pd

from datetime import datetime
from services.finance_core import process_symbol

YEAR_FILE = "output_year.csv"
QUARTER_FILE = "output_quarter.csv"


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Stock Data Viewer PRO — Intrinsic Value")
        self.resize(1300, 780)

        self.current_row = pd.Series(dtype="object")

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

        # ---------------- INFO BAR ----------------
        info_bar = QHBoxLayout()
        self.lbl_symbol_info = QLabel("Mã: ---")
        self.lbl_period_info = QLabel("Loại kỳ: ---")
        self.lbl_latest_info = QLabel("Dữ liệu mới nhất: ---")
        self.lbl_rows_info = QLabel("Số dòng: 0")

        info_bar.addWidget(self.lbl_symbol_info)
        info_bar.addSpacing(20)
        info_bar.addWidget(self.lbl_period_info)
        info_bar.addSpacing(20)
        info_bar.addWidget(self.lbl_latest_info)
        info_bar.addStretch()
        info_bar.addWidget(self.lbl_rows_info)

        # ---------------- TAB WIDGET ----------------
        self.tabs = QTabWidget()
        self.tab_table = QWidget()
        self.tab_trend = QWidget()
        self.tab_intrinsic = QWidget()

        self.tabs.addTab(self.tab_table, "Thông số")
        self.tabs.addTab(self.tab_trend, "📊 Trend Charts")
        self.tabs.addTab(self.tab_intrinsic, "Intrinsic Value")

        # ============================================================
        #                  TAB 1 – TABLE VIEW
        # ============================================================
        tab1_layout = QVBoxLayout(self.tab_table)

        self.lbl_table_caption = QLabel("Bảng dữ liệu: ---")
        tab1_layout.addWidget(self.lbl_table_caption)

        self.table = QTableView()
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        tab1_layout.addWidget(self.table)

        # ============================================================
        #                  TAB 2 – TREND CHARTS
        # ============================================================
        tab_trend_layout = QVBoxLayout(self.tab_trend)
        tab_trend_layout.setContentsMargins(0, 0, 0, 0)
        self.web_trend = QWebEngineView()
        self.web_trend.setHtml("<body style='background:#f0f2f5;display:flex;align-items:center;justify-content:center;height:100vh'>"
                               "<p style='color:#888;font-size:16px'>🔍 Tìm một mã để xem biểu đồ Trend</p></body>")
        tab_trend_layout.addWidget(self.web_trend)

        # ============================================================
        #                  TAB 3 – INTRINSIC VALUE
        # ============================================================
        tab2_layout = QVBoxLayout(self.tab_intrinsic)

        self.lbl_intrinsic_period = QLabel("Đang định giá theo kỳ dữ liệu: ---")
        tab2_layout.addWidget(self.lbl_intrinsic_period)

        h_models = QHBoxLayout()

        # ================================
        # 1) DCF PANEL
        # ================================
        gb_dcf = QGroupBox("1. DCF Discounted Cash Flow")
        v_dcf = QVBoxLayout()
        form_dcf = QFormLayout()

        self.in_growth = QDoubleSpinBox()
        self.in_growth.setDecimals(2)
        self.in_growth.setRange(-999999999, 999999999)

        self.in_discount = QDoubleSpinBox()
        self.in_discount.setDecimals(2)
        self.in_discount.setValue(12)
        self.in_discount.setRange(-999999999, 999999999)

        self.in_terminal = QDoubleSpinBox()
        self.in_terminal.setDecimals(2)
        self.in_terminal.setValue(3)
        self.in_terminal.setRange(-999999999, 999999999)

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

        self.in_eps = QDoubleSpinBox()
        self.in_eps.setDecimals(2)
        self.in_eps.setRange(-999999999, 999999999)

        self.in_pe = QDoubleSpinBox()
        self.in_pe.setDecimals(2)
        self.in_pe.setValue(12)
        self.in_pe.setRange(-999999999, 999999999)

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

        self.in_fcf = QDoubleSpinBox()
        self.in_fcf.setDecimals(2)
        self.in_fcf.setRange(-999999999, 999999999)

        self.in_fcf_growth = QDoubleSpinBox()
        self.in_fcf_growth.setDecimals(2)
        self.in_fcf_growth.setRange(-999999999, 999999999)

        form_fcf.addRow("FCF hiện tại", self.in_fcf)
        form_fcf.addRow("FCF Growth (%)", self.in_fcf_growth)

        v_fcf.addLayout(form_fcf)

        btn_fcf = QPushButton("Tính FCF Fair Value")
        btn_fcf.clicked.connect(self.calc_fcf)
        v_fcf.addWidget(btn_fcf)

        self.lbl_fcf = QLabel("Kết quả: ---")
        v_fcf.addWidget(self.lbl_fcf)

        gb_fcf.setLayout(v_fcf)

        h_models.addWidget(gb_dcf)
        h_models.addWidget(gb_pe)
        h_models.addWidget(gb_fcf)

        tab2_layout.addLayout(h_models)
        tab2_layout.addStretch()

        layout.addLayout(top)
        layout.addLayout(info_bar)
        layout.addWidget(self.tabs)

    # ============================================================
    #                   LOAD CSV
    # ============================================================
    def _load_data(self):
        try:
            self.df_year = pd.read_csv(YEAR_FILE)
        except Exception:
            self.df_year = pd.DataFrame()

        try:
            self.df_quarter = pd.read_csv(QUARTER_FILE)
        except Exception:
            self.df_quarter = pd.DataFrame()

    # ============================================================
    #                   HELPERS
    # ============================================================
    def _clean_numeric_series(self, row: pd.Series) -> pd.Series:
        def clean(x):
            if isinstance(x, str):
                x = x.replace(",", "").replace(" ", "")
            return pd.to_numeric(x, errors="coerce")
        return row.apply(clean)

    def _parse_yq(self, val):
        s = str(val).strip().upper()
        if s.isdigit() and len(s) == 4:
            return int(s) * 10

        import re
        m = re.search(r"(\d{4}).*Q([1-4])", s)
        if m:
            return int(m.group(1)) * 10 + int(m.group(2))

        m = re.search(r"Q([1-4]).*(\d{4})", s)
        if m:
            return int(m.group(2)) * 10 + int(m.group(1))

        return -1


    def _format_period_label(self, yq, period_type):
        s = str(yq).strip().upper()

        current_year = datetime.now().year

        # ================= YEAR =================
        if period_type == "year":
            # dạng 4 chữ số → năm thực (VCI: "2025", "2024"...)
            if s.isdigit() and len(s) == 4:
                return f"Năm {s}"
            # fallback: số index nhỏ (legacy)
            if s.isdigit():
                idx = int(s)
                real_year = current_year - (idx - 1)
                return f"Năm {real_year}"

        # ================= QUARTER =================
        import re

        # dạng 2024Q4
        m = re.search(r"(\d{4}).*Q([1-4])", s)
        if m:
            return f"Quý {m.group(2)}/{m.group(1)}"

        # dạng Q4-2024
        m = re.search(r"Q([1-4]).*(\d{4})", s)
        if m:
            return f"Quý {m.group(1)}/{m.group(2)}"

        # nếu chỉ là số (quarter index)
        if s.isdigit():
            idx = int(s)
            year = current_year - ((idx - 1) // 4)
            quarter = 4 - ((idx - 1) % 4)
            return f"Quý {quarter}/{year}"

        return s

    def _sort_symbol_df(self, df_sym: pd.DataFrame) -> pd.DataFrame:
        df_sym = df_sym.copy()

        if "year_quarter" in df_sym.columns:
            df_sym["__sort_key__"] = df_sym["year_quarter"].apply(self._parse_yq)
            df_sym = df_sym.sort_values("__sort_key__", ascending=False)
            df_sym = df_sym.drop(columns="__sort_key__", errors="ignore")

        return df_sym.reset_index(drop=True)

    def _prepare_display_df(self, df_sym: pd.DataFrame, period: str) -> pd.DataFrame:
        df_view = df_sym.copy()

        if "year_quarter" in df_view.columns:
            df_view["Kỳ dữ liệu"] = df_view["year_quarter"].apply(
                lambda x: self._format_period_label(x, period)
            )

        # Đưa cột kỳ dữ liệu lên đầu, ẩn year_quarter (chỉ dùng nội bộ để sort)
        front_cols = []
        for c in ["symbol", "period_type", "Kỳ dữ liệu"]:
            if c in df_view.columns:
                front_cols.append(c)

        hide_cols = {"year_quarter"}
        remain_cols = [c for c in df_view.columns if c not in front_cols and c not in hide_cols]
        df_view = df_view[front_cols + remain_cols]

        return df_view

    def _fill_intrinsic_inputs(self, row: pd.Series):
        eps = row.get("EPS_Calc", pd.NA)
        if pd.isna(eps):
            eps = row.get("EPS", 0)

        eps_grow = row.get("EPS_Growth", pd.NA)
        if pd.isna(eps_grow):
            eps_grow = row.get("EPS_Grow", 0)

        fcf = row.get("FCF", 0)

        fcf_grow = row.get("Revenue_Growth_Calc", pd.NA)
        if pd.isna(fcf_grow):
            fcf_grow = row.get("Revenue_Gr", pd.NA)
        if pd.isna(fcf_grow):
            fcf_grow = row.get("NetProfit_Growth_Calc", pd.NA)
        if pd.isna(fcf_grow):
            fcf_grow = row.get("NetProfit_Gr", 0)

        def percent_like(x):
            if pd.isna(x):
                return 0.0
            x = float(x)
            return x * 100 if abs(x) <= 1 else x

        self.in_eps.setValue(0 if pd.isna(eps) else float(eps))
        self.in_growth.setValue(percent_like(eps_grow))
        self.in_fcf.setValue(0 if pd.isna(fcf) else float(fcf))
        self.in_fcf_growth.setValue(percent_like(fcf_grow))

    def _load_from_runtime(self, symbol: str, period: str) -> pd.DataFrame:
        try:
            df = process_symbol(symbol, period)
            if df is None or df.empty:
                return pd.DataFrame()
            return df.copy()
        except Exception as e:
            print(f"[Runtime fetch failed] {symbol} [{period}]: {e}")
            return pd.DataFrame()

    def _load_from_csv(self, symbol: str, period: str) -> pd.DataFrame:
        df = self.df_year if period == "year" else self.df_quarter
        if df.empty or "symbol" not in df.columns:
            return pd.DataFrame()
        df_sym = df[df["symbol"].astype(str).str.upper() == symbol].copy()
        return df_sym

    def _update_info_labels(self, symbol: str, period: str, df_sym: pd.DataFrame):
        self.lbl_symbol_info.setText(f"Mã: {symbol}")
        self.lbl_period_info.setText(f"Loại kỳ: {'Năm' if period == 'year' else 'Quý'}")
        self.lbl_rows_info.setText(f"Số dòng: {len(df_sym)}")

        if not df_sym.empty and "year_quarter" in df_sym.columns:
            latest_yq = df_sym.iloc[0]["year_quarter"]
            latest_label = self._format_period_label(latest_yq, period)
            self.lbl_latest_info.setText(f"Dữ liệu mới nhất: {latest_label}")
            self.lbl_intrinsic_period.setText(f"Đang định giá theo kỳ dữ liệu: {latest_label}")
            self.lbl_table_caption.setText(f"Bảng dữ liệu của {symbol} — {latest_label} ở dòng đầu tiên")
        else:
            self.lbl_latest_info.setText("Dữ liệu mới nhất: ---")
            self.lbl_intrinsic_period.setText("Đang định giá theo kỳ dữ liệu: ---")
            self.lbl_table_caption.setText(f"Bảng dữ liệu của {symbol}")

    # ============================================================
    #                        SEARCH
    # ============================================================
    def on_search(self):
        symbol = self.edSymbol.text().strip().upper()
        if not symbol:
            QMessageBox.warning(self, "Lỗi", "Vui lòng nhập mã.")
            return

        period = self.cbPeriod.currentText()

        # 1) ưu tiên fetch trực tiếp
        df_sym = self._load_from_runtime(symbol, period)

        # 2) fallback CSV
        if df_sym.empty:
            df_sym = self._load_from_csv(symbol, period)

        if df_sym.empty:
            QMessageBox.information(
                self,
                "Thông báo",
                f"Không có dữ liệu cho {symbol} ({period})."
            )
            return

        # sort mới nhất lên đầu
        df_sym = self._sort_symbol_df(df_sym)

        # update label info
        self._update_info_labels(symbol, period, df_sym)

        # chuẩn bị dataframe hiển thị
        df_display = self._prepare_display_df(df_sym, period)

        # Hiển thị toàn bộ bảng
        self.table.setModel(PandasModel(df_display))
        self.tabs.setCurrentIndex(0)

        # Lấy dòng mới nhất
        row = df_sym.iloc[0].copy()
        row = self._clean_numeric_series(row)
        self.current_row = row

        # Cập nhật Trend Charts
        self._update_trend_charts(df_sym, symbol, period)

        # Auto-fill intrinsic
        self._fill_intrinsic_inputs(row)

    # ============================================================
    #                   TREND CHARTS
    # ============================================================
    def _update_trend_charts(self, df_sym: pd.DataFrame, symbol: str, period: str):
        html = generate_trend_html(df_sym, symbol, period, self._format_period_label)
        self.web_trend.setHtml(html)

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
        fair = self.in_fcf.value() * (1 + self.in_fcf_growth.value() / 100) * 10
        self.lbl_fcf.setText(f"Giá trị hợp lý (FCF): {fair:,.0f} VND")