# ABC Motors Power BI Executive Dashboard

## Files Included

- `ABC_Motors_Executive.pbip` — Power BI Desktop Project file (4 report pages: **Executive Overview**, **Manufacturing & Quality**, **Sales & Distribution**, **CDC & Lead Time**)
- `ABC_Motors_Executive.SemanticModel/` — TMDL star-schema semantic model (`Dim_Date`, `Dim_Vehicle`, `Dim_Plant`, `Dim_Dealer`, `Dim_Defect`, `Fact_Production`, `Fact_Sales`, `CDC_Reconciliation`, and `_KPI_Measures`)
- `ABC_Motors_Executive.Report/` — Report layout, custom corporate theme (`ABCMotorsTheme.json`), and visual definitions
- `data/` — Gold layer CSV exports synced from `s3://abc-motors-data-lake-346982419604-ap-south-1-an/gold/` + `cdc_reconciliation.csv`

## How to Open in Power BI Desktop

1. Double-click `ABC_Motors_Executive.pbip` (or open it from **Power BI Desktop > File > Open report**).
2. Click **Refresh** on the Home ribbon if prompted to reload the local Gold CSVs in `powerbi/data/`.
3. To re-sync the latest Gold CSVs from AWS S3 before refreshing:
   ```powershell
   aws s3 sync s3://abc-motors-data-lake-346982419604-ap-south-1-an/gold/ .\data\ --region ap-south-1 --profile New_project
   aws s3 cp s3://abc-motors-data-lake-346982419604-ap-south-1-an/audit/cdc_reconciliation/cdc_reconciliation.csv .\data\cdc_reconciliation.csv --region ap-south-1 --profile New_project
   ```
