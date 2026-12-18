-- ============================================================================
-- 02_accrual_vs_cash_bridge.sql
-- Purpose: Monthly Executive P&L and Accrual-vs-Counter-Cash Reconciliation
--          separating earned revenue from ON HOLD neighbor receivables,
--          STAFF PAYROLL meal deductions, MDR processing fees, tax, and CMV,
--          plus Month-over-Month (MoM) growth via LAG() window functions.
-- ============================================================================

WITH monthly_pnl AS (
    SELECT
        d.year_month,
        COUNT(DISTINCT f.order_id) AS distinct_tickets,
        SUM(f.qty) AS total_units,
        ROUND(SUM(f.gross_sales_brl), 2) AS gross_billed_brl,
        ROUND(SUM(f.applied_discount_brl), 2) AS discounts_brl,
        ROUND(SUM(f.net_sales_brl), 2) AS net_billed_accrual_brl,
        ROUND(SUM(CASE WHEN pm.payment_method = 'ON HOLD' THEN f.net_sales_brl ELSE 0 END), 2) AS external_on_hold_brl,
        ROUND(SUM(CASE WHEN pm.payment_method = 'STAFF PAYROLL' THEN f.net_sales_brl ELSE 0 END), 2) AS staff_payroll_meals_brl,
        ROUND(SUM(CASE WHEN pm.is_counter_cash = 1 THEN f.net_sales_brl ELSE 0 END), 2) AS counter_sales_collected_brl,
        ROUND(SUM(f.payment_fee_brl), 2) AS mdr_fees_brl,
        ROUND(SUM(f.est_tax_brl), 2) AS est_tax_brl,
        ROUND(SUM(f.net_cash_pre_cmv_brl), 2) AS net_cash_pre_cmv_brl,
        ROUND(SUM(f.total_cmv_brl), 2) AS total_cmv_brl,
        ROUND(SUM(f.operating_contribution_brl), 2) AS accrual_contribution_brl,
        ROUND(SUM(f.net_cash_pre_cmv_brl) - SUM(f.total_cmv_brl), 2) AS counter_cash_contribution_brl,
        ROUND(SUM(f.service_fee_brl), 2) AS service_fee_passthrough_brl
    FROM fact_sales f
    JOIN dim_date d
        ON f.sale_date = d.date_key
    JOIN dim_payment_methods pm
        ON f.payment_method_id = pm.payment_method_id
    GROUP BY d.year_month
)
SELECT
    year_month,
    distinct_tickets,
    ROUND(net_billed_accrual_brl / NULLIF(distinct_tickets, 0), 2) AS avg_ticket_brl,
    net_billed_accrual_brl,
    ROUND(
        100.0 * (net_billed_accrual_brl - LAG(net_billed_accrual_brl) OVER (ORDER BY year_month))
        / NULLIF(LAG(net_billed_accrual_brl) OVER (ORDER BY year_month), 0),
        1
    ) AS mom_growth_pct,
    external_on_hold_brl,
    staff_payroll_meals_brl,
    mdr_fees_brl,
    total_cmv_brl,
    ROUND(100.0 * total_cmv_brl / NULLIF(net_billed_accrual_brl, 0), 1) AS cmv_pct,
    accrual_contribution_brl,
    ROUND(100.0 * accrual_contribution_brl / NULLIF(net_billed_accrual_brl, 0), 1) AS contrib_margin_pct,
    counter_cash_contribution_brl,
    ROUND(accrual_contribution_brl - counter_cash_contribution_brl, 2) AS cash_to_accrual_gap_brl
FROM monthly_pnl
ORDER BY year_month;

