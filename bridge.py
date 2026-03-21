# bridge.py  —  Python ↔ JavaScript via QWebChannel
from __future__ import annotations

import json
import math
import re
from datetime import datetime

import pandas as pd
from PySide6.QtCore import QObject, QThread, Signal, Slot

from services.finance_core import process_symbol


# ──────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────
def _clean_json(obj):
    """Replace NaN/Inf/numpy scalars so json.dumps won't fail."""
    if isinstance(obj, list):
        return [_clean_json(v) for v in obj]
    if isinstance(obj, dict):
        return {k: _clean_json(v) for k, v in obj.items()}
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    try:
        import numpy as np
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return None if (math.isnan(float(obj)) or math.isinf(float(obj))) else float(obj)
    except ImportError:
        pass
    return obj


def _parse_yq(val) -> int:
    s = str(val).strip().upper()
    if s.isdigit() and len(s) == 4:
        return int(s) * 10
    m = re.search(r"(\d{4}).*Q([1-4])", s)
    if m:
        return int(m.group(1)) * 10 + int(m.group(2))
    m = re.search(r"Q([1-4]).*(\d{4})", s)
    if m:
        return int(m.group(2)) * 10 + int(m.group(1))
    return -1


def _fmt_period(yq, period: str) -> str:
    s = str(yq).strip().upper()
    cy = datetime.now().year
    if period == "year":
        if s.isdigit() and len(s) == 4:
            return f"Năm {s}"
        if s.isdigit():
            return f"Năm {cy - (int(s) - 1)}"
    m = re.search(r"(\d{4}).*Q([1-4])", s)
    if m:
        return f"Q{m.group(2)}/{m.group(1)}"
    m = re.search(r"Q([1-4]).*(\d{4})", s)
    if m:
        return f"Q{m.group(1)}/{m.group(2)}"
    if s.isdigit():
        idx = int(s)
        return f"Q{4 - (idx-1)%4}/{cy - (idx-1)//4}"
    return s


# ──────────────────────────────────────────────────────────────
# Search worker  (runs in a QThread to avoid blocking the UI)
# ──────────────────────────────────────────────────────────────
class _SearchWorker(QObject):
    result   = Signal(str)
    log      = Signal(str)
    finished = Signal()

    def __init__(self, symbol: str, period: str,
                 df_year: pd.DataFrame, df_quarter: pd.DataFrame):
        super().__init__()
        self.symbol     = symbol
        self.period     = period
        self.df_year    = df_year
        self.df_quarter = df_quarter

    def run(self):
        symbol, period = self.symbol.upper(), self.period
        try:
            self.log.emit(f"Đang tải {symbol} [{period}]…")
            df = process_symbol(symbol, period)

            # CSV fallback
            if df is None or df.empty:
                src = self.df_year if period == "year" else self.df_quarter
                if not src.empty and "symbol" in src.columns:
                    df = src[src["symbol"].astype(str).str.upper() == symbol].copy()

            if df is None or df.empty:
                self.result.emit(json.dumps(
                    {"error": f"Không có dữ liệu cho {symbol}"}
                ))
                return

            # Sort newest first
            if "year_quarter" in df.columns:
                df = df.copy()
                df["__s"] = df["year_quarter"].apply(_parse_yq)
                df = df.sort_values("__s", ascending=False).drop(columns="__s")
            df = df.reset_index(drop=True)

            # Chart data — chronological (oldest → newest)
            dc = df.iloc[::-1].reset_index(drop=True)
            if "year_quarter" in dc.columns:
                x = [_fmt_period(v, period) for v in dc["year_quarter"]]
            else:
                x = list(range(len(dc)))

            def col(name, scale=1.0):
                if name not in dc.columns:
                    return [None] * len(dc)
                return [
                    None if pd.isna(v) else round(float(v) * scale, 4)
                    for v in pd.to_numeric(dc[name], errors="coerce")
                ]

            chart_data = {
                "x": x,
                "roe":                   col("ROE",          100),
                "roa":                   col("ROA",          100),
                "gross_margin":          col("Gross_Margin", 100),
                "net_margin":            col("Net_Margin",   100),
                "revenue":               col("Revenue",      1e-9),
                "net_profit":            col("NetProfit",    1e-9),
                "fcf":                   col("FCF",          1e-9),
                "debt_to_equity":        col("Debt_to_Equity"),
                "interest_coverage":     col("Interest_Coverage"),
                "cfo_to_np":             col("CFO_to_NP"),
                "receivable_to_revenue": col("Receivable_to_Revenue"),
                "inventory_to_revenue":  col("Inventory_to_Revenue"),
            }

            # Add display label column
            if "year_quarter" in df.columns:
                df = df.copy()
                df["Kỳ"] = df["year_quarter"].apply(
                    lambda v: _fmt_period(v, period)
                )

            rows   = _clean_json(df.to_dict(orient="records"))
            latest = _clean_json([df.iloc[0].to_dict()])[0]
            latest_label = _fmt_period(
                df.iloc[0].get("year_quarter", ""), period
            ) if not df.empty else "---"

            payload = {
                "symbol": symbol,
                "period": period,
                "rows":   rows,
                "chart_data": chart_data,
                "latest": latest,
                "info": {
                    "rows":          len(df),
                    "latest_period": latest_label,
                    "period_type":   "Năm" if period == "year" else "Quý",
                },
            }
            self.result.emit(
                json.dumps(payload, ensure_ascii=False, default=str)
            )

        except Exception as exc:
            self.log.emit(f"Lỗi search: {exc}")
            self.result.emit(json.dumps({"error": str(exc)}))
        finally:
            self.finished.emit()


# ──────────────────────────────────────────────────────────────
# Bridge  (lives on the main thread, exposed to JS)
# ──────────────────────────────────────────────────────────────
class Bridge(QObject):

    # ── Signals → JavaScript ──
    log           = Signal(str)
    search_result = Signal(str)
    fetch_log     = Signal(str)
    fetch_done    = Signal()
    dcf_result    = Signal(str)
    pe_result     = Signal(str)
    fcf_result    = Signal(str)

    def __init__(self):
        super().__init__()
        # Keep references to BOTH threads AND workers to prevent GC
        self._threads: list[QThread]  = []
        self._workers: list[QObject]  = []
        self._df_year    = pd.DataFrame()
        self._df_quarter = pd.DataFrame()
        self._reload_csv()

    # ── CSV reload ────────────────────────────────────────────
    def _reload_csv(self):
        for attr, path in [("_df_year",    "output_year.csv"),
                           ("_df_quarter", "output_quarter.csv")]:
            try:
                setattr(self, attr, pd.read_csv(path))
            except Exception:
                setattr(self, attr, pd.DataFrame())

    # ── Thread runner ─────────────────────────────────────────
    def _run(self, worker: QObject, thread: QThread):
        """Move worker to thread, store both refs, then start."""
        worker.moveToThread(thread)
        thread.started.connect(worker.run)

        # CRITICAL: store worker ref so Python GC doesn't collect it
        self._workers.append(worker)
        self._threads.append(thread)

        def _cleanup(t=thread, w=worker):
            if t in self._threads: self._threads.remove(t)
            if w in self._workers: self._workers.remove(w)

        thread.finished.connect(_cleanup)
        thread.start()

    # ── Slots called from JavaScript ─────────────────────────
    @Slot(str, str)
    def search(self, symbol: str, period: str):
        thread = QThread()
        worker = _SearchWorker(
            symbol, period,
            self._df_year.copy(), self._df_quarter.copy()
        )
        worker.result.connect(self.search_result)
        worker.log.connect(self.log)
        worker.finished.connect(thread.quit)
        self._run(worker, thread)

    @Slot(int, str)
    def fetch_top(self, count: int, source: str):
        from workers.fetch_top_worker import FetchTopWorker
        thread = QThread()
        worker = FetchTopWorker(limit=count)
        worker.log.connect(self.fetch_log)
        worker.finished.connect(
            lambda path, s=source: self._on_top_done(path, s)
        )
        worker.finished.connect(thread.quit)
        self._run(worker, thread)

    def _on_top_done(self, symbols_csv: str, source: str):
        if not symbols_csv:
            self.fetch_log.emit("Không lấy được danh sách mã.")
            self.fetch_done.emit()
            return
        from workers.fetch_finance_worker import FinanceWorker
        thread = QThread()
        worker = FinanceWorker(symbols_csv, source)
        worker.log.connect(self.fetch_log)
        worker.finished.connect(self._on_fetch_done)
        worker.finished.connect(thread.quit)
        self._run(worker, thread)

    def _on_fetch_done(self):
        self._reload_csv()
        self.fetch_done.emit()

    @Slot(float, float, float, float)
    def calc_dcf(self, growth: float, discount: float,
                 terminal: float, base: float):
        g, d, t = growth / 100, discount / 100, terminal / 100
        fair = base * (1 + g) / max(d - t, 0.0001)
        self.dcf_result.emit(f"{fair:,.0f} VND")

    @Slot(float, float)
    def calc_pe(self, eps: float, pe: float):
        self.pe_result.emit(f"{eps * pe:,.0f} VND")

    @Slot(float, float)
    def calc_fcf(self, fcf: float, fcf_growth: float):
        fair = fcf * (1 + fcf_growth / 100) * 10
        self.fcf_result.emit(f"{fair:,.0f} VND")
