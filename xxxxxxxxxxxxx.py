from vnstock import Vnstock
import pandas as pd

def test_full_cash_flow(symbol="FPT"):
    print(f"\n======================")
    print(f"   FULL CASH FLOW — {symbol}")
    print(f"======================\n")

    api = Vnstock().stock(symbol=symbol, source="VCI")
    cash = api.finance.cash_flow(period="year", lang="vi")

    print("\n=== TẤT CẢ CỘT TRONG CASH FLOW ===\n")
    for col in cash.columns:
        print(col)

    print("\n=== TOÀN BỘ CASH FLOW (FULL) ===\n")
    print(cash)

    # Từ khóa để tìm cột liên quan HĐKD
    keywords = [
        "hoạt động kinh doanh",
        "hđkd",
        "net cash",
        "lưu chuyển",
        "tiền thuần",
        "operating"
    ]

    print("\n=== CÁC CỘT LIÊN QUAN HĐKD / CFO ===\n")
    related_cols = []
    for col in cash.columns:
        col_l = col.lower()
        if any(k in col_l for k in keywords):
            print(f"✓ {col}")
            related_cols.append(col)

    print("\n=== GIÁ TRỊ CHI TIẾT TỪNG CỘT LIÊN QUAN HĐKD ===\n")
    for col in related_cols:
        print(f"\n----- {col} -----")
        print(cash[col])

    # ============================================
    # 📌 XUẤT FILE EXCEL
    # ============================================
    out_name = f"cashflow_{symbol}.xlsx"
    cash.to_excel(out_name, index=False)


    print(f"\n📁 Đã xuất toàn bộ Cash Flow ra file: {out_name}")
    print("\n=== KẾT THÚC HIỂN THỊ FULL CASH FLOW ===\n")


# CHẠY HÀM TEST — đổi mã tùy ý
test_full_cash_flow("VIC")
