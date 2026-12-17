# Power BI Desktop build guide (Café Vereda Star Schema)

You can rebuild the `.pbix` report on Windows in about 20 minutes from the CSVs in `data/` and the measures in `powerbi/DAX_Measures.dax`.

---

## 1. Load tables (`Get Data > Text/CSV`)

Import all 8 CSV files from `data/`:
- Fact table: `fact_sales.csv`
- Dimension tables: `dim_date.csv`, `dim_menu.csv`, `dim_payment_methods.csv`, `dim_ingredients.csv`, `dim_prep_bases.csv`
- Bridge tables for recipe BOM drill-through: `bridge_recipes.csv`, `bridge_prep_ingredients.csv`

Mark `dim_date` as the Date Table via `Table Tools > Mark as date table > date_key`.

---

## 2. Configure star schema relationships (`Model View`)

Set single-direction `1:*` relationships flowing from Dimension to Fact.

| From (One) | To (Many) | Filter direction |
|---|---|---|
| `dim_date[date_key]` | `fact_sales[sale_date]` | Single |
| `dim_menu[sku]` | `fact_sales[sku]` | Single |
| `dim_payment_methods[payment_method_id]` | `fact_sales[payment_method_id]` | Single |
| `dim_menu[sku]` | `bridge_recipes[sku]` | Single (recipe drill-down) |
| `dim_prep_bases[prep_base_code]` | `bridge_prep_ingredients[prep_base_code]` | Single |
| `dim_ingredients[ingredient_id]` | `bridge_prep_ingredients[ingredient_id]` | Single |

---

## 3. Add DAX measures

Create a blank measure table (`Enter Data`, name it `_Measures`) and paste the formulas from `powerbi/DAX_Measures.dax`. Format currency measures as `R$ #,##0.00` and percentages as `0.0%`.

---

## 4. Recommended 3-page report layout

### Page 1: P&L and cash bridge
Place five KPI cards across the top for `Net Billed Sales (Accrual)`, `Operating Contribution (Accrual)`, `CMV %` (red above 35%), `Net Cash Contribution at Counter`, and `Unpaid Open Tabs Balance`. Below them, pair a Clustered Column + Line chart (`Net Billed Sales` and `Operating Contribution` by `dim_date[year_month]`, with `CMV %` on the secondary axis) with a Waterfall chart walking from `Net Billed` down through `CMV`, `Tax & MDR`, `Accrual Contrib`, and `Cash-to-Accrual Gap` to `Counter Cash Contrib`. Add slicers for `dim_date[year_month]`, `dim_menu[category]`, and `dim_payment_methods[payment_method]`.

### Page 2: menu engineering and recipe cost control
Put a Scatter chart on the left (`X = Units Sold`, `Y = SKU Unit Contribution`, `Size = Operating Contribution (Accrual)`, `Legend = Menu Engineering Quadrant`, `Details = dim_menu[product_name]`) with constant reference lines for `Menu Mix Popularity Threshold` and `Avg Weighted Unit Contribution`. Pair it with a Matrix (`dim_menu[category]` down to `dim_menu[product_name]`) showing `Units Sold`, `CMV %` with background color scale, `Unit Contribution`, and `Operating Contribution`. Add a Menu Group slicer so coffee and kitchen items aren't mixed together.

### Page 3: payment settlement, MDR fees, and receivables aging
Use a Clustered Bar chart comparing `% of Net Sales` vs. `% of Total MDR Fees` by `Payment Method`, a table of unpaid `ON HOLD` tabs (`fact_sales[account_holder]`, `Distinct Tickets`, `Unpaid Open Tabs Balance`, oldest unpaid `sale_date`), and a Column chart of revenue and contribution per operating hour by `dim_date[day_name]`.
