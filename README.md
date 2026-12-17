# Specialty café operations, 3-tier BOM costing, and unit-economics BI

Excel 3-tier BOM, Python ETL, SQL Star Schema, Power BI DAX, and interactive web dashboard.

[![Interactive BI Dashboard](https://img.shields.io/badge/Interactive%20BI%20Dashboard-162B4D?style=for-the-badge&logo=githubpages&logoColor=white)](https://eriicmr.github.io/cafe-unit-economics-bi/)

[Open the interactive dashboard (eriicmr.github.io/cafe-unit-economics-bi)](https://eriicmr.github.io/cafe-unit-economics-bi/)

*Data note: The 10-sheet workbook, 115-SKU menu structure, 3-tier recipe bill-of-materials logic, and Brazilian POS/receivables rules were built for a real specialty café launch that didn't have a POS system yet. To protect privacy, the café name (Café Vereda • Bistrô), partner and staff names, supplier prices, and 6-month sales log (Jun through Nov 2026) are anonymized and simulated with `seed = 42` so every output reproduces identically.*

---

## Project overview

Small cafés often set menu prices by feel and run the business off daily register cash. That misses food cost (CMV) creeping past 35%, merchant processing fees (MDR) on credit cards and meal vouchers eating into margin, and timing gaps between booked revenue and actual counter cash.

This project starts from the opening-day Excel workbook, validates its 3-tier bill of materials (108 raw ingredients feeding 20 yield-adjusted prep bases, 29 recipes, and 86 direct-cost SKUs) in Python and SQL, and normalizes the data into an 8-table Star Schema across 2,277 orders (5,433 line items, R$ 117.9K net sales). All KPIs sit in a Power BI DAX measure library and an interactive dashboard built directly from the verified SQL outputs.

### Findings and estimated annualized impact (~R$ 13.5K+ profit upside)

| Priority | Finding (Jun–Nov 2026) | Recommended action | Est. annualized impact |
|---|---|---|---|
| 1. Menu repricing and portion control | Overall CMV hit 35.3% (above the 35.0% target). High-volume kitchen dishes ran 45% to 60% CMV (*Escondidinho de costela* 59.7%, *Pão de queijo da mata* 56.7%, *Pão de queijo recheado* 50.5%, *Ovos mexidos* 50.5%). | Reprice the top 8 underpriced kitchen SKUs (capped at +20%) or tighten cheese and protein portions. Model assumes -5% volume elasticity net of tax and MDR. | +R$ 6,663 / yr (top 8 SKUs; +R$ 9,430 across all >35% CMV kitchen SKUs) |
| 2. Weekend operating hours | Sunday (4h: R$ 184/hr) and Saturday (7h: R$ 178/hr) earn 3.7x to 3.8x Tuesday's hourly sales (R$ 48/hr). | Test a 2-hour Sunday extension (08:00 to 14:00) for brunch overflow while keeping Tue–Wed staffing lean. | +R$ 5,730 / yr (at 60% of current Sunday hourly contribution) |
| 3. Payment mix and MDR fees | Meal Vouchers (VR/VA, 6.0% MDR) generate 41.3% of all MDR fees (R$ 1,086) from 14.7% of sales, plus R$ 111 in MDR paid on pass-through 10% service fees. | Prompt Pix (0% MDR) at checkout via table QR codes or loyalty stamps to move 25% of Credit and VR volume. | +R$ 1,157 / yr |
| 4. Open tabs and cash governance | R$ 4,326 (6.5% of 6-month contribution) sat outside register cash in `ON HOLD` partner tabs and `STAFF PAYROLL`, with R$ 369 unpaid on Nov 30 (oldest tab 41 days past due). | Set a 15-day Pix billing cycle for neighboring partner accounts and settle staff payroll tabs on payday. | Removes AR aging and stabilizes counter cash |

---

## Analysis and charts

### 1. Monthly P&L and accrual-to-counter-cash bridge
Net sales grew 43% from June (R$ 15.1K) to November (R$ 21.7K, with an October high of R$ 22.3K). November operating contribution hit R$ 12.4K, covering 118% of the R$ 10.5K monthly fixed-cost benchmark. The bridge also isolates R$ 4.3K in booked sales that never hit the cash drawer because it sat in open partner tabs and staff payroll meals.

![Monthly P&L and Accrual-to-Cash Waterfall](outputs/charts/01_monthly_pnl_cash_bridge.png)

### 2. Kitchen and food menu engineering matrix (Kasavana & Smith)
Comparing R$ 8 espressos against R$ 57 main dishes skews global margin averages. To prevent that, [`sql/03_menu_engineering_matrix.sql`](sql/03_menu_engineering_matrix.sql) partitions the matrix with `AVG() OVER (PARTITION BY menu_group)` across Kitchen & Food, Coffee & Non-Alcoholic, and Bar & Retail. Specialty coffee runs at 17.6% to 20.0% CMV (*Caramelo latte*, *Cappuccino italiano*, *V60 250ml*). Those high-margin drinks currently subsidize popular kitchen dishes running between 45% and 60% CMV.

![Kitchen & Food Menu Engineering Matrix](outputs/charts/02_menu_engineering_matrix.png)

### 3. Payment settlement mix vs. MDR processing fees
Credit Card (46.6%) and Meal Vouchers (41.3%) account for 87.9% of all processing fees (R$ 2,314 of R$ 2,632). Pix handles 31.2% of net sales at 0% MDR, so even a modest checkout shift pays back fast.

![Payment Settlement Mix vs MDR Fee Burden](outputs/charts/03_payment_mdr_drag.png)

### 4. Operating-hour productivity (closed Mondays) and market-basket pairs
Hourly sales peak on Saturday (R$ 178/h) and Sunday (R$ 184/h). Self-join market-basket SQL ([`sql/05_weekday_mix_and_basket_analytics.sql`](sql/05_weekday_mix_and_basket_analytics.sql)) lists the most frequent natural pairings too, led by *Pão de queijo + V60 (250 ml)* (27 co-orders, R$ 18.60 combined margin) and *Misto da casa + Caramelo latte* (15 co-orders, R$ 30.26 combined margin).

![Operating-Hour Productivity by Day of Week](outputs/charts/04_weekday_hourly_efficiency.png)

---

## Data model (Star Schema + 3-tier BOM)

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

## Repository layout

```text
cafe-unit-economics-bi/
├── excel/
│   └── Cafe_Vereda_Sales_Financials_Portfolio.xlsx   # 10-sheet sanitized Excel workbook (Nov 2026 sample)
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
│   ├── DAX_Measures.dax                              # Core DAX measures (Cash Bridge, Menu Matrix, MoM)
│   └── POWERBI_BUILD_GUIDE.md                        # Star Schema relationships & 3-page report spec
├── docs/
│   ├── index.html                                    # Interactive 3-tab BI dashboard (GitHub Pages)
│   ├── styles.css                                    # Dashboard styles
│   ├── app.js                                        # Cross-filtering, Chart.js visuals & simulators
│   └── data.js                                       # Pre-aggregated JSON exported from Star Schema
├── scripts/
│   ├── 01_build_star_schema.py                       # ETL, BOM validator & 6-month simulation
│   ├── 02_run_sql_analysis.py                        # Runs all 5 SQL scripts & exports CSV outputs
│   ├── 03_generate_charts.py                         # Generates the 4 PNG charts
│   └── 04_export_dashboard_data.py                   # Exports docs/data.js for the web dashboard
├── outputs/
│   ├── charts/                                       # Static PNG charts embedded above
│   └── sql_results/                                  # CSV outputs from all 5 SQL scripts
└── requirements.txt
```

---

## Reproducing locally

```bash
git clone https://github.com/eriicmr/cafe-unit-economics-bi.git
cd cafe-unit-economics-bi
pip install -r requirements.txt

# 1. Extract tables from Excel, validate 3-tier BOM, simulate 6 months & build SQLite DB
python scripts/01_build_star_schema.py

# 2. Run all 5 SQL scripts and export result CSVs
python scripts/02_run_sql_analysis.py

# 3. Regenerate the 4 PNG charts
python scripts/03_generate_charts.py

# 4. Regenerate docs/data.js for the web dashboard
python scripts/04_export_dashboard_data.py
```

---

Eric Moraes | Marketing & Commercial Data Analyst (MSc, Dublin Business School) | [LinkedIn](https://www.linkedin.com/in/eric--moraes/) | ericmoraes66@gmail.com
