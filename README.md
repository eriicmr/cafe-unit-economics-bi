# Specialty Café Operations, 3-Tier BOM Costing & Unit-Economics BI System

**End-to-end commercial analytics & financial modeling case study (`Excel` → `Python ETL` → `SQL Star Schema` → `Interactive BI & Power BI DAX`) built for a Brazilian specialty café & bistrô launch.**

[![Live Interactive BI Dashboard](https://img.shields.io/badge/Launch%20Live%20BI%20Dashboard-162B4D?style=for-the-badge&logo=githubpages&logoColor=white)](https://eriicmr.github.io/cafe-unit-economics-bi/)

> **Live Dashboard:** **[eriicmr.github.io/cafe-unit-economics-bi](https://eriicmr.github.io/cafe-unit-economics-bi/)** — 3-tab interactive web dashboard with live Month/Menu-Group/Payment slicers, Accrual-to-Cash waterfall, partitioned Menu Engineering Matrix, What-If Repricing Simulator, and Pix MDR Savings Simulator (zero login required).
>
> **Transparency & Privacy Disclosure:** The operational schema, 115-SKU menu architecture, 3-tier recipe bill-of-materials logic, and Brazilian POS/receivables rules were originally designed for a real specialty café launch lacking POS analytics. To protect client confidentiality, the business name (*Café Vereda • Bistrô*), partner/staff identities, supplier purchase prices, and 6-month transactional dataset (Jun–Nov 2026) have been fully anonymized and deterministically simulated (`seed = 42`) for portfolio demonstration.

---

## Executive Summary (30-Second Read)

**Business Problem:** Independent cafés routinely price menus by intuition and track only daily register cash—hiding three silent profit leaks: (1) recipe-level food cost (CMV) creep above 35%, (2) payment-processor MDR fee drag on credit/meal vouchers, and (3) working-capital gaps between earned accrual revenue and cash collected at the counter.

**Solution Built:** Architected a 10-sheet relational financial tracker in **Excel**, extracted and validated its **3-tier Bill-of-Materials (BOM)** costing (`108` raw ingredients → `20` yield-adjusted prep bases → `29` full recipes + `86` direct-cost SKUs) in **Python & SQL**, modeled an **8-table Star Schema** across **2,277 orders (5,433 line items, R$ 117.9K net sales)**, and defined a full **Power BI DAX** semantic layer.

### Key Quantified Findings & Recommendations (~R$ 13.5K+ Annualized Profit Upside)

| Priority | Commercial Finding (Jun–Nov 2026) | Recommended Action | Est. Annualized Impact |
|---|---|---|---|
| **1. Menu Repricing & BOM Control** | Overall CMV reached **35.3%** (breaching the **35.0%** target). Partitioned Menu Engineering flagged high-volume Kitchen Plowhorses running **45%–60% CMV** (*Escondidinho de costela* 59.7%, *Pão de queijo da mata* 56.7%, *Pão de queijo recheado* 50.5%, *Ovos mexidos* 50.5%). | Reprice the **Top 8** underpriced kitchen SKUs (capped at ≤20% lift) or trim high-cost cheese/protein portions. Conservative model assumes **-5% volume elasticity** + tax/MDR. | **+R$ 6,663 / yr** *(Top 8 SKUs; +R$ 9,430 across all >35% CMV kitchen SKUs)* |
| **2. Weekend Operating-Hour Expansion** | **Sunday (4h: R$ 184/hr)** and **Saturday (7h: R$ 178/hr)** generate **3.7×–3.8×** Tuesday's hourly revenue (**R$ 48/hr**). | Pilot a **2-hour Sunday extension (08:00–14:00)** to capture brunch/lunch overflow while keeping Tue–Wed staffing lean. | **+R$ 5,730 / yr** *(assuming 60% of current Sunday hourly contribution)* |
| **3. Payment Mix & MDR Optimization** | **Meal Vouchers (VR/VA, 6.0% MDR)** generate **41.3% of all MDR fees (R$ 1,086)** from just **14.7% of sales**—plus **R$ 111** in hidden MDR paid purely on 10% pass-through service fees. | Incentivize **Pix (0% MDR)** at checkout (table QR prompts / coffee loyalty stamp on Pix) to shift 25% of Credit & VR volume. | **+R$ 1,157 / yr** |
| **4. Working-Capital Governance** | **R$ 4,326** (6.5% of 6-month contribution) sat outside daily register cash in `ON HOLD` gallery partner tabs & `STAFF PAYROLL`, with **R$ 369** unpaid at Nov 30 (oldest tab **41 days past due**). | Enforce a 15-day Pix auto-settlement cycle for gallery partner tabs and reconcile `STAFF PAYROLL` strictly on payday. | Eliminates AR aging & stabilizes cash flow |

---

## Visual Analytics Highlights

### 1. Financial Ramp & Accrual-to-Counter-Cash Bridge
Revenue grew **+43%** from June (**R$ 15.1K**) to November (**R$ 21.7K**, peaking at **R$ 22.3K** in October), pushing November operating contribution (**R$ 12.4K**) to **118% coverage** of the R$ 10.5K monthly fixed-cost benchmark—while isolating the **R$ 4.3K** non-cash gap held in open receivables and staff payroll meals.

![Monthly P&L and Accrual-to-Cash Waterfall](outputs/charts/01_monthly_pnl_cash_bridge.png)

### 2. Kitchen & Food Menu Engineering Matrix (Kasavana & Smith)
To avoid distorting margin benchmarks by comparing R$ 8 espressos against R$ 57 main dishes, the SQL window functions (`AVG() OVER (PARTITION BY menu_group)`) partition the menu into **Kitchen & Food**, **Coffee & Non-Alcoholic**, and **Bar & Retail**. Specialty Coffee leads profitability (**17.6%–20.0% CMV**, *Caramelo latte*, *Cappuccino italiano*, *V60 250ml*), subsidizing critical kitchen Plowhorses exceeding **45%–60% CMV**.

![Kitchen & Food Menu Engineering Matrix](outputs/charts/02_menu_engineering_matrix.png)

### 3. Payment Settlement Mix vs. MDR Processing Fee Burden
Combined, **Credit Card (46.6%)** and **Meal Vouchers (41.3%)** represent **87.9%** of all merchant processing fees (**R$ 2,314 / R$ 2,632**), while **Pix** handles **31.2%** of net sales at **0% MDR**.

![Payment Settlement Mix vs MDR Fee Burden](outputs/charts/03_payment_mdr_drag.png)

### 4. Operating-Hour Productivity (Closed Mondays) & Market-Basket Upsells
Hourly revenue density peaks sharply on **Saturday (R$ 178/h)** and **Sunday (R$ 184/h)**, and self-join market-basket SQL (`sql/05_weekday_mix_and_basket_analytics.sql`) identifies the top natural combo pairings—led by *Pão de queijo + V60 (250 ml)* (27 co-orders, R$ 18.60 combined margin) and *Misto da casa + Caramelo latte* (15 co-orders, R$ 30.26 combined margin).

![Operating-Hour Productivity by Day of Week](outputs/charts/04_weekday_hourly_efficiency.png)

---

## Data Architecture (Star Schema + 3-Tier BOM)

```mermaid
erDiagram
    dim_date ||--o{ fact_sales : "date_key = sale_date"
    dim_menu ||--o{ fact_sales : "sku"
    dim_payment_methods ||--o{ fact_sales : "payment_method_id"
    dim_menu ||--o{ bridge_recipes : "sku"
    dim_prep_bases ||--o{ bridge_prep_ingredients : "prep_base_code"
    dim_ingredients ||--o{ bridge_prep_ingredients : "ingredient_id"
    dim_ingredients ||--o{ bridge_recipes : "raw ingredient"
    dim_prep_bases ||--o{ bridge_recipes : "prep base"

    fact_sales {
        int sale_line_id PK
        date sale_date FK
        string order_id
        string sku FK
        int payment_method_id FK
        int qty
        float net_sales_brl
        float payment_fee_brl
        float est_tax_brl
        float total_cmv_brl
        float operating_contribution_brl
    }
    dim_menu {
        string sku PK
        string product_name
        string category
        float unit_price_brl
        string cost_source
        float unit_cost_brl
        float cmv_pct
    }
    dim_payment_methods {
        int payment_method_id PK
        string payment_method
        float mdr_rate
        int is_counter_cash
    }
    dim_date {
        date date_key PK
        string year_month
        string day_name
        int is_open_day
    }
```

---

## Repository Structure

```text
cafe-unit-economics-bi/
├── excel/
│   └── Cafe_Vereda_Sales_Financials_Portfolio.xlsx   # 10-sheet sanitized Excel model (Nov 2026 live demo)
├── data/
│   ├── fact_sales.csv                                # 5,433 simulated POS lines (Jun–Nov 2026)
│   ├── dim_date.csv                                  # Calendar table with operating-day flags
│   ├── dim_menu.csv                                  # 115 SKUs with verified 3-tier BOM / direct CMV
│   ├── dim_payment_methods.csv                       # MDR rates & counter-cash settlement flags
│   ├── dim_ingredients.csv                           # 108 priced raw ingredients (BRL)
│   ├── dim_prep_bases.csv                            # 20 yield-adjusted sub-recipes
│   ├── bridge_prep_ingredients.csv                   # 110 prep-base BOM lines
│   └── bridge_recipes.csv                            # 196 dish recipe BOM lines
├── sql/
│   ├── 01_bom_recipe_costing.sql                     # 3-tier BOM cost reconstruction & 35% CMV audit
│   ├── 02_accrual_vs_cash_bridge.sql                 # Monthly P&L, cash bridge & LAG() MoM growth
│   ├── 03_menu_engineering_matrix.sql                # Partitioned Kasavana & Smith Matrix + repricing model
│   ├── 04_payment_mdr_and_receivables_aging.sql      # MDR fee drag (incl. tip MDR) & AR aging buckets
│   └── 05_weekday_mix_and_basket_analytics.sql       # Hourly efficiency & self-join market basket pairs
├── powerbi/
│   ├── DAX_Measures.dax                              # Complete DAX library (Cash Bridge, Menu Matrix, MoM)
│   └── POWERBI_BUILD_GUIDE.md                        # Step-by-step Star Schema & 3-page report spec
├── docs/
│   ├── index.html                                    # Live 3-tab interactive GitHub Pages BI dashboard
│   ├── styles.css                                    # Light editorial financial BI styling
│   ├── app.js                                        # Client-side cross-filtering, Chart.js & simulators
│   └── data.js                                       # Pre-aggregated JSON cube generated from Star Schema
├── scripts/
│   ├── 01_build_star_schema.py                       # Reproducible ETL, BOM validator & 6m simulator
│   ├── 02_run_sql_analysis.py                        # Executes all 5 SQL scripts & exports CSV outputs
│   ├── 03_generate_charts.py                         # Generates all 4 executive PNG charts
│   └── 04_export_dashboard_data.py                   # Exports compact docs/data.js for live dashboard
├── outputs/
│   ├── charts/                                       # High-resolution PNG charts embedded above
│   └── sql_results/                                  # Verified CSV outputs from all 5 SQL queries
└── requirements.txt
```

---

## How to Reproduce Locally

```bash
git clone https://github.com/eriicmr/cafe-unit-economics-bi.git
cd cafe-unit-economics-bi
pip install -r requirements.txt

# 1. Extract master tables from Excel, validate 3-tier BOM, simulate 6 months & build SQLite DB
python scripts/01_build_star_schema.py

# 2. Execute all 5 analytical SQL scripts and export verified result CSVs
python scripts/02_run_sql_analysis.py

# 3. Regenerate all 4 executive PNG charts
python scripts/03_generate_charts.py

# 4. Regenerate docs/data.js for the interactive GitHub Pages dashboard
python scripts/04_export_dashboard_data.py
```

---

## Author

**Eric Moraes** — Marketing & Commercial Data Analyst (MSc, Dublin Business School)  
[LinkedIn](https://www.linkedin.com/in/eric--moraes/) | ericmoraes66@gmail.com
