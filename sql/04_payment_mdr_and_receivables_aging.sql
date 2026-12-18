-- ============================================================================
-- 04_payment_mdr_and_receivables_aging.sql
-- Purpose: (Part A) Quantify payment-method settlement mix, MDR fee drag
--          (including hidden MDR paid on pass-through 10% service fees), and
--          savings from shifting Meal Voucher / Credit volume to Pix.
--          (Part B) Accounts Receivable aging on unpaid ON HOLD gallery tabs.
-- ============================================================================

-- PART A: Payment Method Settlement & Hidden MDR-on-Tip Drag
WITH pm_summary AS (
    SELECT
        pm.payment_method,
        pm.settlement_type,
        ROUND(pm.mdr_rate * 100.0, 2) AS mdr_rate_pct,
        COUNT(DISTINCT f.order_id) AS orders_count,
        ROUND(SUM(f.net_sales_brl), 2) AS net_sales_brl,
        ROUND(SUM(f.service_fee_brl), 2) AS service_fee_brl,
        ROUND(SUM(f.net_sales_brl + f.service_fee_brl), 2) AS total_charged_brl,
        ROUND(SUM(f.payment_fee_brl), 2) AS total_mdr_paid_brl,
        ROUND(SUM(CASE WHEN pm.is_counter_cash = 1 THEN f.service_fee_brl * pm.mdr_rate ELSE 0 END), 2) AS mdr_on_service_fee_brl
    FROM fact_sales f
    JOIN dim_payment_methods pm
        ON f.payment_method_id = pm.payment_method_id
    GROUP BY pm.payment_method, pm.settlement_type, pm.mdr_rate
)
SELECT
    payment_method,
    settlement_type,
    mdr_rate_pct,
    orders_count,
    net_sales_brl,
    ROUND(100.0 * net_sales_brl / SUM(net_sales_brl) OVER (), 1) AS sales_share_pct,
    total_mdr_paid_brl,
    mdr_on_service_fee_brl,
    ROUND(100.0 * total_mdr_paid_brl / NULLIF(SUM(total_mdr_paid_brl) OVER (), 0), 1) AS share_of_total_mdr_pct
FROM pm_summary
ORDER BY total_mdr_paid_brl DESC, net_sales_brl DESC;

-- PART B: Accounts Receivable Aging on Unpaid ON HOLD Gallery Partner Tabs (as of 2026-11-30)
WITH open_tabs AS (
    SELECT
        f.account_holder,
        f.sale_date,
        f.order_id,
        f.net_sales_brl,
        CAST(julianday('2026-11-30') - julianday(f.sale_date) AS INTEGER) AS days_past_due
    FROM fact_sales f
    JOIN dim_payment_methods pm
        ON f.payment_method_id = pm.payment_method_id
    WHERE pm.payment_method = 'ON HOLD'
      AND (f.paid_date IS NULL OR f.paid_date = '')
)
SELECT
    account_holder,
    COUNT(DISTINCT order_id) AS unpaid_orders,
    MIN(sale_date) AS oldest_unpaid_date,
    MAX(days_past_due) AS max_days_past_due,
    ROUND(SUM(CASE WHEN days_past_due <= 15 THEN net_sales_brl ELSE 0 END), 2) AS bucket_0_15d_brl,
    ROUND(SUM(CASE WHEN days_past_due BETWEEN 16 AND 30 THEN net_sales_brl ELSE 0 END), 2) AS bucket_16_30d_brl,
    ROUND(SUM(CASE WHEN days_past_due > 30 THEN net_sales_brl ELSE 0 END), 2) AS bucket_31plus_d_brl,
    ROUND(SUM(net_sales_brl), 2) AS total_unpaid_brl
FROM open_tabs
GROUP BY account_holder
ORDER BY total_unpaid_brl DESC;

