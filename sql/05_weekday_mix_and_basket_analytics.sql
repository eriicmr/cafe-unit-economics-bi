-- ============================================================================
-- 05_weekday_mix_and_basket_analytics.sql
-- Purpose: (Part A) Day-of-week demand, average ticket, and revenue per
--          operating hour (respecting exact Tue-Sun operating schedule).
--          (Part B) Market-Basket Analysis via self-join to identify top
--          co-purchased item pairs for high-margin combo engineering.
-- ============================================================================

-- PART A: Operating-Day Efficiency & Revenue per Open Hour
WITH operating_hours AS (
    SELECT 2 AS dow, 10.0 AS open_hours UNION ALL -- Tue 08:00-18:00
    SELECT 3, 10.0 UNION ALL                      -- Wed 08:00-18:00
    SELECT 4, 10.0 UNION ALL                      -- Thu 08:00-18:00
    SELECT 5, 10.0 UNION ALL                      -- Fri 08:00-18:00
    SELECT 6,  7.0 UNION ALL                      -- Sat 09:00-16:00
    SELECT 7,  4.0                                -- Sun 08:00-12:00
)
SELECT
    d.day_of_week_num,
    d.day_name,
    oh.open_hours AS hrs_per_day,
    COUNT(DISTINCT d.date_key) AS open_days_6m,
    COUNT(DISTINCT f.order_id) AS total_tickets,
    ROUND(1.0 * COUNT(DISTINCT f.order_id) / COUNT(DISTINCT d.date_key), 1) AS avg_tickets_per_day,
    ROUND(SUM(f.net_sales_brl), 2) AS total_net_sales_brl,
    ROUND(SUM(f.net_sales_brl) / COUNT(DISTINCT f.order_id), 2) AS avg_ticket_brl,
    ROUND(SUM(f.net_sales_brl) / (COUNT(DISTINCT d.date_key) * oh.open_hours), 2) AS rev_per_open_hour_brl,
    ROUND(SUM(f.operating_contribution_brl) / (COUNT(DISTINCT d.date_key) * oh.open_hours), 2) AS contrib_per_open_hour_brl
FROM fact_sales f
JOIN dim_date d
    ON f.sale_date = d.date_key
JOIN operating_hours oh
    ON d.day_of_week_num = oh.dow
GROUP BY d.day_of_week_num, d.day_name, oh.open_hours
ORDER BY d.day_of_week_num;

-- PART B: Top 15 Co-Purchased Product Pairs (Market-Basket Cross-Sell Opportunities)
WITH order_skus AS (
    SELECT DISTINCT
        f.order_id,
        m.sku,
        m.product_name,
        m.category,
        m.unit_margin_brl
    FROM fact_sales f
    JOIN dim_menu m
        ON f.sku = m.sku
)
SELECT
    a.product_name AS item_a,
    b.product_name AS item_b,
    COUNT(*) AS co_occurrence_orders,
    ROUND(a.unit_margin_brl + b.unit_margin_brl, 2) AS combined_unit_margin_brl
FROM order_skus a
JOIN order_skus b
    ON a.order_id = b.order_id
   AND a.sku < b.sku
GROUP BY a.sku, a.product_name, a.unit_margin_brl, b.sku, b.product_name, b.unit_margin_brl
HAVING COUNT(*) >= 15
ORDER BY co_occurrence_orders DESC, combined_unit_margin_brl DESC
LIMIT 15;

