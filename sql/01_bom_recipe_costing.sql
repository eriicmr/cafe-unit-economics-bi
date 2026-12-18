-- ============================================================================
-- 01_bom_recipe_costing.sql
-- Purpose: Reconstruct the 3-tier Bill-of-Materials (BOM) costing engine in SQL
--          (Raw Ingredients -> Prep Bases by cooked yield -> Dish Recipes -> Menu SKUs)
--          and flag SKUs breaching the 35% CMV target threshold.
-- Dialect: Standard ANSI SQL (compatible with PostgreSQL, BigQuery, SQLite 3.35+)
-- ============================================================================

WITH prep_base_costs AS (
    -- Tier 1 -> Tier 2: Roll up raw ingredient costs into each Prep Base and normalize to R$/kg or R$/L
    SELECT
        pb.prep_base_code,
        pb.prep_base_name,
        pb.cooked_yield_g_ml,
        ROUND(SUM(
            CASE
                WHEN pi.unit IN ('g', 'ml') THEN (pi.qty / 1000.0) * ing.purchase_price_brl
                ELSE pi.qty * ing.purchase_price_brl
            END
        ), 4) AS calc_batch_cost_brl,
        ROUND(
            SUM(
                CASE
                    WHEN pi.unit IN ('g', 'ml') THEN (pi.qty / 1000.0) * ing.purchase_price_brl
                    ELSE pi.qty * ing.purchase_price_brl
                END
            ) / (pb.cooked_yield_g_ml / 1000.0),
            4
        ) AS calc_cost_per_kg_l_brl
    FROM dim_prep_bases pb
    JOIN bridge_prep_ingredients pi
        ON pb.prep_base_code = pi.prep_base_code
    JOIN dim_ingredients ing
        ON pi.ingredient_id = ing.ingredient_id
    GROUP BY pb.prep_base_code, pb.prep_base_name, pb.cooked_yield_g_ml
),
recipe_costs AS (
    -- Tier 2 -> Tier 3: Roll up Raw Ingredients + Prep Bases into each Menu SKU serving cost
    SELECT
        r.sku,
        ROUND(SUM(
            CASE
                WHEN r.source_type = 'Prep Base' THEN
                    CASE
                        WHEN r.unit IN ('g', 'ml') THEN (r.batch_qty / 1000.0) * pbc.calc_cost_per_kg_l_brl
                        ELSE r.batch_qty * pbc.calc_cost_per_kg_l_brl
                    END
                ELSE
                    CASE
                        WHEN r.unit IN ('g', 'ml') THEN (r.batch_qty / 1000.0) * ing.purchase_price_brl
                        ELSE r.batch_qty * ing.purchase_price_brl
                    END
            END
        ), 4) AS calc_recipe_batch_cost_brl
    FROM bridge_recipes r
    LEFT JOIN prep_base_costs pbc
        ON r.source_type = 'Prep Base' AND r.component_id = pbc.prep_base_code
    LEFT JOIN dim_ingredients ing
        ON r.source_type = 'Raw Ingredient' AND r.component_id = ing.ingredient_id
    GROUP BY r.sku
),
sku_unit_economics AS (
    -- Combine Recipe-costed dishes with Direct-costed items and audit against 35% CMV threshold
    SELECT
        m.sku,
        m.product_name,
        m.category,
        m.cost_source,
        m.unit_price_brl,
        ROUND(
            CASE
                WHEN rc.calc_recipe_batch_cost_brl IS NOT NULL
                    THEN rc.calc_recipe_batch_cost_brl / m.batch_yield
                ELSE m.unit_cost_brl
            END,
            2
        ) AS verified_unit_cost_brl
    FROM dim_menu m
    LEFT JOIN recipe_costs rc
        ON m.sku = rc.sku
)
SELECT
    sku,
    product_name,
    category,
    cost_source,
    unit_price_brl,
    verified_unit_cost_brl,
    ROUND(unit_price_brl - verified_unit_cost_brl, 2) AS unit_margin_brl,
    ROUND(100.0 * verified_unit_cost_brl / NULLIF(unit_price_brl, 0), 1) AS cmv_pct,
    CASE
        WHEN verified_unit_cost_brl / NULLIF(unit_price_brl, 0) > 0.45 THEN 'CRITICAL (>45%)'
        WHEN verified_unit_cost_brl / NULLIF(unit_price_brl, 0) > 0.35 THEN 'ALERT (35-45%)'
        ELSE 'ON TARGET (<=35%)'
    END AS cmv_status,
    -- Suggested menu price required to hit 35% target CMV (rounded to nearest R$ 0.50)
    CASE
        WHEN verified_unit_cost_brl / NULLIF(unit_price_brl, 0) > 0.35
            THEN ROUND((verified_unit_cost_brl / 0.35) * 2.0, 0) / 2.0
        ELSE unit_price_brl
    END AS target_price_35cmv_brl
FROM sku_unit_economics
WHERE cost_source = 'Recipe'
ORDER BY cmv_pct DESC;

