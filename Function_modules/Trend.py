from __future__ import annotations
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


COLORS = ["#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#06b6d4"]


def generate_trend_html(df: pd.DataFrame, symbol: str, period: str,
                        format_period_label_fn) -> str:
    """
    Tạo HTML Plotly 4-chart trend cho một mã chứng khoán.

    Parameters
    ----------
    df                   : DataFrame đã sort mới nhất lên đầu (output của _sort_symbol_df)
    symbol               : mã CK, dùng cho tiêu đề
    period               : "year" | "quarter"
    format_period_label_fn : hàm (yq, period) → str  (truyền từ MainWindow)
    """
    # Đảo ngược: cũ → mới (trái → phải trên chart)
    df_c = df.iloc[::-1].reset_index(drop=True)

    if "year_quarter" in df_c.columns:
        x = [format_period_label_fn(v, period) for v in df_c["year_quarter"]]
    else:
        x = list(range(len(df_c)))

    def col(name: str, scale: float = 1.0):
        if name not in df_c.columns:
            return [None] * len(df_c)
        return [
            None if pd.isna(v) else round(float(v) * scale, 4)
            for v in pd.to_numeric(df_c[name], errors="coerce")
        ]

    fig = make_subplots(
        rows=2, cols=2,
        subplot_titles=[
            "📈 Tăng trưởng – Growth (%)",
            "💰 Doanh thu & Lợi nhuận (tỷ VND)",
            "🛡️ Sức khỏe tài chính – Risk",
            "⚙️ Chất lượng hoạt động – Efficiency",
        ],
        vertical_spacing=0.14,
        horizontal_spacing=0.08,
    )

    # ── Chart 1: Growth ──────────────────────────────────────────
    # ROE, ROA, Gross_Margin, Net_Margin đều nhân 100 → đơn vị %
    for name, label, c in [
        ("ROE",          "ROE %",          COLORS[0]),
        ("ROA",          "ROA %",          COLORS[3]),
        ("Gross_Margin", "Gross Margin %", COLORS[1]),
        ("Net_Margin",   "Net Margin %",   COLORS[2]),
    ]:
        fig.add_trace(go.Scatter(
            x=x, y=col(name, 100.0), name=label,
            mode="lines+markers",
            line=dict(color=c, width=2),
            marker=dict(size=5),
        ), row=1, col=1)

    # ── Chart 2: Scale ───────────────────────────────────────────
    rev_raw = pd.to_numeric(
        df_c["Revenue"] if "Revenue" in df_c.columns else pd.Series(),
        errors="coerce",
    )
    auto_scale = 1e-9 if (not rev_raw.dropna().empty and rev_raw.dropna().abs().max() > 1e9) else 1.0

    for name, label, c in [
        ("Revenue",   "Doanh thu",      COLORS[0]),
        ("NetProfit", "Lợi nhuận ròng", COLORS[1]),
        ("FCF",       "FCF",            COLORS[2]),
    ]:
        fig.add_trace(go.Bar(
            x=x, y=col(name, auto_scale), name=label,
            marker_color=c, opacity=0.8,
        ), row=1, col=2)

    # ── Chart 3: Risk ────────────────────────────────────────────
    for name, label, c in [
        ("Debt_to_Equity",    "Nợ/Vốn CSH",        COLORS[0]),
        ("Interest_Coverage", "Interest Coverage",  COLORS[1]),
        ("CFO_to_NP",         "CFO/Lợi nhuận",      COLORS[2]),
    ]:
        fig.add_trace(go.Scatter(
            x=x, y=col(name), name=label,
            mode="lines+markers",
            line=dict(color=c, width=2),
            marker=dict(size=5),
        ), row=2, col=1)

    # ── Chart 4: Efficiency ──────────────────────────────────────
    for name, label, c in [
        ("Receivable_to_Revenue", "Phải thu/DT", COLORS[0]),
        ("Inventory_to_Revenue",  "Tồn kho/DT",  COLORS[1]),
    ]:
        fig.add_trace(go.Scatter(
            x=x, y=col(name), name=label,
            mode="lines+markers",
            line=dict(color=c, width=2),
            marker=dict(size=5),
        ), row=2, col=2)

    # ── Layout ───────────────────────────────────────────────────
    period_label = "Năm" if period == "year" else "Quý"
    fig.update_layout(
        title=dict(
            text=f"<b>{symbol}</b> — Trend Analysis ({period_label})",
            font=dict(size=18), x=0.5,
        ),
        height=720,
        paper_bgcolor="#f8fafc",
        plot_bgcolor="#ffffff",
        font=dict(family="Arial", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=-0.25, xanchor="center", x=0.5),
        hovermode="x unified",
        margin=dict(t=80, b=80, l=50, r=30),
    )
    fig.update_xaxes(tickangle=-35, tickfont=dict(size=10), showgrid=True, gridcolor="#e5e7eb")
    fig.update_yaxes(showgrid=True, gridcolor="#e5e7eb", zeroline=True, zerolinecolor="#d1d5db")

    return fig.to_html(include_plotlyjs="cdn", full_html=True)
