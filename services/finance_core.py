from __future__ import annotations
import time, random
from pathlib import Path
import pandas as pd

# ========================= CONFIG =========================
SOURCE = "VCI"
LANG = "vi"
CACHE_DIR = Path("cache_v3")
CACHE_DIR.mkdir(exist_ok=True)

# ========================= SAFE IMPORT =========================
def import_vn():
    try:
        from vnstock import Vnstock as VN1
        return VN1
    except:
        from vnstock3 import Vnstock as VN3
        return VN3

VN = import_vn()


# ========================= HELPERS =========================
def safe_sleep(a=1.0, b=2.5):
    time.sleep(random.uniform(a, b))

def backoff_sleep(retry):
    t = 5 + retry * 8
    print(f"⏳ Retry {retry} – sleeping {t}s…")
    time.sleep(t)

def flatten(df):
    if df is not None and isinstance(df.columns, pd.MultiIndex):
        df.columns = [' - '.join(map(str, col)).strip() for col in df.columns]
    return df

def find_column(df: pd.DataFrame, keywords):
    if df is None or df.empty:
        return None
    cols = [str(c) for c in df.columns]
    for kw in keywords:
        kw = kw.lower()
        for c in cols:
            if kw in c.lower():
                return c
    return None


# ========================= NORMALIZE VCI =========================
def normalize_vci_ratio(df: pd.DataFrame):
    if df is None or df.empty:
        return df

    first_col = str(df.columns[0]).lower()
    if not any(x in first_col for x in ["chỉ", "tiêu", "eps", "roe", "bvps", "p/b", "p/e"]):
        return df

    try:
        metric_col = df.columns[0]
        df2 = df.set_index(metric_col)
        df2 = df2.dropna(axis=1, how="all")
        df2 = df2.T.reset_index()
        df2 = df2.rename(columns={"index": "year_quarter"})
        df2 = df2[df2["year_quarter"].astype(str).str.contains(r"\d{4}")]
        return df2.reset_index(drop=True)
    except:
        return df


# ========================= CACHE =========================
def load_cache(symbol, period):
    p = CACHE_DIR / f"{symbol}_{period}.parquet"
    if p.exists():
        return pd.read_parquet(p)
    return None

def save_cache(symbol, period, df):
    p = CACHE_DIR / f"{symbol}_{period}.parquet"
    df.to_parquet(p, index=False)


# ========================= FETCH =========================
def fetch(symbol, period):
    for retry in range(10):
        try:
            api = VN().stock(symbol=symbol, source=SOURCE)

            ratio = api.finance.ratio(period=period, lang=LANG)
            income = api.finance.income_statement(period=period, lang=LANG)
            balance = api.finance.balance_sheet(period=period, lang=LANG)
            cash = api.finance.cash_flow(period=period, lang=LANG)

            ratio = normalize_vci_ratio(flatten(ratio))
            income = normalize_vci_ratio(flatten(income))
            balance = normalize_vci_ratio(flatten(balance))
            cash = normalize_vci_ratio(flatten(cash))

            return ratio, income, balance, cash

        except Exception as e:
            msg = str(e).lower()
            print(f"⚠ ERROR fetching {symbol} [{period}]: {e}")

            if "429" in msg or "403" in msg:
                backoff_sleep(retry)
            else:
                safe_sleep(2, 4)

    print(f"❌ Permanent failure: {symbol} [{period}]")
    return None, None, None, None


# ========================= BUILD METRICS =========================
def build_metrics(symbol, period, ratio, income, balance, cash):
    # ====== BASE ======
    df = pd.DataFrame()
    df["symbol"] = [symbol] * len(ratio)

    col_yq = find_column(ratio, ["year", "quarter", "kỳ", "year_quarter"])
    df["year_quarter"] = ratio[col_yq].astype(str) if col_yq else ratio.index.astype(str)

    # Helper
    def get(src_df, keys):
        col = find_column(src_df, keys)
        return src_df[col] if col in src_df else None

    # ======================
    #  CORE FINANCIAL DATA
    # ======================
    df["EPS"] = get(ratio, ["EPS"])
    df["ROE"] = get(ratio, ["ROE"])
    df["BVPS"] = get(ratio, ["BVPS"])
    df["PE"] = get(ratio, ["P/E"])
    df["PB"] = get(ratio, ["P/B"])

    df["Revenue"] = get(income, ["Doanh thu"])
    df["Gross_Profit"] = get(income, ["lợi nhuận gộp"])
    df["NetProfit"] = get(income, ["lợi nhuận sau thuế", "LNST"])
    df["EBIT"] = get(income, ["lợi nhuận từ hoạt động kinh doanh"])
    df["Interest_Exp"] = get(income, ["chi phí lãi vay"])

    df["Revenue_Gr"] = get(income, ["tăng trưởng doanh thu"])
    df["NetProfit_Gr"] = get(income, ["tăng trưởng lnst"])

    df["Receivable"] = get(balance, ["phải thu"])
    df["Inventory"] = get(balance, ["tồn kho"])
    df["Payables"] = get(balance, ["phải trả"])

    df["Total_Debt"] = get(balance, ["nợ phải trả", "tổng nợ"])
    df["Equity"] = get(balance, ["vốn chủ sở hữu"])
    df["Cash_CE"] = get(balance, ["tiền", "tương đương tiền"])

    df["CFO"] = get(
    cash,
    [
        "lưu chuyển tiền thuần từ hoạt động kinh doanh",
        "tiền thuần từ hoạt động kinh doanh",
        "net cash from operating activities",
        "lưu chuyển tiền thuần hđkd",
        "tiền thuần từ hđkd",
        "ncfo",                    # phòng trường hợp viết tắt
        "operating activities"     # phòng trường hợp tiếng Anh
    ]
)

    df["Capex"] = get(cash, ["tscd", "đầu tư"])
    df["Depreciation"] = get(cash, ["khấu hao"])

    # ======================
    #   COMPUTED CORE
    # ======================
    # Net Margin
    try:
        df["Net_Margi"] = df["NetProfit"].astype(float) / df["Revenue"].astype(float)
    except:
        df["Net_Margi"] = None

    # EPS Growth
    try:
        eps = df["EPS"].astype(float)
        df["EPS_Grow"] = (eps - eps.shift(-1)) / eps.shift(-1)
    except:
        df["EPS_Grow"] = None

    # FCF
    try:
        df["FCF"] = df["CFO"].astype(float) - df["Capex"].astype(float)
    except:
        df["FCF"] = None

    # EBITDA
    try:
        df["EBITDA"] = df["EBIT"].astype(float) + df["Depreciation"].astype(float)
    except:
        df["EBITDA"] = None

    # ===== VALIDATION METRICS =====

    # 1. Gross Margin
    try:
        df["Gross_Margin"] = df["Gross_Profit"].astype(float) / df["Revenue"].astype(float)
    except:
        df["Gross_Margin"] = None

    # 2. Operating Margin
    try:
        df["Operating_Margin"] = df["EBIT"].astype(float) / df["Revenue"].astype(float)
    except:
        df["Operating_Margin"] = None

    # 3. CFO / NetProfit
    try:
        df["CFO_to_NP"] = df["CFO"].astype(float) / df["NetProfit"].astype(float)
    except:
        df["CFO_to_NP"] = None

    # 4. Capex / CFO
    try:
        df["Capex_to_CFO"] = df["Capex"].astype(float) / df["CFO"].astype(float)
    except:
        df["Capex_to_CFO"] = None

    # 5. Receivable / Revenue
    try:
        df["Receivable_to_Revenue"] = df["Receivable"].astype(float) / df["Revenue"].astype(float)
    except:
        df["Receivable_to_Revenue"] = None

    # 6. Inventory / Revenue
    try:
        df["Inventory_to_Revenue"] = df["Inventory"].astype(float) / df["Revenue"].astype(float)
    except:
        df["Inventory_to_Revenue"] = None

    # 7. Payables / Revenue
    try:
        df["Payables_to_Revenue"] = df["Payables"].astype(float) / df["Revenue"].astype(float)
    except:
        df["Payables_to_Revenue"] = None

    # 8. Debt / Equity
    try:
        df["Debt_to_Equity"] = df["Total_Debt"].astype(float) / df["Equity"].astype(float)
    except:
        df["Debt_to_Equity"] = None

    # 9. Interest Coverage (EBIT / Interest)
    try:
        df["Interest_Coverage"] = df["EBIT"].astype(float) / df["Interest_Exp"].astype(float)
    except:
        df["Interest_Coverage"] = None

    # 10. Cash Ratio
    try:
        df["Cash_Ratio"] = df["Cash_CE"].astype(float) / df["Total_Debt"].astype(float)
    except:
        df["Cash_Ratio"] = None

    # 11–15. Stability Check (rolling standard deviation)
    # (1 kỳ không có ý nghĩa → để None; phần mềm khác sẽ tính thêm nếu cần)

    df["FCF_Stability"] = None
    df["ROE_Stability"] = None
    df["EPS_Stability"] = None
    df["Revenue_Stability"] = None
    df["NP_Stability"] = None

    return df



# ========================= PROCESS SYMBOL =========================
def process_symbol(symbol, period):
    cached = load_cache(symbol, period)
    if cached is not None:
        print(f"⚡ Cache hit: {symbol} [{period}]")
        return cached

    ratio, income, balance, cash = fetch(symbol, period)
    if ratio is not None:
        df = build_metrics(symbol, period, ratio, income, balance, cash)
        save_cache(symbol, period, df)
        print(f"✔ Cached: {symbol} [{period}]")
        return df

    print(f"❌ No data: {symbol} [{period}]")
    return None
