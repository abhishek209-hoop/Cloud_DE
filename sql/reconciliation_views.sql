-- Source-to-Target & Day-over-Day Reconciliation Views (abc_motors_db)

CREATE OR REPLACE VIEW vw_reconciliation AS
SELECT 'production_completed' AS metric,
  (SELECT COUNT(*) FROM silver_production WHERE LOWER(status) <> 'in progress') AS silver_count,
  (SELECT COUNT(*) FROM fact_production) AS gold_count,
  0.0 AS silver_net_sales,
  0.0 AS gold_net_sales
UNION ALL
SELECT 'sales_posted' AS metric,
  (SELECT COUNT(*) FROM silver_sales) AS silver_count,
  (SELECT COUNT(*) FROM fact_sales) AS gold_count,
  (SELECT ROUND(SUM(CAST(net_sales_amount AS DOUBLE)), 2) FROM silver_sales) AS silver_net_sales,
  (SELECT ROUND(SUM(CAST(net_sales_amount AS DOUBLE)), 2) FROM fact_sales) AS gold_net_sales;

CREATE OR REPLACE VIEW vw_reconciliation_sales_by_date_currency AS
SELECT
  s.invoice_date,
  s.currency,
  COUNT(*) AS silver_line_count,
  ROUND(SUM(CAST(s.net_sales_amount AS DOUBLE)), 2) AS silver_net_sales,
  COUNT(g.invoice_id) AS gold_line_count,
  ROUND(SUM(CAST(g.net_sales_amount AS DOUBLE)), 2) AS gold_net_sales
FROM silver_sales s
LEFT JOIN fact_sales g
  ON s.invoice_id = g.invoice_id AND s.invoice_line_no = g.line_no
GROUP BY s.invoice_date, s.currency;

-- CDC Reconciliation Log query
SELECT
  load_day,
  entity,
  rows_read,
  rows_inserted,
  rows_updated,
  rows_deleted,
  rows_quarantined,
  rows_written,
  status,
  timestamp_utc
FROM audit_cdc_reconciliation
ORDER BY timestamp_utc, load_day, entity;
