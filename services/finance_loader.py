import pandas as pd
from services.finance_core import process_symbol   # file core anh đang dùng
from pathlib import Path


def run_finance_job(symbols_csv, source, log):

    log.emit("📂 Đọc danh sách mã…")

    # ---- FIX LỖI: thiếu import pandas → đã thêm vào ----
    df_symbols = pd.read_csv(symbols_csv)

    symbols = df_symbols.iloc[:, 0].dropna().unique().tolist()
    log.emit(f"📌 Có {len(symbols)} mã cần tải dữ liệu…")

    # ====== LOOP YEAR + QUARTER ======
    all_year = []
    all_quarter = []

    for sym in symbols:
        log.emit(f"\n➡ {sym} (YEAR)")
        df_y = process_symbol(sym, "year")
        if df_y is not None:
            all_year.append(df_y)

        log.emit(f"➡ {sym} (QUARTER)")
        df_q = process_symbol(sym, "quarter")
        if df_q is not None:
            all_quarter.append(df_q)

    # ====== SAVE OUTPUT ======
    Path("data").mkdir(exist_ok=True)

    if all_year:
        out_y = Path("output_year.csv")
        pd.concat(all_year, ignore_index=True).to_csv(out_y, index=False, encoding="utf-8-sig")
        log.emit(f"🎉 YEAR CSV OK → {out_y}")

    if all_quarter:
        out_q = Path("output_quarter.csv")
        pd.concat(all_quarter, ignore_index=True).to_csv(out_q, index=False, encoding="utf-8-sig")
        log.emit(f"🎉 QUARTER CSV OK → {out_q}")

    log.emit("✨ HOÀN TẤT ALL DATA!")
