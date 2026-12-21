-- Core Manufacturing, Sales & Lead-Time KPI Views (abc_motors_db)

CREATE OR REPLACE VIEW vw_kpi_manufacturing AS
SELECT
  p.plant_code,
  p.plant_name,
  v.model_code,
  v.model_name,
  dt.full_date,
  SUM(CAST(f.units_produced AS BIGINT)) AS production_volume,
  ROUND(
    SUM(CAST(f.actual_hours AS DOUBLE)) /
    NULLIF(SUM(CASE WHEN CAST(f.units_produced AS DOUBLE) > 0 THEN CAST(f.units_produced AS DOUBLE) END), 0),
    2
  ) AS avg_mfg_hours,
  ROUND(100.0 * SUM(CAST(f.first_pass_flag AS DOUBLE)) / NULLIF(COUNT(*), 0), 2) AS first_pass_yield_pct,
  ROUND(
    100.0 * SUM(CAST(f.defect_count AS DOUBLE)) /
    NULLIF(SUM(CAST(f.units_produced AS DOUBLE)), 0),
    2
  ) AS defects_per_100,
  ROUND(
    SUM(CAST(f.rework_hours AS DOUBLE)) /
    NULLIF(SUM(CAST(f.units_produced AS DOUBLE)), 0),
    2
  ) AS rework_hours_per_vehicle
FROM fact_production f
JOIN dim_plant p ON f.plant_key = p.plant_key
JOIN dim_vehicle v ON f.vehicle_key = v.vehicle_key
JOIN dim_date dt ON f.date_key = dt.date_key
GROUP BY p.plant_code, p.plant_name, v.model_code, v.model_name, dt.full_date;

CREATE OR REPLACE VIEW vw_kpi_sales AS
SELECT
  dt.year,
  dt.month,
  d.dealer_code,
  d.dealer_name,
  d.region,
  v.model_code,
  v.model_name,
  SUM(CAST(s.units_sold AS BIGINT)) AS total_vehicles_sold,
  ROUND(SUM(CAST(s.net_sales_amount AS DOUBLE)), 2) AS net_revenue,
  ROUND(
    SUM(CASE WHEN CAST(s.units_sold AS DOUBLE) > 0 THEN CAST(s.net_sales_amount AS DOUBLE) END) /
    NULLIF(SUM(CASE WHEN CAST(s.units_sold AS DOUBLE) > 0 THEN CAST(s.units_sold AS DOUBLE) END), 0),
    2
  ) AS avg_selling_price,
  ROUND(
    100.0 * SUM(CAST(s.discount_amount AS DOUBLE)) /
    NULLIF(SUM(CAST(s.gross_amount AS DOUBLE)), 0),
    2
  ) AS discount_rate_pct
FROM fact_sales s
JOIN dim_dealer d ON s.dealer_key = d.dealer_key
JOIN dim_vehicle v ON s.vehicle_key = v.vehicle_key
JOIN dim_date dt ON s.date_key = dt.date_key
GROUP BY dt.year, dt.month, d.dealer_code, d.dealer_name, d.region, v.model_code, v.model_name;

CREATE OR REPLACE VIEW vw_kpi_lead_time AS
SELECT
  v.vin,
  v.model_name,
  MIN(CAST(dp.full_date AS DATE)) AS production_completion_date,
  MIN(CAST(ds.full_date AS DATE)) AS first_sale_date,
  DATE_DIFF('day', MIN(CAST(dp.full_date AS DATE)), MIN(CAST(ds.full_date AS DATE))) AS production_to_sale_lead_days
FROM fact_sales s
JOIN dim_vehicle v ON s.vehicle_key = v.vehicle_key
JOIN dim_date ds ON s.date_key = ds.date_key
JOIN fact_production p ON s.vehicle_key = p.vehicle_key
JOIN dim_date dp ON p.date_key = dp.date_key
GROUP BY v.vin, v.model_name;
