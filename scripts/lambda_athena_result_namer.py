"""EventBridge-triggered Lambda that renames Athena query result CSVs.

Amazon Athena writes `<QueryExecutionId>.csv` by default. When a query in
workgroup `abc_motors_wg` reaches `SUCCEEDED`, this function matches the query
against the case-study reports/tables, copies the CSV to a clean human-readable
filename in `audit/athena_results/`, and removes the temporary UUID files.
"""

import os
import re
from urllib.parse import urlparse

import boto3

athena = boto3.client("athena")
s3 = boto3.client("s3")

WORKGROUP = os.environ.get("ATHENA_WORKGROUP", "abc_motors_wg")

QUERY_NAME_MAP = [
    ("vw_kpi_manufacturing", "Manufacturing_Efficiency_and_Quality_KPIs.csv"),
    ("vw_kpi_sales", "Sales_and_Distribution_KPIs.csv"),
    ("vw_kpi_lead_time", "Production_to_Sale_Lead_Time_KPI.csv"),
    ("vw_reconciliation_sales_by_date_currency", "Sales_Reconciliation_by_Date_and_Currency.csv"),
    ("vw_reconciliation", "Production_and_Sales_Reconciliation.csv"),
    ("audit_cdc_reconciliation", "Day_over_Day_CDC_Reconciliation.csv"),
    ("dim_date", "Dim_Date.csv"),
    ("dim_vehicle", "Dim_Vehicle.csv"),
    ("dim_plant", "Dim_Plant.csv"),
    ("dim_dealer", "Dim_Dealer.csv"),
    ("dim_defect", "Dim_Defect.csv"),
    ("fact_production", "Fact_Production.csv"),
    ("fact_sales", "Fact_Sales.csv"),
]


def resolve_target_filename(sql: str, query_id: str) -> str | None:
    norm = re.sub(r"\s+", " ", sql.strip().lower())
    if norm.startswith(("create ", "show ", "describe ", "drop ")):
        return None
    for marker, filename in QUERY_NAME_MAP:
        if marker in norm:
            return filename
    return f"Athena_Query_{query_id[:8]}.csv"


def lambda_handler(event, _context):
    detail = event.get("detail", {})
    query_id = detail.get("queryExecutionId") or event.get("queryExecutionId")
    if not query_id:
        return {"statusCode": 400, "message": "Missing queryExecutionId"}

    exec_info = athena.get_query_execution(QueryExecutionId=query_id)["QueryExecution"]
    if exec_info.get("WorkGroup") != WORKGROUP:
        return {"statusCode": 200, "skipped": "Different workgroup"}

    status = exec_info.get("Status", {}).get("State")
    if status != "SUCCEEDED":
        return {"statusCode": 200, "skipped": f"State={status}"}

    output_loc = exec_info.get("ResultConfiguration", {}).get("OutputLocation", "")
    if not output_loc.startswith("s3://"):
        return {"statusCode": 200, "skipped": "No S3 output location"}

    parsed = urlparse(output_loc)
    bucket = parsed.netloc
    src_key = parsed.path.lstrip("/")
    prefix = src_key.rsplit("/", 1)[0] + "/" if "/" in src_key else ""

    sql = exec_info.get("Query", "")
    target_name = resolve_target_filename(sql, query_id)

    # Remove DDL/SHOW scratch files or rename SELECT result CSV
    if target_name and src_key.lower().endswith(".csv"):
        dst_key = f"{prefix}{target_name}"
        s3.copy_object(
            Bucket=bucket,
            CopySource={"Bucket": bucket, "Key": src_key},
            Key=dst_key,
        )
        renamed_to = f"s3://{bucket}/{dst_key}"
    else:
        renamed_to = None

    for candidate in (src_key, f"{src_key}.metadata"):
        try:
            s3.delete_object(Bucket=bucket, Key=candidate)
        except Exception:
            pass

    return {
        "statusCode": 200,
        "queryExecutionId": query_id,
        "renamed_to": renamed_to,
    }
