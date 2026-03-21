from __future__ import annotations
import time, random, threading
from pathlib import Path
import pandas as pd

# ========================= CONFIG =========================
SOURCE      = "VCI"
LANG        = "vi"
CACHE_DIR   = Path("cache_v3")
CACHE_DIR.mkdir(exist_ok=True)

# ========================= API KEY SETUP =========================
# 👇 ĐIỀN API KEY CỦA BẠN VÀO ĐÂY
# Lấy key miễn phí tại: vnstocks.com/login (đăng nhập Google)
# Để trống ("") nếu muốn dùng chế độ Guest (20 req/phút)
VNSTOCK_API_KEY = "vnstock_d6868053b6a75a379a7b1b02803c1d21"

def _setup_api_key():
    """Tự động đăng ký API key khi khởi động (chỉ cần 1 lần)."""
    if not VNSTOCK_API_KEY:
        print("⚠ Chạy ở chế độ Guest (20 req/phút). Lấy key miễn phí tại vnstocks.com/login")
        return
    try:
        from vnstock import register_user
        # Đăng ký key — lưu vào file config, không hỏi lại lần sau
        register_user(api_key=VNSTOCK_API_KEY)
        print(f"✔ Đã đăng ký API key vnstock (60 req/phút)")
    except TypeError:
        # Phiên bản cũ hơn của vnstock — gọi interactive
        try:
            import vnstock.core.config as cfg
            cfg.set_api_key(VNSTOCK_API_KEY)
            print(f"✔ Đã set API key vnstock")
        except Exception:
            pass
    except Exception as e:
        print(f"⚠ Không set được API key: {e}")

_setup_api_key()


# Giới hạn số request đồng thời gửi tới API
# Tăng lên nếu nguồn không bị rate-limit (VD: KBS có thể dùng 8-10)
MAX_CONCURRENT = 8   # 60 req/phút ÷ ~4 req/mã × hệ số an toàn
_semaphore = threading.Semaphore(MAX_CONCURRENT)

# ========================= SAFE IMPORT =========================
def import_vn():
    try:
        from vnstock import Vnstock as VN1
        return VN1
    except Exception:
        from vnstock3 import Vnstock as VN3
        return VN3

VN = import_vn()


# ========================= HELPERS =========================
def safe_sleep(a=0.3, b=0.8):
    # Giảm từ (1.0, 2.5) — các luồng đã được semaphore giới hạn
    time.sleep(random.uniform(a, b))


def backoff_sleep(retry):
    t = 5 + retry * 8
    print(f"⏳ Retry {retry} – sleeping {t}s…")
    time.sleep(t)


def flatten(df):
    if df is not None and isinstance(df.columns, pd.MultiIndex):
        df.columns = [" - ".join(map(str, col)).strip() for col in df.columns]
    return df


def find_column(df, keywords):
    if df is None or df.empty:
        return None
    cols = [str(c) for c in df.columns]
    for kw in keywords:
        kw = kw.lower()
        for c in cols:
            if kw in c.lower():
                return c
    return None


def get_series(src_df, keys, length):
    if src_df is None or src_df.empty:
        return pd.Series([pd.NA] * length)
    col = find_column(src_df, keys)
    if col is None or col not in src_df.columns:
        return pd.Series([pd.NA] * length)
    s = src_df[col].reset_index(drop=True)
    if len(s) < length:
        s = s.reindex(range(length))
    return s


def to_num(s):
    return pd.to_numeric(s, errors="coerce")


def safe_div(numerator, denominator):
    num = to_num(numerator)
    den = to_num(denominator).replace(0, pd.NA)
    return num / den


# ========================= NORMALIZE VCI =========================
def normalize_vci_ratio(df):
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
    except Exception:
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
            with _semaphore:
                api     = VN().stock(symbol=symbol, source=SOURCE)
                ratio   = api.finance.ratio(period=period, lang=LANG)
                income  = api.finance.income_statement(period=period, lang=LANG)
                balance = api.finance.balance_sheet(period=period, lang=LANG)
                cash    = api.finance.cash_flow(period=period, lang=LANG)

            ratio   = normalize_vci_ratio(flatten(ratio))
            income  = normalize_vci_ratio(flatten(income))
            balance = normalize_vci_ratio(flatten(balance))
            cash    = normalize_vci_ratio(flatten(cash))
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
    sources = [df for df in [ratio, income, balance, cash] if df is not None and not df.empty]
    base = max(sources, key=len) if sources else pd.DataFrame(index=[0])
    n = len(base)

    df = pd.DataFrame(index=range(n))
    df["symbol"]      = [symbol] * n
    df["period_type"] = [period] * n

    # VCI trả về 2 cột riêng: "Meta - Năm" (năm thực) và "Meta - Kỳ" (1-4=quý, 5=năm)
    # Cần ghép lại thành "2025Q4" hoặc "2025" thay vì chỉ lấy cột Kỳ
    col_nam, col_ky, col_yq = None, None, None
    for src in [ratio, income, balance, cash]:
        if src is None or src.empty:
            continue
        if col_nam is None:
            col_nam = find_column(src, ["năm"])
        if col_ky is None:
            col_ky = find_column(src, ["kỳ"])
        if col_yq is None:
            col_yq = find_column(src, ["year_quarter"])
        if (col_nam and col_ky) or col_yq:
            break

    df["year_quarter"] = base.index.astype(str)
    for src in [ratio, income, balance, cash]:
        if src is None or src.empty:
            continue
        if col_nam and col_nam in src.columns:
            nam_s = src[col_nam].astype(str).reset_index(drop=True)
            if col_ky and col_ky in src.columns:
                ky_s = pd.to_numeric(src[col_ky], errors="coerce").reset_index(drop=True)
                yq_list = []
                for nam, ky in zip(nam_s, ky_s):
                    if pd.isna(ky) or int(ky) == 5:
                        yq_list.append(nam)          # năm → "2025"
                    else:
                        yq_list.append(f"{nam}Q{int(ky)}")  # quý → "2025Q4"
                df["year_quarter"] = yq_list
            else:
                df["year_quarter"] = nam_s
            break
        elif col_yq and col_yq in src.columns:
            df["year_quarter"] = src[col_yq].astype(str).reset_index(drop=True)
            break

    df["EPS"]   = get_series(ratio, ["EPS"], n)
    df["ROE"]   = get_series(ratio, ["ROE"], n)
    df["BVPS"]  = get_series(ratio, ["BVPS"], n)
    df["PE"]    = get_series(ratio, ["P/E"], n)
    df["PB"]    = get_series(ratio, ["P/B"], n)
    df["Price"] = get_series(ratio, ["giá thị trường", "price", "thị giá"], n)
    df["Shares_Outstanding"] = get_series(
        ratio,
        ["số cp lưu hành", "cổ phiếu lưu hành", "shares outstanding", "khối lượng cp đang lưu hành"],
        n,
    )
    df["Revenue"]      = get_series(income, ["doanh thu thuần", "doanh thu bán hàng", "doanh thu"], n)
    df["COGS"]         = get_series(income, ["giá vốn hàng bán", "giá vốn"], n)
    df["Gross_Profit"] = get_series(income, ["lợi nhuận gộp"], n)
    df["NetProfit"]    = get_series(income, ["lợi nhuận sau thuế", "lợi nhuận sau thuế thu nhập doanh nghiệp", "lnst"], n)
    df["EBIT"]         = get_series(income, ["lợi nhuận từ hoạt động kinh doanh", "ebit"], n)
    df["Interest_Exp"] = get_series(income, ["chi phí lãi vay", "interest expense"], n)
    df["Revenue_Gr"]   = get_series(income, ["tăng trưởng doanh thu", "revenue growth"], n)
    df["NetProfit_Gr"] = get_series(income, ["tăng trưởng lnst", "profit growth", "net profit growth"], n)

    df["Receivable"]        = get_series(balance, ["phải thu ngắn hạn", "các khoản phải thu", "phải thu"], n)
    df["Inventory"]         = get_series(balance, ["hàng tồn kho", "tồn kho"], n)
    df["Payables"]          = get_series(balance, ["phải trả người bán", "người bán ngắn hạn", "phải trả"], n)
    df["Total_Assets"]      = get_series(balance, ["tổng cộng tài sản", "tổng tài sản"], n)
    df["Total_Liabilities"] = get_series(balance, ["nợ phải trả", "tổng nợ phải trả"], n)
    df["Financial_Debt"]    = get_series(
        balance,
        ["vay và nợ thuê tài chính", "vay ngắn hạn và dài hạn", "vay ngắn hạn",
         "vay dài hạn", "financial debt", "interest bearing debt"],
        n,
    )
    df["Equity"]  = get_series(balance, ["vốn chủ sở hữu", "vốn và quỹ"], n)
    df["Cash_CE"] = get_series(balance, ["tiền và tương đương tiền", "tiền, tương đương tiền", "tiền"], n)

    df["CFO"] = get_series(
        cash,
        ["lưu chuyển tiền thuần từ hoạt động kinh doanh", "tiền thuần từ hoạt động kinh doanh",
         "net cash from operating activities", "lưu chuyển tiền thuần hđkd",
         "tiền thuần từ hđkd", "ncfo", "operating activities"],
        n,
    )
    df["Capex"] = get_series(
        cash,
        ["tiền chi để mua sắm, xây dựng tài sản cố định", "mua sắm, xây dựng tscđ",
         "chi đầu tư tài sản cố định", "capital expenditure", "capex", "tscd"],
        n,
    )
    df["Depreciation"] = get_series(cash, ["khấu hao", "depreciation"], n)

    gp_from_raw        = to_num(df["Revenue"]) - to_num(df["COGS"])
    df["Gross_Profit"] = to_num(df["Gross_Profit"]).fillna(gp_from_raw)

    df["Gross_Margin"]     = safe_div(df["Gross_Profit"], df["Revenue"])
    df["Operating_Margin"] = safe_div(df["EBIT"], df["Revenue"])
    df["Net_Margin"]       = safe_div(df["NetProfit"], df["Revenue"])
    df["ROA"]              = safe_div(df["NetProfit"], df["Total_Assets"])
    df["ROE_Calc"]         = safe_div(df["NetProfit"], df["Equity"])

    eps_num = to_num(df["EPS"])
    rev_num = to_num(df["Revenue"])
    np_num  = to_num(df["NetProfit"])
    df["EPS_Growth"]            = safe_div(eps_num - eps_num.shift(-1), eps_num.shift(-1))
    df["Revenue_Growth_Calc"]   = safe_div(rev_num - rev_num.shift(-1), rev_num.shift(-1))
    df["NetProfit_Growth_Calc"] = safe_div(np_num  - np_num.shift(-1),  np_num.shift(-1))

    df["FCF"]                   = to_num(df["CFO"]) - to_num(df["Capex"])
    df["EBITDA"]                = to_num(df["EBIT"]) + to_num(df["Depreciation"])
    df["CFO_to_NP"]             = safe_div(df["CFO"], df["NetProfit"])
    df["Capex_to_CFO"]          = safe_div(df["Capex"], df["CFO"])
    df["Debt_to_Equity"]        = safe_div(df["Financial_Debt"], df["Equity"])
    df["Debt_Ratio"]            = safe_div(df["Financial_Debt"], df["Total_Assets"])
    df["Liabilities_to_Assets"] = safe_div(df["Total_Liabilities"], df["Total_Assets"])
    df["Interest_Coverage"]     = safe_div(df["EBIT"], df["Interest_Exp"])
    df["Cash_Ratio"]            = safe_div(df["Cash_CE"], df["Financial_Debt"])

    df["Receivable_to_Revenue"] = safe_div(df["Receivable"], df["Revenue"])
    df["Inventory_to_Revenue"]  = safe_div(df["Inventory"],  df["Revenue"])
    df["Payables_to_Revenue"]   = safe_div(df["Payables"],   df["Revenue"])

    df["EPS_Calc"] = safe_div(df["NetProfit"], df["Shares_Outstanding"])
    df["PE_Calc"]  = safe_div(df["Price"], df["EPS_Calc"].fillna(df["EPS"]))
    df["PB_Calc"]  = safe_div(df["Price"], df["BVPS"])

    df["Business_Model"] = pd.NA
    df["Sector"]         = pd.NA
    df["Industry"]       = pd.NA
    df["FCF_Stability"]     = None
    df["ROE_Stability"]     = None
    df["EPS_Stability"]     = None
    df["Revenue_Stability"] = None
    df["NP_Stability"]      = None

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