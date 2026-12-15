"""
Generate 4 publication-grade executive PNG charts from verified SQL outputs
for GitHub README embedding and portfolio walkthroughs.
"""

from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SQL_RES = ROOT / "outputs" / "sql_results"
CHART_DIR = ROOT / "outputs" / "charts"
CHART_DIR.mkdir(parents=True, exist_ok=True)

# Clean executive palette
NAVY = "#1B365D"
TEAL = "#0F766E"
SLATE = "#64748B"
LIGHT_GRAY = "#E2E8F0"
AMBER = "#D97706"
CORAL = "#DC2626"
BG = "#FFFFFF"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.8,
    "axes.facecolor": BG,
    "figure.facecolor": BG,
    "text.color": "#1E293B",
    "axes.labelcolor": "#334155",
    "xtick.color": "#475569",
    "ytick.color": "#475569",
})


def chart_01_pnl_and_waterfall():
    pnl = pd.read_csv(SQL_RES / "02_accrual_vs_cash_bridge.csv")
    months = ["Jun", "Jul", "Aug", "Sep", "Oct", "Nov"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.6), gridspec_kw={"width_ratios": [1.15, 1.0]})
    fig.suptitle(
        "Café Vereda • Bistrô — 6-Month Financial Ramp & Accrual-to-Cash Bridge (Jun–Nov 2026)",
        fontsize=13.5, fontweight="bold", color=NAVY, y=0.98
    )

    # Panel 1: Monthly Net Sales & Operating Contribution + CMV %
    x = np.arange(len(months))
    w = 0.36
    b1 = ax1.bar(x - w/2, pnl["net_billed_accrual_brl"] / 1000, width=w, color=NAVY, label="Net Billed Sales (Accrual)")
    b2 = ax1.bar(x + w/2, pnl["accrual_contribution_brl"] / 1000, width=w, color=TEAL, label="Operating Contribution")
    ax1.axhline(10.5, color=SLATE, linestyle="--", linewidth=1.1, label="Monthly Fixed OpEx Ref (R$ 10.5k)")

    for bar in b1:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width()/2, h + 0.45, f"R${h:.1f}k", ha="center", va="bottom", fontsize=8.2, fontweight="bold", color=NAVY)
    for bar in b2:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width()/2, h + 0.45, f"R${h:.1f}k", ha="center", va="bottom", fontsize=8.0, color=TEAL)

    ax1.set_xticks(x)
    ax1.set_xticklabels(months, fontsize=9.5)
    ax1.set_ylabel("R$ Thousands", fontsize=9.5, fontweight="bold")
    ax1.set_ylim(0, 27.5)
    ax1.set_title("Monthly Revenue Ramp (+43% Jun→Nov) vs. OpEx Break-Even", fontsize=10.5, fontweight="bold", color="#1E293B", pad=10)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="y", linestyle=":", alpha=0.5)
    ax1.legend(loc="upper left", frameon=False, fontsize=8.2)

    # Panel 2: 6-Month P&L Bridge (Accrual -> Counter Cash)
    net_billed = pnl["net_billed_accrual_brl"].sum() / 1000
    cmv = -pnl["total_cmv_brl"].sum() / 1000
    tax_mdr = -(pnl["net_billed_accrual_brl"].sum() - pnl["total_cmv_brl"].sum() - pnl["accrual_contribution_brl"].sum()) / 1000
    accrual_c = pnl["accrual_contribution_brl"].sum() / 1000
    cash_gap = -(pnl["cash_to_accrual_gap_brl"].sum()) / 1000
    cash_c = pnl["counter_cash_contribution_brl"].sum() / 1000

    labels = ["Net Billed\n(Accrual)", "Prod. Cost\n(CMV 35.3%)", "Tax (6%) &\nMDR Fees", "Operating\nContrib.", "ON HOLD &\nStaff Tabs", "Counter Cash\nContrib."]
    values = [net_billed, cmv, tax_mdr, accrual_c, cash_gap, cash_c]
    bottoms = [0, net_billed + cmv, net_billed + cmv + tax_mdr, 0, accrual_c + cash_gap, 0]
    heights = [net_billed, -cmv, -tax_mdr, accrual_c, -cash_gap, cash_c]
    colors = [NAVY, CORAL, AMBER, TEAL, "#7C3AED", "#0D9488"]

    bx = np.arange(len(labels))
    bars = ax2.bar(bx, heights, bottom=bottoms, width=0.56, color=colors, edgecolor="white", linewidth=0.8)
    for i, (val, bot, h) in enumerate(zip(values, bottoms, heights)):
        y_pos = bot + h + 2.2
        txt = f"R${val:.1f}k" if val >= 0 else f"-R${abs(val):.1f}k"
        ax2.text(i, y_pos, txt, ha="center", va="bottom", fontsize=8.3, fontweight="bold", color=colors[i])

    ax2.set_xticks(bx)
    ax2.set_xticklabels(labels, fontsize=8.3)
    ax2.set_ylim(0, 136)
    ax2.set_title("6-Month Accrual vs. Counter Cash Waterfall (R$ 4.3k Non-Cash Gap)", fontsize=10.5, fontweight="bold", color="#1E293B", pad=10)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(axis="y", linestyle=":", alpha=0.5)

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    plt.savefig(CHART_DIR / "01_monthly_pnl_cash_bridge.png", dpi=220)
    plt.close()


def chart_02_menu_engineering():
    me = pd.read_csv(SQL_RES / "03_menu_engineering_matrix.csv")
    kf = me[me["menu_group"] == "Kitchen & Food"].copy()

    pop_thresh = 0.70 * kf["units_sold"].mean()
    margin_thresh = kf["total_contrib_brl"].sum() / kf["units_sold"].sum()

    fig, ax = plt.subplots(figsize=(11.5, 6.8))
    fig.suptitle(
        "Kitchen & Food Menu Engineering Matrix (Kasavana & Smith) — Cost-Leakage Audit",
        fontsize=13.5, fontweight="bold", color=NAVY, y=0.97
    )
    ax.set_title(
        "Repricing just the Top 8 high-CMV SKUs (<=20% lift, -5% elasticity) adds +R$ 6.7k annualized contribution",
        fontsize=10.0, color=SLATE, pad=10
    )

    # Color by CMV severity
    def cmv_color(c):
        if c > 45:
            return CORAL
        if c > 35:
            return AMBER
        return TEAL

    colors = [cmv_color(c) for c in kf["cmv_pct"]]
    sizes = np.clip(kf["total_contrib_brl"] * 0.22, 45, 520)

    ax.scatter(
        kf["units_sold"], kf["unit_contrib_brl"],
        s=sizes, c=colors, alpha=0.82, edgecolors="#0F172A", linewidths=0.7, zorder=3
    )

    # Benchmark quadrant lines
    ax.axvline(pop_thresh, color=NAVY, linestyle="--", linewidth=1.2, alpha=0.7)
    ax.axhline(margin_thresh, color=NAVY, linestyle="--", linewidth=1.2, alpha=0.7)

    # Quadrant labels
    xmax = kf["units_sold"].max() * 1.18
    ymax = kf["unit_contrib_brl"].max() * 1.24
    ax.set_xlim(0, xmax)
    ax.set_ylim(0, ymax)

    ax.text(xmax * 0.98, ymax * 0.96, "STARS\nHigh Volume • High Margin\n(Protect & Promote)", ha="right", va="top", fontsize=8.6, fontweight="bold", color=TEAL, bbox=dict(boxstyle="round,pad=0.35", facecolor="#F0FDFA", edgecolor=TEAL, alpha=0.92))
    ax.text(xmax * 0.98, 1.0, "PLOWHORSES\nHigh Volume • Low Margin\n(Reprice or Re-engineer BOM)", ha="right", va="bottom", fontsize=8.6, fontweight="bold", color=CORAL, bbox=dict(boxstyle="round,pad=0.35", facecolor="#FEF2F2", edgecolor=CORAL, alpha=0.92))
    ax.text(2.5, ymax * 0.96, "PUZZLES\nLow Vol • High Margin", ha="left", va="top", fontsize=8.4, fontweight="bold", color=NAVY, bbox=dict(boxstyle="round,pad=0.3", facecolor="#EFF6FF", edgecolor=NAVY, alpha=0.92))
    ax.text(2.5, 1.0, "DOGS\nLow Vol • Low Margin", ha="left", va="bottom", fontsize=8.4, fontweight="bold", color=SLATE, bbox=dict(boxstyle="round,pad=0.3", facecolor="#F8FAFC", edgecolor=SLATE, alpha=0.92))

    # Selective non-overlapping annotations for the most telling SKUs
    annotate_targets = {
        "Escondidinho de costela": (-135, 16),
        "Pão de queijo da mata (cogumelos e Brie)": (-12, -22),
        "Pão de queijo recheado (costela e gorgonzola)": (16, 12),
        "Ovos mexidos": (-18, -22),
        "Misto da casa": (12, 10),
        "Toast Parma": (14, 10),
        "Brunch completo": (14, -14),
        "Risoto Mignon": (14, 2),
        "Bife ancho em tiras": (14, -16),
        "Salada Rubi": (14, 6),
        "Torta de frango com requeijão": (-95, -26),
        "Pão de queijo (5 unidades)": (12, -4),
    }

    for _, row in kf.iterrows():
        name = row["product_name"]
        if name in annotate_targets:
            dx, dy = annotate_targets[name]
            short = name.split(" (")[0]
            lbl = f"{short} ({row['cmv_pct']:.0f}% CMV)"
            ax.annotate(
                lbl,
                xy=(row["units_sold"], row["unit_contrib_brl"]),
                xytext=(dx, dy),
                textcoords="offset points",
                fontsize=7.8,
                fontweight="bold" if row["cmv_pct"] > 45 else "normal",
                color="#7F1D1D" if row["cmv_pct"] > 45 else "#1E293B",
                arrowprops=dict(arrowstyle="-", color="#64748B", lw=0.7),
                zorder=5
            )

    # Custom legend for CMV colors
    from matplotlib.lines import Line2D
    handles = [
        Line2D([0], [0], marker="o", color="w", label="On Target (<=35% CMV)", markerfacecolor=TEAL, markersize=9),
        Line2D([0], [0], marker="o", color="w", label="Alert (35%–45% CMV)", markerfacecolor=AMBER, markersize=9),
        Line2D([0], [0], marker="o", color="w", label="Critical (>45% CMV)", markerfacecolor=CORAL, markersize=9),
    ]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.48, 0.99), ncol=3, frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.5)

    ax.set_xlabel(f"6-Month Units Sold  (Popularity Benchmark = {pop_thresh:.0f} units)", fontsize=9.8, fontweight="bold")
    ax.set_ylabel(f"Unit Contribution Margin (BRL)  —  Weighted Avg = BRL {margin_thresh:.2f}", fontsize=9.8, fontweight="bold")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, linestyle=":", alpha=0.45)

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    plt.savefig(CHART_DIR / "02_menu_engineering_matrix.png", dpi=220)
    plt.close()


def chart_03_payment_mdr_drag():
    pm = pd.read_csv(SQL_RES / "04_payment_mdr_and_receivables_aging_part1.csv")
    # Order logically for counter methods
    order = ["Pix", "Credit Card", "Debit Card", "Meal Voucher (VR/VA)", "Cash", "STAFF PAYROLL", "ON HOLD"]
    pm["ord"] = pm["payment_method"].apply(lambda v: order.index(v) if v in order else 99)
    pm = pm.sort_values("ord")

    fig, ax = plt.subplots(figsize=(11, 5.4))
    fig.suptitle(
        "Payment Settlement Mix vs. MDR Processing Fee Burden (Jun–Nov 2026)",
        fontsize=13.2, fontweight="bold", color=NAVY, y=0.97
    )
    ax.set_title(
        "Meal Vouchers (6% MDR) drive 41.3% of all payment fees from just 14.7% of sales • Shifting 25% of Credit+VR to Pix saves ~R$ 1.2k/yr",
        fontsize=9.6, color=SLATE, pad=10
    )

    x = np.arange(len(pm))
    w = 0.36
    b1 = ax.bar(x - w/2, pm["sales_share_pct"], width=w, color=NAVY, label="Share of Net Sales (%)")
    b2 = ax.bar(x + w/2, pm["share_of_total_mdr_pct"], width=w, color=CORAL, label="Share of Total MDR Fees Paid (%)")

    for bar, val in zip(b1, pm["sales_share_pct"]):
        ax.text(bar.get_x() + bar.get_width()/2, val + 0.9, f"{val:.1f}%", ha="center", va="bottom", fontsize=8.3, fontweight="bold", color=NAVY)
    for bar, val, fee in zip(b2, pm["share_of_total_mdr_pct"], pm["total_mdr_paid_brl"]):
        if val > 0:
            ax.text(bar.get_x() + bar.get_width()/2, val + 0.9, f"{val:.1f}%\n(R${fee:,.0f})", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color=CORAL)
        else:
            ax.text(bar.get_x() + bar.get_width()/2, 0.8, "0%", ha="center", va="bottom", fontsize=8.0, color=SLATE)

    xlabels = [f"{r['payment_method']}\n({r['mdr_rate_pct']:.1f}% MDR)" for _, r in pm.iterrows()]
    ax.set_xticks(x)
    ax.set_xticklabels(xlabels, fontsize=8.5)
    ax.set_ylabel("Share (%)", fontsize=9.8, fontweight="bold")
    ax.set_ylim(0, 56)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", linestyle=":", alpha=0.45)
    ax.legend(loc="upper right", frameon=False, fontsize=9.2)

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    plt.savefig(CHART_DIR / "03_payment_mdr_drag.png", dpi=220)
    plt.close()


def chart_04_weekday_efficiency():
    wd = pd.read_csv(SQL_RES / "05_weekday_mix_and_basket_analytics_part1.csv")

    fig, ax1 = plt.subplots(figsize=(10.5, 5.2))
    fig.suptitle(
        "Operating-Hour Productivity by Day of Week (Closed Mondays)",
        fontsize=13.2, fontweight="bold", color=NAVY, y=0.97
    )
    ax1.set_title(
        "Saturday (7h) & Sunday (4h) generate 3.7x–3.8x Tuesday's hourly revenue — strong case for a 2-hour Sunday brunch extension",
        fontsize=9.5, color=SLATE, pad=10
    )

    x = np.arange(len(wd))
    w = 0.36
    b1 = ax1.bar(x - w/2, wd["rev_per_open_hour_brl"], width=w, color=NAVY, label="Net Sales / Open Hour (R$)")
    b2 = ax1.bar(x + w/2, wd["contrib_per_open_hour_brl"], width=w, color=TEAL, label="Operating Contribution / Open Hour (R$)")

    for bar in b1:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width()/2, h + 3.5, f"R${h:.0f}/h", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=NAVY)
    for bar in b2:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width()/2, h + 3.5, f"R${h:.0f}/h", ha="center", va="bottom", fontsize=8.2, color=TEAL)

    xlabels = [f"{r['day_name']}\n({int(r['hrs_per_day'])}h open | Avg R${r['avg_ticket_brl']:.0f})" for _, r in wd.iterrows()]
    ax1.set_xticks(x)
    ax1.set_xticklabels(xlabels, fontsize=8.4)
    ax1.set_ylabel("R$ per Operating Hour", fontsize=9.8, fontweight="bold")
    ax1.set_ylim(0, 215)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="y", linestyle=":", alpha=0.45)
    ax1.legend(loc="upper left", frameon=False, fontsize=9.2)

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    plt.savefig(CHART_DIR / "04_weekday_hourly_efficiency.png", dpi=220)
    plt.close()


if __name__ == "__main__":
    chart_01_pnl_and_waterfall()
    chart_02_menu_engineering()
    chart_03_payment_mdr_drag()
    chart_04_weekday_efficiency()
    print("Generated 4 executive charts in:", CHART_DIR)
