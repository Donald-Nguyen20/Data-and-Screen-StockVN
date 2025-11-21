import requests
import pandas as pd
from pathlib import Path

TV_URL = "https://scanner.tradingview.com/vietnam/scan"

FIELDS = ["name", "description", "market_cap_basic", "currency", "close"]

BASE_PAYLOAD = {
    "filter": [],
    "options": {"lang": "en"},
    "range": [0, 2000],
    "symbols": {"query": {"types": []}, "tickers": []},
    "columns": FIELDS,
    "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"}
}

def fetch_top_symbols(limit, log):
    log.emit("🔍 Đang lấy dữ liệu từ TradingView...")

    resp = requests.post(TV_URL, json=BASE_PAYLOAD)
    resp.raise_for_status()

    data = resp.json().get("data", [])
    symbols = []

    for row in data:
        d = dict(zip(FIELDS, row["d"]))
        symbols.append(d)

    df = pd.DataFrame(symbols)
    df = df.rename(columns={"name": "symbol", "market_cap_basic": "market_cap"})
    df = df.dropna(subset=["symbol", "market_cap"])
    df = df.sort_values("market_cap", ascending=False).head(limit)

    out = Path("symbols_top.csv")

    df[["symbol"]].to_csv(out, index=False, encoding="utf-8-sig")

    log.emit(f"✅ Saved symbols list → {out}")
    return out
