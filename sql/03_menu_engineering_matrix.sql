-- ============================================================================
-- 03_menu_engineering_matrix.sql
-- Purpose: Kasavana & Smith Menu Engineering Matrix (Stars, Plowhorses, Puzzles,
--          Dogs) using window functions, plus financial simulation of repricing
--          high-volume, high-CMV Plowhorses back to the 35% CMV cap.
-- ============================================================================

WITH sku_perf AS (
    SELECT
        m.sku,
        m.product_name,
        m.category,
        CASE
            WHEN m.category IN ('Pratos Principais', 'Saladas e Entradas', 'Sanduíches e Toasts', 'Nosso Café', 'Tortas', 'Sobremesas', 'Adicionais — Café')
                THEN 'Kitchen & Food'
            WHEN m.category IN ('Cafés e Chás', 'Métodos', 'Bebidas', 'Adicionais — Bebidas')
                THEN 'Coffee & Non-Alcoholic'
            ELSE 'Bar & Retail'
        END AS menu_group,
        m.cost_source,
        m.unit_price_brl,
        m.unit_cost_brl,
        ROUND(100.0 * m.cmv_pct, 1) AS cmv_pct,
        SUM(f.qty) AS units_sold,
        ROUND(SUM(f.net_sales_brl), 2) AS net_sales_brl,
        ROUND(SUM(f.total_cmv_brl), 2) AS total_cmv_brl,
        ROUND(SUM(f.operating_contribution_brl), 2) AS total_contrib_brl,
        ROUND(SUM(f.operating_contribution_brl) / NULLIF(SUM(f.qty), 0), 2) AS unit_contrib_brl
    FROM fact_sales f
    JOIN dim_menu m
        ON f.sku = m.sku
    GROUP BY m.sku, m.product_name, m.category, m.cost_source, m.unit_price_brl, m.unit_cost_brl, m.cmv_pct
),
benchmarks AS (
    -- Hospitality best practice: partition Menu Engineering by menu_group so R$ 8 coffees
    -- are benchmarked against beverages rather than R$ 57 main courses.
    SELECT
        *,
        ROUND(0.70 * AVG(units_sold) OVER (PARTITION BY menu_group), 1) AS pop_threshold_units,
        ROUND(
            SUM(total_contrib_brl) OVER (PARTITION BY menu_group)
            / NULLIF(SUM(units_sold) OVER (PARTITION BY menu_group), 0),
            2
        ) AS weighted_avg_contrib_brl
    FROM sku_perf
),
classified AS (
    SELECT
        *,
        CASE
            WHEN units_sold >= pop_threshold_units AND unit_contrib_brl >= weighted_avg_contrib_brl THEN 'Star'
            WHEN units_sold >= pop_threshold_units AND unit_contrib_brl <  weighted_avg_contrib_brl THEN 'Plowhorse'
            WHEN units_sold <  pop_threshold_units AND unit_contrib_brl >= weighted_avg_contrib_brl THEN 'Puzzle'
            ELSE 'Dog'
        END AS quadrant,
        -- Repricing simulation: lift price on >35% CMV items to hit 35% CMV (capped at +20% realistic elasticity limit)
        CASE
            WHEN cmv_pct > 35.0 THEN
                ROUND(
                    MIN(unit_price_brl * 1.20, ROUND((unit_cost_brl / 0.35) * 2.0, 0) / 2.0) - unit_price_brl,
                    2
                )
            ELSE 0.0
        END AS recommended_price_lift_brl
    FROM benchmarks
)
SELECT
    menu_group,
    quadrant,
    sku,
    product_name,
    category,
    units_sold,
    unit_price_brl,
    ROUND(unit_cost_brl, 2) AS unit_cost_brl,
    cmv_pct,
    unit_contrib_brl,
    total_contrib_brl,
    recommended_price_lift_brl,
    -- Conservative 6-month incremental contribution assuming 5% volume elasticity on repriced SKUs & 6% tax + ~2.2% avg MDR
    ROUND(
        CASE
            WHEN recommended_price_lift_brl > 0
                THEN (units_sold * 0.95) * (recommended_price_lift_brl * 0.918)
                     - (units_sold * 0.05) * unit_contrib_brl
            ELSE 0.0
        END,
        2
    ) AS est_6m_profit_uplift_brl
FROM classified
ORDER BY menu_group, total_contrib_brl DESC;

