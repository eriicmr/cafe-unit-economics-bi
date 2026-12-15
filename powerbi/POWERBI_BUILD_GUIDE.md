# Power BI Desktop Build Guide — Café Vereda • Bistrô Star Schema

Build the interactive `.pbix` report on Windows in ~20 minutes using the pre-cleaned CSVs in `data/` and the ready-to-paste measures in `powerbi/DAX_Measures.dax`.

---

## 1. Load Tables (`Get Data → Text/CSV`)
Import all 8 files from `data/`:
- **Fact Table:** `fact_sales.csv`
- **Dimension Tables:** `dim_date.csv`, `dim_menu.csv`, `dim_payment_methods.csv`, `dim_ingredients.csv`, `dim_prep_bases.csv`
- **Bridge Tables (Recipe BOM drill-through):** `bridge_recipes.csv`, `bridge_prep_ingredients.csv`

*(Mark `dim_date` as the Date Table via `Table Tools → Mark as date table → date_key`.)*

---

## 2. Configure Star Schema Relationships (`Model View`)
Create single-direction `1:*` relationships flowing **Dimension → Fact**:

| From (One) | To (Many) | Filter Direction |
|---|---|---|
| `dim_date[date_key]` | `fact_sales[sale_date]` | Single |
| `dim_menu[sku]` | `fact_sales[sku]` | Single |
| `dim_payment_methods[payment_method_id]` | `fact_sales[payment_method_id]` | Single |
| `dim_menu[sku]` | `bridge_recipes[sku]` | Single *(for recipe drill-down)* |
| `dim_prep_bases[prep_base_code]` | `bridge_prep_ingredients[prep_base_code]` | Single |
| `dim_ingredients[ingredient_id]` | `bridge_prep_ingredients[ingredient_id]` | Single |

---

## 3. Paste Measures
Create a blank measure table (`Enter Data → Name: _Measures`) and paste the measures from `powerbi/DAX_Measures.dax`.

Format currency measures as `R$ #,##0.00` and percentage measures as `0.0%`.

---

## 4. Recommended 3-Page Executive Report Layout

### Page 1: Executive P&L & Cash Bridge
- **Top KPI Cards:** `Net Billed Sales (Accrual)`, `Operating Contribution (Accrual)`, `CMV %` *(conditional formatting red > 35%)*, `Net Cash Contribution at Counter`, `Unpaid Open Tabs Balance`.
- **Visual 1 (Clustered Column + Line):** Monthly `Net Billed Sales (Accrual)` vs. `Operating Contribution` with `CMV %` on secondary axis (`dim_date[year_month]`).
- **Visual 2 (Waterfall):** Accrual-to-Counter-Cash reconciliation (`Net Billed` → `CMV` → `Tax & MDR` → `Accrual Contrib` → `Cash-to-Accrual Gap` → `Counter Cash Contrib`).
- **Slicers:** `dim_date[year_month]`, `dim_menu[category]`, `dim_payment_methods[payment_method]`.

### Page 2: Menu Engineering & Recipe Cost Control
- **Visual 1 (Scatter Chart):** X = `Units Sold`, Y = `SKU Unit Contribution`, Size = `Operating Contribution (Accrual)`, Legend = `Menu Engineering Quadrant`, Details = `dim_menu[product_name]`. Add Constant Lines for `Menu Mix Popularity Threshold` and `Avg Weighted Unit Contribution`.
- **Visual 2 (Matrix Table):** `dim_menu[category]` → `dim_menu[product_name]` showing `Units Sold`, `CMV %` *(background color scale)*, `Unit Contribution`, and `Operating Contribution`.
- **Slicer:** Menu Group (`Kitchen & Food`, `Coffee & Non-Alcoholic`, `Bar & Retail`).

### Page 3: Payment Settlement, MDR Drag & Receivables Aging
- **Visual 1 (Clustered Bar):** `Payment Method` comparing `% of Net Sales` vs. `% of Total MDR Fees`.
- **Visual 2 (Table — Unpaid ON HOLD Tabs):** `fact_sales[account_holder]`, `Distinct Tickets`, `Unpaid Open Tabs Balance`, oldest unpaid `sale_date`.
- **Visual 3 (Column Chart):** Revenue & Contribution per Operating Hour by `dim_date[day_name]`.
