# Business Rules & Reconciliation Specification

## Attribute Definitions & Data Quality Rules

1. **VIN (`vehicle_master`, `production`, `sales`, `quality_inspection`)**
   - Unique 17-character alphanumeric vehicle identifier.
   - Standardized by stripping whitespace and uppercasing; missing or non-17-char VINs are quarantined (`INVALID_VIN`).
2. **Composite Primary Keys & Deduplication**
   - `production`: `(production_order_id, vin)`
   - `sales`: `(invoice_id, invoice_line_no)`
   - Duplicate records within the same batch are quarantined (`DUPLICATE_KEY`).
3. **Production Measures & First-Pass Yield**
   - `Units_Produced`: accepted completed units per order (Day 1 `In Progress` rows are retained in Silver and excluded from Gold `Fact_Production` until completed).
   - `First_Pass_Flag`: `1` if completed with `rework_hours == 0` and `defect_count == 0`, otherwise `0`.
   - `Dim_Defect`: assigns `defect_key = 0` (`NONE` / `"No Defect"`) when zero defects exist.
4. **Sales Monetary Validation**
   - `Net_Sales_Amount = Gross_Amount - Discount_Amount` (tolerance `<= 0.01`; mismatches quarantined as `NET_SALES_MISMATCH`).
   - `units_sold == 0` quarantined as `ZERO_SALES_QUANTITY`.
   - CDC `DELETE` / `CANCEL` operations physically delete matching rows in Silver & Gold while preserving history in `audit/cdc_reconciliation/cdc_reconciliation.csv`.
5. **Late-Arriving Dimension Handling**
   - Missing dimension lookups resolve to surrogate key `-1` (`UNKNOWN`) and emit the `-1` unknown member row in the dimension table.

## Day-over-Day Reconciliation Targets

- **Day 1:** `Fact_Production = 18` completed rows, `Fact_Sales = 13` rows
- **Day 2:** `Fact_Production = 20` rows (`+2` newly completed, `1` updated), `Fact_Sales = 14` rows (`+2` inserted, `1` updated, `1` deleted)
- **Day 3:** `Fact_Production = 19` rows (`2` updated, `1` deleted), `Fact_Sales = 15` rows (`+2` inserted, `1` updated, `1` deleted)
