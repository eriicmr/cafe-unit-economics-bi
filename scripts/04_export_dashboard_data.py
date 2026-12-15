"""
Export compact, pre-validated JSON payload (`docs/data.js`) from the Star Schema CSVs
and SQL results so the static GitHub Pages BI dashboard supports instant client-side
cross-filtering with zero server latency or CORS issues.
"""

import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SQL_RES = ROOT / "outputs" / "sql_results"
DOCS_DIR = ROOT / "docs"
DOCS_DIR.mkdir(parents=True, exist_ok=True)


def menu_group_for(cat):
    if cat in (
        "Pratos Principais",
        "Saladas e Entradas",
        "Sanduíches e Toasts",
        "Nosso Café",
        "Tortas",
        "Sobremesas",
        "Adicionais — Café",
    ):
        return "Kitchen & Food"
    if cat in ("Cafés e Chás", "Métodos", "Bebidas", "Adicionais — Bebidas"):
        return "Coffee & Non-Alcoholic"
    return "Bar & Retail"


def main():
    fact = pd.read_csv(DATA_DIR / "fact_sales.csv")
    dim_date = pd.read_csv(DATA_DIR / "dim_date.csv")
    dim_menu = pd.read_csv(DATA_DIR / "dim_menu.csv")
    dim_pm = pd.read_csv(DATA_DIR / "dim_payment_methods.csv")

    dim_menu["menu_group"] = dim_menu["category"].apply(menu_group_for)

    df = (
        fact.merge(dim_date[["date_key", "year_month", "day_of_week_num", "day_name"]], left_on="sale_date", right_on="date_key")
        .merge(dim_menu[["sku", "product_name", "category", "menu_group", "cost_source"]], on="sku")
        .merge(dim_pm[["payment_method_id", "payment_method", "mdr_rate", "is_counter_cash"]], on="payment_method_id")
    )

    # Compact fact cubes for instant cross-filtering across Month x Menu Group x Payment Method x SKU
    # Grain: (year_month, dow, sku, pm_id)
    cube = (
        df.groupby(["year_month", "day_of_week_num", "sku", "payment_method_id"], as_index=False)
        .agg(
            qty=("qty", "sum"),
            gross=("gross_sales_brl", "sum"),
            disc=("applied_discount_brl", "sum"),
            net=("net_sales_brl", "sum"),
            svc=("service_fee_brl", "sum"),
            mdr=("payment_fee_brl", "sum"),
            tax=("est_tax_brl", "sum"),
            cash_pre=("net_cash_pre_cmv_brl", "sum"),
            cmv=("total_cmv_brl", "sum"),
            contrib=("operating_contribution_brl", "sum"),
        )
    )

    # Exact distinct order lookup per (year_month, day_of_week_num, payment_method_id, menu_group_mask)
    # To keep ticket counts exact under any filter combination, store compact order records: [year_month, dow, pm_id, groups_bitmask]
    # bitmask: 1=Kitchen & Food, 2=Coffee & Non-Alcoholic, 4=Bar & Retail
    grp_bit = {"Kitchen & Food": 1, "Coffee & Non-Alcoholic": 2, "Bar & Retail": 4}
    df["gbit"] = df["menu_group"].map(grp_bit)
    orders_df = (
        df.groupby(["order_id", "year_month", "day_of_week_num", "payment_method_id"], as_index=False)["gbit"]
        .apply(lambda s: int(s.unique().sum()))
    )
    order_counts = (
        orders_df.groupby(["year_month", "day_of_week_num", "payment_method_id", "gbit"], as_index=False)["order_id"]
        .count()
        .rename(columns={"order_id": "n_orders"})
    )

    # Open days count by (year_month, day_of_week_num)
    open_days = (
        dim_date[dim_date["is_open_day"] == 1]
        .groupby(["year_month", "day_of_week_num"], as_index=False)["date_key"]
        .count()
        .rename(columns={"date_key": "open_days"})
    )

    # Compact array representation for small payload size
    months = sorted(df["year_month"].unique().tolist())
    month_idx = {m: i for i, m in enumerate(months)}

    skus = dim_menu.to_dict("records")
    sku_idx = {r["sku"]: i for i, r in enumerate(skus)}

    pms = dim_pm.to_dict("records")
    pm_idx = {int(r["payment_method_id"]): i for i, r in enumerate(pms)}

    cube_rows = [
        [
            month_idx[r.year_month],
            int(r.day_of_week_num),
            sku_idx[r.sku],
            pm_idx[int(r.payment_method_id)],
            int(r.qty),
            round(float(r.gross), 2),
            round(float(r.disc), 2),
            round(float(r.net), 2),
            round(float(r.svc), 2),
            round(float(r.mdr), 2),
            round(float(r.tax), 2),
            round(float(r.cash_pre), 2),
            round(float(r.cmv), 2),
            round(float(r.contrib), 2),
        ]
        for r in cube.itertuples(index=False)
    ]

    order_rows = [
        [
            month_idx[r.year_month],
            int(r.day_of_week_num),
            pm_idx[int(r.payment_method_id)],
            int(r.gbit),
            int(r.n_orders),
        ]
        for r in order_counts.itertuples(index=False)
    ]

    open_day_rows = [
        [month_idx[r.year_month], int(r.day_of_week_num), int(r.open_days)]
        for r in open_days.itertuples(index=False)
    ]

    ar_aging = pd.read_csv(SQL_RES / "04_payment_mdr_and_receivables_aging_part2.csv").to_dict("records")
    basket_pairs = pd.read_csv(SQL_RES / "05_weekday_mix_and_basket_analytics_part2.csv").to_dict("records")
    bom_audit = pd.read_csv(SQL_RES / "01_bom_recipe_costing.csv").to_dict("records")

    payload = {
        "meta": {
            "brand": "Café Vereda • Bistrô",
            "period": "Jun – Nov 2026 (156 Open Days • Closed Mondays)",
            "monthlyFixedOpex": 10500.0,
            "cmvTargetPct": 35.0,
            "taxRate": 0.06,
            "openHoursByDow": {"2": 10, "3": 10, "4": 10, "5": 10, "6": 7, "7": 4},
            "dayNames": {"2": "Tuesday", "3": "Wednesday", "4": "Thursday", "5": "Friday", "6": "Saturday", "7": "Sunday"},
        },
        "months": months,
        "monthLabels": ["Jun 2026", "Jul 2026", "Aug 2026", "Sep 2026", "Oct 2026", "Nov 2026"],
        "menu": [
            {
                "sku": r["sku"],
                "name": r["product_name"],
                "cat": r["category"],
                "grp": r["menu_group"],
                "src": r["cost_source"],
                "price": round(float(r["unit_price_brl"]), 2),
                "cost": round(float(r["unit_cost_brl"]), 2),
                "cmvPct": round(float(r["cmv_pct"]) * 100.0, 1),
            }
            for r in skus
        ],
        "paymentMethods": [
            {
                "id": int(r["payment_method_id"]),
                "name": r["payment_method"],
                "mdr": round(float(r["mdr_rate"]), 4),
                "isCash": int(r["is_counter_cash"]),
                "type": r["settlement_type"],
            }
            for r in pms
        ],
        "cube": cube_rows,
        "orders": order_rows,
        "openDays": open_day_rows,
        "arAging": ar_aging,
        "basketPairs": basket_pairs,
        "bomAudit": bom_audit,
    }

    js_path = DOCS_DIR / "data.js"
    js_content = "window.CAFE_DATA = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"
    js_path.write_text(js_content, encoding="utf-8")
    print(f"Exported {js_path} ({js_path.stat().st_size / 1024:.1f} KB | cube rows: {len(cube_rows):,} | order buckets: {len(order_rows):,})")


if __name__ == "__main__":
    main()
