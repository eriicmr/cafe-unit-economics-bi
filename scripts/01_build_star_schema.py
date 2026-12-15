"""
Café Vereda • Bistrô — Reproducible ETL, 3-Tier BOM Engine & 6-Month POS Simulation
------------------------------------------------------------------------------------
Reads master tables (Ingredients, Prep Bases, Prep Ingredients, Recipes, Menu Catalog,
Settings) from the sanitized Excel workbook, validates 3-tier Bill-of-Materials costing,
generates 6 months of realistic anonymized POS transactions (Jun–Nov 2026), populates the
latest month (Nov 2026) back into the Excel Sales Log, exports an 8-table Star Schema
to `data/`, and builds a queryable SQLite warehouse (`data/cafe_vereda.db`).

Disclosure: Schema and menu structure are based on a real specialty café launch;
brand/entity names, supplier prices, and 6-month transactions are anonymized/simulated
for portfolio demonstration (deterministic seed = 42).
"""

import datetime
import os
import random
import sqlite3
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

SEED = 42
random.seed(SEED)
np.random.seed(SEED)

ROOT = Path(__file__).resolve().parent.parent
EXCEL_PATH = ROOT / "excel" / "Cafe_Vereda_Sales_Financials_Portfolio.xlsx"
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "cafe_vereda.db"
DATA_DIR.mkdir(parents=True, exist_ok=True)

START_DATE = datetime.date(2026, 6, 1)
END_DATE = datetime.date(2026, 11, 30)

GALLERY_PARTNERS = [
    "Gallery Partner A (Travel Agency)",
    "Gallery Partner B (Aesthetics Studio)",
    "Gallery Partner C (Design Studio)",
    "Gallery Partner D (Wellness Clinic)",
]
STAFF_MEMBERS = ["Ana Silva", "Bruno Costa", "Carla Mendes", "Diego Rocha"]


def extract_master_tables(wb):
    """Extract normalized master tables and verify exact 3-tier BOM costing."""
    # 1. Settings
    ws_set = wb["Settings"]
    payment_rows = []
    for idx, r in enumerate(range(6, 13), start=1):
        pm = ws_set.cell(r, 1).value
        mdr = float(ws_set.cell(r, 2).value or 0.0)
        is_cash = 0 if pm in ("ON HOLD", "STAFF PAYROLL") else 1
        if pm in ("Pix", "Cash"):
            stype = "Instant"
        elif pm == "ON HOLD":
            stype = "Receivable"
        elif pm == "STAFF PAYROLL":
            stype = "Payroll Deduction"
        else:
            stype = "Card/Voucher"
        payment_rows.append(
            {
                "payment_method_id": idx,
                "payment_method": pm,
                "mdr_rate": round(mdr, 4),
                "is_counter_cash": is_cash,
                "settlement_type": stype,
            }
        )
    dim_payment_methods = pd.DataFrame(payment_rows)

    params = {
        "tax_rate": float(ws_set["B14"].value or 0.06),
        "service_fee_rate": float(ws_set["B15"].value or 0.10),
        "cmv_alert_threshold": float(ws_set["B16"].value or 0.35),
        "gallery_discount_rate": float(ws_set["B17"].value or 0.10),
        "staff_discount_rate": float(ws_set["B18"].value or 0.10),
        "monthly_fixed_opex_brl": float(ws_set["B21"].value or 24000.0),
    }

    # 2. Ingredients
    ws_ing = wb["Ingredients"]
    ing_rows = []
    ing_lookup_by_name = {}
    for r in range(6, ws_ing.max_row + 1):
        iid = ws_ing.cell(r, 1).value
        iname = ws_ing.cell(r, 2).value
        iunit = ws_ing.cell(r, 3).value
        iprice = ws_ing.cell(r, 4).value
        if not iname:
            continue
        iprice = round(float(iprice or 0.0), 4)
        ing_rows.append(
            {
                "ingredient_id": iid,
                "ingredient_name": iname,
                "price_unit": iunit,
                "purchase_price_brl": iprice,
            }
        )
        ing_lookup_by_name[iname] = (iid, iprice)
    dim_ingredients = pd.DataFrame(ing_rows)

    # 3. Prep Bases & Prep Ingredients
    ws_pb = wb["Prep Bases"]
    pb_yields = {}
    pb_code_by_name = {}
    for r in range(6, ws_pb.max_row + 1):
        code = ws_pb.cell(r, 1).value
        name = ws_pb.cell(r, 2).value
        yld = ws_pb.cell(r, 3).value
        if not name:
            continue
        pb_yields[name] = float(yld)
        pb_code_by_name[name] = code

    ws_pi = wb["Prep Ingredients"]
    pi_rows = []
    pb_batch_costs = {}
    for r in range(6, ws_pi.max_row + 1):
        pb_name = ws_pi.cell(r, 1).value
        ing_name = ws_pi.cell(r, 2).value
        qty = ws_pi.cell(r, 3).value
        unit = ws_pi.cell(r, 4).value
        if not pb_name or not ing_name:
            continue
        iid, unit_price = ing_lookup_by_name[ing_name]
        qty_f = float(qty)
        line_cost = (qty_f / 1000.0 * unit_price) if unit in ("g", "ml") else (qty_f * unit_price)
        pb_code = pb_code_by_name[pb_name]
        pb_batch_costs[pb_name] = pb_batch_costs.get(pb_name, 0.0) + line_cost
        pi_rows.append(
            {
                "prep_base_code": pb_code,
                "ingredient_id": iid,
                "qty": qty_f,
                "unit": unit,
                "line_cost_brl": round(line_cost, 4),
            }
        )
    bridge_prep_ingredients = pd.DataFrame(pi_rows)

    pb_rows = []
    pb_cost_per_kg = {}
    for name, code in pb_code_by_name.items():
        bc = pb_batch_costs.get(name, 0.0)
        yld = pb_yields[name]
        cpk = bc / (yld / 1000.0)
        pb_cost_per_kg[name] = cpk
        pb_rows.append(
            {
                "prep_base_code": code,
                "prep_base_name": name,
                "cooked_yield_g_ml": yld,
                "batch_cost_brl": round(bc, 4),
                "cost_per_kg_l_brl": round(cpk, 4),
            }
        )
    dim_prep_bases = pd.DataFrame(pb_rows)

    # 4. Menu Catalog (pre-recipe pass for SKU lookup)
    ws_menu = wb["Menu Catalog"]
    menu_meta = {}
    for r in range(5, ws_menu.max_row + 1):
        sku = ws_menu.cell(r, 1).value
        name = ws_menu.cell(r, 2).value
        if not name:
            continue
        menu_meta[name] = {
            "sku": sku,
            "product_name": name,
            "category": ws_menu.cell(r, 3).value,
            "unit_price_brl": round(float(ws_menu.cell(r, 4).value), 2),
            "batch_yield": float(ws_menu.cell(r, 6).value or 1.0),
            "direct_cost_brl": float(ws_menu.cell(r, 8).value or 0.0),
            "discount_eligible": 1 if ws_menu.cell(r, 13).value == "Yes" else 0,
        }

    # 5. Recipes
    ws_rec = wb["Recipes"]
    rec_rows = []
    recipe_batch_cost = {}
    for r in range(6, ws_rec.max_row + 1):
        prod = ws_rec.cell(r, 1).value
        stype = ws_rec.cell(r, 2).value
        comp = ws_rec.cell(r, 3).value
        qty = ws_rec.cell(r, 4).value
        unit = ws_rec.cell(r, 5).value
        if not prod or not comp:
            continue
        qty_f = float(qty)
        if stype == "Prep Base":
            comp_id = pb_code_by_name[comp]
            unit_p = pb_cost_per_kg[comp]
        else:
            comp_id, unit_p = ing_lookup_by_name[comp]
        lc = (qty_f / 1000.0 * unit_p) if unit in ("g", "ml") else (qty_f * unit_p)
        recipe_batch_cost[prod] = recipe_batch_cost.get(prod, 0.0) + lc
        rec_rows.append(
            {
                "sku": menu_meta[prod]["sku"],
                "source_type": stype,
                "component_id": comp_id,
                "component_name": comp,
                "batch_qty": qty_f,
                "unit": unit,
                "line_batch_cost_brl": round(lc, 4),
            }
        )
    bridge_recipes = pd.DataFrame(rec_rows)

    # 6. Final dim_menu with verified active cost & CMV%
    menu_rows = []
    for name, m in menu_meta.items():
        if name in recipe_batch_cost:
            ucost = recipe_batch_cost[name] / m["batch_yield"]
            csource = "Recipe"
        else:
            ucost = m["direct_cost_brl"]
            csource = "Direct"
        ucost = round(ucost, 4)
        umargin = round(m["unit_price_brl"] - ucost, 4)
        cmv_pct = round(ucost / m["unit_price_brl"], 4) if m["unit_price_brl"] > 0 else 0.0
        menu_rows.append(
            {
                "sku": m["sku"],
                "product_name": name,
                "category": m["category"],
                "unit_price_brl": m["unit_price_brl"],
                "batch_yield": m["batch_yield"],
                "cost_source": csource,
                "unit_cost_brl": ucost,
                "unit_margin_brl": umargin,
                "cmv_pct": cmv_pct,
                "discount_eligible": m["discount_eligible"],
            }
        )
    dim_menu = pd.DataFrame(menu_rows)

    return (
        dim_payment_methods,
        dim_ingredients,
        dim_prep_bases,
        bridge_prep_ingredients,
        bridge_recipes,
        dim_menu,
        params,
    )


def build_dim_date(start_date, end_date):
    rows = []
    cur = start_date
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    while cur <= end_date:
        dow = cur.isoweekday()
        rows.append(
            {
                "date_key": cur.isoformat(),
                "year": cur.year,
                "month_num": cur.month,
                "month_name": cur.strftime("%b"),
                "year_month": cur.strftime("%Y-%m"),
                "day_of_week_num": dow,
                "day_name": day_names[dow - 1],
                "is_weekend": 1 if dow in (6, 7) else 0,
                "is_open_day": 0 if dow == 1 else 1,  # Closed Mondays
            }
        )
        cur += datetime.timedelta(days=1)
    return pd.DataFrame(rows)


def simulate_sales(dim_date, dim_menu, dim_payment_methods, params):
    """
    Simulate 6 months of realistic specialty café & bistrô orders (Jun–Nov 2026)
    reflecting real Brazilian hospitality dynamics:
    - Closed Mondays
    - Post-launch monthly growth ramp (+28% Jun -> Nov)
    - Day-of-week basket shifts (weekday lunches/VR, Sat brunch/cocktails, Sun café)
    - Realistic Plowhorse popularity (e.g., Escondidinho de costela, Pão de queijo recheado, Brunch)
    - Aging ON HOLD gallery partner tabs & month-end STAFF PAYROLL settlements
    """
    pm_map = dim_payment_methods.set_index("payment_method").to_dict("index")
    menu_by_cat = {cat: grp.to_dict("records") for cat, grp in dim_menu.groupby("category")}

    # Popularity weights within categories to create realistic Stars, Plowhorses, Puzzles, and Dogs
    POP_BOOST = {
        # High-volume Specialty Coffee Stars
        "Café espresso": 4.2,
        "Espresso duplo": 3.0,
        "Cappuccino italiano": 4.5,
        "Caramelo latte": 2.4,
        "V60 (250 ml)": 2.6,
        "Pão de queijo (5 unidades)": 4.8,
        "Pão na chapa": 2.8,
        # High-volume Kitchen Plowhorses (popular but high CMV >35%!)
        "Escondidinho de costela": 3.4,
        "Pão de queijo da mata (cogumelos e Brie)": 2.8,
        "Pão de queijo recheado (costela e gorgonzola)": 3.2,
        "Ovos mexidos": 3.0,
        "Brunch completo": 3.0,
        "Misto da casa": 3.5,
        "Paulistano": 3.2,
        "Toast Parma": 2.6,
        "Bife ancho em tiras": 2.4,
        # Strong high-margin Stars & Puzzles
        "Risoto Mignon": 2.6,
        "Fettuccine com camarão": 2.1,
        "Frango à parmegiana": 2.8,
        "Torta de frango com requeijão": 2.9,
        "Torta de carne seca e cream cheese": 2.4,
        "Salada Rubi": 2.0,
        "Croissant com ovos mexidos": 2.5,
        "Torta de caramelo salgado": 2.6,
        "Cookie quente com sorvete": 2.4,
        "Aperol Spritz": 3.0,
        "Gin & Tônica": 2.8,
        "Espresso Tônica": 2.5,
        "Coca-Cola KS": 3.2,
        "Água": 3.0,
        "Água com gás": 2.8,
        "Sucos": 2.8,
        "Heineken long neck": 3.2,
        "Taça de vinho": 3.0,
        # Low-volume Dogs / Puzzles
        "Moedor Elétrico": 0.25,
        "Jarra c/ Filtro": 0.25,
        "Unique 150g (Raridades)": 0.30,
        "A mulher da capa preta 500ml": 0.35,
        "Saison à Trois 500ml": 0.35,
        "Porta 6 Vinho Verde D.O.C.": 0.40,
        "Le Rosé de Julie": 0.35,
        "Salada colorida": 0.50,
        "Virgin Spritz": 0.45,
        "Narã": 0.45,
    }

    def pick_item(category):
        items = menu_by_cat[category]
        weights = [POP_BOOST.get(it["product_name"], 1.0) for it in items]
        return random.choices(items, weights=weights, k=1)[0]

    # Monthly growth factor (Jun = 0.86 -> Nov = 1.12)
    month_ramp = {6: 0.86, 7: 0.92, 8: 0.97, 9: 1.02, 10: 1.07, 11: 1.12}
    # Base orders/day by weekday (2=Tue..7=Sun; 1=Mon closed)
    dow_base_orders = {2: 11, 3: 12, 4: 13, 5: 17, 6: 22, 7: 15}

    sales_rows = []
    sale_line_id = 1
    global_order_seq = 1

    for _, drow in dim_date.iterrows():
        if drow["is_open_day"] == 0:
            continue
        cur_date = datetime.date.fromisoformat(drow["date_key"])
        dow = int(drow["day_of_week_num"])
        mnum = int(drow["month_num"])

        lam = dow_base_orders[dow] * month_ramp[mnum]
        n_orders = max(5, int(np.random.poisson(lam)))

        for day_order_idx in range(1, n_orders + 1):
            order_id = f"ORD-{cur_date.strftime('%Y%m%d')}-{day_order_idx:03d}"

            # Choose order archetype based on day of week
            if dow == 7:  # Sunday 08:00-12:00 morning café & brunch
                archetype = random.choices(
                    ["morning_cafe", "brunch_table", "merch_coffee"],
                    weights=[0.50, 0.42, 0.08],
                )[0]
            elif dow == 6:  # Saturday 09:00-16:00 brunch + lunch + drinks
                archetype = random.choices(
                    ["morning_cafe", "brunch_table", "bistro_lunch", "afternoon_drinks", "merch_coffee"],
                    weights=[0.20, 0.30, 0.28, 0.16, 0.06],
                )[0]
            elif dow == 5:  # Friday
                archetype = random.choices(
                    ["morning_cafe", "bistro_lunch", "afternoon_drinks", "gallery_quick", "staff_meal"],
                    weights=[0.26, 0.42, 0.16, 0.11, 0.05],
                )[0]
            else:  # Tue-Thu
                archetype = random.choices(
                    ["morning_cafe", "bistro_lunch", "gallery_quick", "staff_meal", "merch_coffee"],
                    weights=[0.30, 0.46, 0.14, 0.06, 0.04],
                )[0]

            # Build basket items
            basket = []
            if archetype == "morning_cafe":
                basket.append(pick_item(random.choice(["Cafés e Chás", "Cafés e Chás", "Métodos"])))
                basket.append(pick_item(random.choice(["Nosso Café", "Nosso Café", "Sanduíches e Toasts"])))
                if random.random() < 0.30:
                    basket.append(pick_item(random.choice(["Adicionais — Café", "Sobremesas", "Bebidas"])))
            elif archetype == "brunch_table":
                basket.append(pick_item("Nosso Café"))
                basket.append(pick_item(random.choice(["Sanduíches e Toasts", "Nosso Café", "Tortas"])))
                basket.append(pick_item(random.choice(["Cafés e Chás", "Métodos", "Bebidas"])))
                if random.random() < 0.45:
                    basket.append(pick_item(random.choice(["Sobremesas", "Coquetéis", "Bebidas"])))
            elif archetype == "bistro_lunch":
                basket.append(pick_item(random.choice(["Pratos Principais", "Pratos Principais", "Saladas e Entradas", "Sanduíches e Toasts"])))
                basket.append(pick_item(random.choice(["Bebidas", "Bebidas", "Cafés e Chás", "Cervejas"])))
                if random.random() < 0.35:
                    basket.append(pick_item(random.choice(["Sobremesas", "Cafés e Chás", "Tortas"])))
            elif archetype == "afternoon_drinks":
                basket.append(pick_item(random.choice(["Coquetéis", "Cervejas", "Vinhos"])))
                basket.append(pick_item(random.choice(["Sanduíches e Toasts", "Tortas", "Pratos Principais"])))
                if random.random() < 0.40:
                    basket.append(pick_item(random.choice(["Coquetéis", "Cervejas", "Sobremesas"])))
            elif archetype == "gallery_quick":
                basket.append(pick_item(random.choice(["Cafés e Chás", "Métodos", "Bebidas"])))
                if random.random() < 0.70:
                    basket.append(pick_item(random.choice(["Nosso Café", "Sanduíches e Toasts", "Tortas"])))
            elif archetype == "staff_meal":
                basket.append(pick_item(random.choice(["Pratos Principais", "Sanduíches e Toasts", "Nosso Café", "Tortas"])))
                if random.random() < 0.50:
                    basket.append(pick_item(random.choice(["Cafés e Chás", "Bebidas"])))
            else:  # merch_coffee
                basket.append(pick_item("Presentes & Merch"))
                if random.random() < 0.70:
                    basket.append(pick_item(random.choice(["Cafés e Chás", "Métodos"])))

            # Determine payment method, account holder, discounts, service fee, and paid date
            gallery_flag = 0
            account_holder = ""
            paid_date_str = ""

            if archetype == "staff_meal":
                payment_method = "STAFF PAYROLL"
                account_holder = random.choice(STAFF_MEMBERS)
                service_flag = 0
                # Staff payroll settles on the 5th of the following month (Nov unsettled at Nov 30)
                if mnum < 11:
                    next_m = datetime.date(cur_date.year, mnum + 1, 5)
                    paid_date_str = next_m.isoformat()
            elif archetype == "gallery_quick" and random.random() < 0.48:
                payment_method = "ON HOLD"
                gallery_flag = 1
                account_holder = random.choices(GALLERY_PARTNERS, weights=[0.38, 0.26, 0.20, 0.16])[0]
                service_flag = 0
                # Simulate realistic receivables settlement + intentional aging arrears in Oct/Nov
                days_to_end = (END_DATE - cur_date).days
                if days_to_end > 45:
                    settle_days = random.randint(7, 28)
                    paid_date_str = (cur_date + datetime.timedelta(days=settle_days)).isoformat()
                elif days_to_end > 18:
                    # 45% of late-Oct / early-Nov partner tabs remain unpaid (working capital insight!)
                    if random.random() < 0.55:
                        settle_days = random.randint(6, min(17, days_to_end))
                        paid_date_str = (cur_date + datetime.timedelta(days=settle_days)).isoformat()
            else:
                if archetype == "gallery_quick":
                    gallery_flag = 1
                    account_holder = random.choice(GALLERY_PARTNERS)
                if archetype == "bistro_lunch" and dow in (2, 3, 4, 5):
                    payment_method = random.choices(
                        ["Pix", "Credit Card", "Debit Card", "Meal Voucher (VR/VA)", "Cash"],
                        weights=[0.27, 0.25, 0.15, 0.29, 0.04],
                    )[0]
                else:
                    payment_method = random.choices(
                        ["Pix", "Credit Card", "Debit Card", "Meal Voucher (VR/VA)", "Cash"],
                        weights=[0.38, 0.32, 0.18, 0.07, 0.05],
                    )[0]

                if archetype in ("bistro_lunch", "brunch_table", "afternoon_drinks"):
                    service_flag = 1 if random.random() < 0.58 else 0
                else:
                    service_flag = 1 if random.random() < 0.12 else 0

            pm_info = pm_map[payment_method]
            pm_id = int(pm_info["payment_method_id"])
            mdr_rate = float(pm_info["mdr_rate"])

            for item in basket:
                qty = 2 if (item["category"] in ("Cafés e Chás", "Bebidas", "Cervejas") and random.random() < 0.18) else 1
                unit_price = float(item["unit_price_brl"])
                unit_cost = float(item["unit_cost_brl"])
                disc_elig = int(item["discount_eligible"])

                gross = round(qty * unit_price, 2)
                if disc_elig == 0:
                    applied_disc = 0.0
                elif payment_method == "STAFF PAYROLL":
                    applied_disc = round(gross * params["staff_discount_rate"], 2)
                elif gallery_flag == 1:
                    applied_disc = round(gross * params["gallery_discount_rate"], 2)
                else:
                    applied_disc = 0.0

                net_sales = round(max(0.0, gross - applied_disc), 2)
                service_fee = round(net_sales * params["service_fee_rate"], 2) if service_flag == 1 else 0.0

                if payment_method in ("ON HOLD", "STAFF PAYROLL"):
                    payment_fee = 0.0
                else:
                    payment_fee = round((net_sales + service_fee) * mdr_rate, 2)

                est_tax = round(net_sales * params["tax_rate"], 2)
                net_cash_pre_cmv = 0.0 if payment_method in ("ON HOLD", "STAFF PAYROLL") else round(net_sales - payment_fee - est_tax, 2)
                total_cmv = round(qty * unit_cost, 2)
                operating_contribution = round(net_sales - payment_fee - est_tax - total_cmv, 2)

                if payment_method == "ON HOLD":
                    pstatus = "Pending"
                elif payment_method == "STAFF PAYROLL":
                    pstatus = "Payroll Deduct"
                else:
                    pstatus = "Collected"

                sales_rows.append(
                    {
                        "sale_line_id": sale_line_id,
                        "sale_date": cur_date.isoformat(),
                        "order_id": order_id,
                        "order_seq_month": global_order_seq,
                        "sku": item["sku"],
                        "product_name": item["product_name"],
                        "qty": qty,
                        "payment_method_id": pm_id,
                        "payment_method": payment_method,
                        "gallery_staff_flag": gallery_flag,
                        "account_holder": account_holder,
                        "service_fee_flag": service_flag,
                        "paid_date": paid_date_str,
                        "payment_status": pstatus,
                        "unit_price_brl": unit_price,
                        "gross_sales_brl": gross,
                        "applied_discount_brl": applied_disc,
                        "net_sales_brl": net_sales,
                        "service_fee_brl": service_fee,
                        "payment_fee_brl": payment_fee,
                        "est_tax_brl": est_tax,
                        "net_cash_pre_cmv_brl": net_cash_pre_cmv,
                        "unit_cost_brl": round(unit_cost, 4),
                        "total_cmv_brl": total_cmv,
                        "operating_contribution_brl": operating_contribution,
                    }
                )
                sale_line_id += 1
            global_order_seq += 1

    return pd.DataFrame(sales_rows)


def populate_excel_november(wb, fact_sales):
    """Write November 2026 simulated orders cleanly into Excel Sales Log (preserving all formulas)."""
    ws_sl = wb["Sales Log"]
    nov_df = fact_sales[fact_sales["sale_date"].str.startswith("2026-11")].copy()
    # Keep within Sales Log formula table bounds (rows 6..1005 -> max 1,000 lines)
    if len(nov_df) > 1000:
        nov_df = nov_df.iloc[:1000]

    # Map order_id to clean sequential integer order # for Nov
    order_nums = {oid: i + 1 for i, oid in enumerate(nov_df["order_id"].unique())}

    # Clear input cols first
    for r in range(6, 1006):
        for col in ["A", "B", "C", "D", "E", "F", "G", "T", "U", "V"]:
            ws_sl[f"{col}{r}"].value = None

    for idx, (_, row) in enumerate(nov_df.iterrows(), start=6):
        ws_sl[f"A{idx}"].value = datetime.date.fromisoformat(row["sale_date"])
        ws_sl[f"A{idx}"].number_format = "dd/mm/yyyy"
        ws_sl[f"B{idx}"].value = order_nums[row["order_id"]]
        ws_sl[f"C{idx}"].value = row["product_name"]
        ws_sl[f"D{idx}"].value = int(row["qty"])
        ws_sl[f"E{idx}"].value = row["payment_method"]
        ws_sl[f"F{idx}"].value = None
        ws_sl[f"G{idx}"].value = "Yes" if row["service_fee_flag"] == 1 else "No"
        ws_sl[f"T{idx}"].value = "Yes" if row["gallery_staff_flag"] == 1 else None
        ws_sl[f"U{idx}"].value = row["account_holder"] if row["account_holder"] else None
        if row["paid_date"]:
            ws_sl[f"V{idx}"].value = datetime.date.fromisoformat(row["paid_date"])
            ws_sl[f"V{idx}"].number_format = "dd/mm/yyyy"

    wb.save(EXCEL_PATH)
    return len(nov_df)


def load_sqlite(tables):
    """Build queryable SQLite database matching our Star Schema."""
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    for name, df in tables.items():
        df.to_sql(name, conn, if_exists="replace", index=False)

    # Create analytical indexes
    cur = conn.cursor()
    cur.execute("CREATE INDEX idx_fact_date ON fact_sales(sale_date)")
    cur.execute("CREATE INDEX idx_fact_sku ON fact_sales(sku)")
    cur.execute("CREATE INDEX idx_fact_pm ON fact_sales(payment_method_id)")
    cur.execute("CREATE INDEX idx_fact_order ON fact_sales(order_id)")
    conn.commit()
    conn.close()


def main():
    wb = openpyxl.load_workbook(EXCEL_PATH, data_only=False)
    (
        dim_payment_methods,
        dim_ingredients,
        dim_prep_bases,
        bridge_prep_ingredients,
        bridge_recipes,
        dim_menu,
        params,
    ) = extract_master_tables(wb)

    dim_date = build_dim_date(START_DATE, END_DATE)
    fact_sales_full = simulate_sales(dim_date, dim_menu, dim_payment_methods, params)

    # Populate Nov 2026 into Excel Sales Log
    nov_lines = populate_excel_november(wb, fact_sales_full)

    # Drop helper columns from clean fact_sales CSV/SQLite (normalized Star Schema!)
    fact_sales = fact_sales_full.drop(columns=["order_seq_month", "product_name", "payment_method"])

    tables = {
        "dim_date": dim_date,
        "dim_payment_methods": dim_payment_methods,
        "dim_ingredients": dim_ingredients,
        "dim_prep_bases": dim_prep_bases,
        "bridge_prep_ingredients": bridge_prep_ingredients,
        "bridge_recipes": bridge_recipes,
        "dim_menu": dim_menu,
        "fact_sales": fact_sales,
    }

    for tname, df in tables.items():
        df.to_csv(DATA_DIR / f"{tname}.csv", index=False)

    load_sqlite(tables)

    print("=== PIPELINE COMPLETE ===")
    print(f"Date range        : {START_DATE} to {END_DATE} ({dim_date['is_open_day'].sum()} open days)")
    print(f"Total orders      : {fact_sales['order_id'].nunique():,}")
    print(f"Total sale lines  : {len(fact_sales):,} (Nov 2026 loaded to Excel: {nov_lines:,} lines)")
    print(f"Gross Billed      : R$ {fact_sales['gross_sales_brl'].sum():,.2f}")
    print(f"Net Billed (Accr) : R$ {fact_sales['net_sales_brl'].sum():,.2f}")
    print(f"Total CMV         : R$ {fact_sales['total_cmv_brl'].sum():,.2f} ({fact_sales['total_cmv_brl'].sum()/fact_sales['net_sales_brl'].sum()*100:.1f}%)")
    print(f"Operating Contrib : R$ {fact_sales['operating_contribution_brl'].sum():,.2f} ({fact_sales['operating_contribution_brl'].sum()/fact_sales['net_sales_brl'].sum()*100:.1f}%)")
    print(f"Payment MDR Fees  : R$ {fact_sales['payment_fee_brl'].sum():,.2f}")
    print(f"SQLite DB saved   : {DB_PATH}")


if __name__ == "__main__":
    main()
