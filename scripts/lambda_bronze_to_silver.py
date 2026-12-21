"""Free-Tier AWS Lambda Bronze-to-Silver ETL for ABC Motors Data Lake.

Implements all Bronze-to-Silver requirements from the ABC Motors Case Study:
- Supports CSV files (`bronze/*.csv`) and Quality Inspection JSON files
  (`bronze/day*/quality_inspection/*.json`).
- Normalizes column headers and harmonizes Day 1 vs Day 2/3 incremental schemas.
- Validates 17-character VINs, composite keys, Net_Sales_Amount = Gross - Discount,
  non-negative measures, and same-batch duplicate primary keys; quarantines invalid
  and duplicate rows to `quarantine/<entity>/load_day=<day>/run_id=<id>/invalid.csv`
  and registers `quarantine_<entity>` in Glue Data Catalog.
- Derives Silver enrichment fields (`cycle_time_hours`, `sales_realization_pct`).
- Aggregates Quality Inspection JSON records at `(production_order_id, vin)` grain
  into `silver/production/data.csv` while retaining detailed inspections in
  `silver/quality_inspection/data.csv`.
- Persists Day-over-Day CDC reconciliation logs to `audit/cdc_reconciliation/data.csv`
  (`audit_cdc_reconciliation` table in `abc_motors_db`).
"""

import csv
import io
import json
import os
import re
from datetime import datetime, timezone
from urllib.parse import unquote_plus

import boto3
from botocore.exceptions import ClientError
from glue_catalog_helper import register_csv_table

s3 = boto3.client("s3")
glue = boto3.client("glue")

DEFAULT_BUCKET = os.environ.get(
    "DATA_LAKE_BUCKET", "abc-motors-data-lake-346982419604-ap-south-1-an"
)
GLUE_DATABASE = os.environ.get("GLUE_DATABASE", "abc_motors_db")

PIPELINE_SPEC = {
    "day1": [
        ("bronze/day1/vehicle_master/", "vehicle", "overwrite"),
        ("bronze/day1/model_catalog/", "model_catalog", "overwrite"),
        ("bronze/day1/plant_master/", "plant", "overwrite"),
        ("bronze/day1/dealer_master/", "dealer", "overwrite"),
        ("bronze/day1/calendar/", "calendar", "overwrite"),
        ("bronze/day1/production_orders/", "production", "overwrite"),
        ("bronze/day1/dealer_sales/", "sales", "overwrite"),
        ("bronze/day1/quality_inspection/", "quality_inspection", "overwrite"),
    ],
    "day2": [
        ("bronze/day2/production_incremental/", "production", "merge"),
        ("bronze/day2/sales_incremental/", "sales", "merge"),
        ("bronze/day2/quality_inspection/", "quality_inspection", "merge"),
    ],
    "day3": [
        ("bronze/day3/production_incremental/", "production", "merge"),
        ("bronze/day3/sales_incremental/", "sales", "merge"),
        ("bronze/day3/quality_inspection/", "quality_inspection", "merge"),
    ],
}

ENTITY_KEYS = {
    "vehicle": ("vin",),
    "model_catalog": ("model_code",),
    "plant": ("plant_code",),
    "dealer": ("dealer_code",),
    "calendar": ("date_key",),
    "production": ("production_order_id", "vin"),
    "sales": ("invoice_id", "invoice_line_no"),
    "quality_inspection": ("inspection_id",),
}

SILVER_FILENAMES = {
    "vehicle": "vehicle_master.csv",
    "model_catalog": "model_catalog.csv",
    "plant": "plant_master.csv",
    "dealer": "dealer_master.csv",
    "calendar": "calendar.csv",
    "production": "production_orders.csv",
    "sales": "dealer_sales.csv",
    "quality_inspection": "quality_inspection.csv",
}

PRODUCTION_SILVER_COLS = [
    "production_order_id",
    "vin",
    "plant_code",
    "planned_start",
    "planned_completion",
    "actual_start",
    "actual_completion",
    "completion_date",
    "status",
    "units_produced",
    "standard_hours",
    "actual_hours",
    "cycle_time_hours",
    "rework_hours",
    "defect_count",
    "primary_defect_code",
    "first_pass_flag",
]

SALES_SILVER_COLS = [
    "invoice_id",
    "invoice_line_no",
    "vin",
    "dealer_code",
    "invoice_date",
    "units_sold",
    "gross_amount",
    "discount_amount",
    "net_sales_amount",
    "sales_realization_pct",
    "currency",
]

INSPECTION_SILVER_COLS = [
    "inspection_id",
    "vin",
    "production_order_id",
    "defect_count",
    "defect_code",
    "inspection_outcome",
    "rework_hours",
]

NON_NEGATIVE_COLS = {
    "units_produced",
    "standard_hours",
    "actual_hours",
    "rework_hours",
    "defect_count",
    "discount_amount",
    "daily_capacity_units",
}

CDC_AUDIT_COLS = [
    "run_id",
    "load_day",
    "entity",
    "rows_read",
    "rows_inserted",
    "rows_updated",
    "rows_deleted",
    "rows_quarantined",
    "rows_written",
    "status",
    "timestamp_utc",
]


def normalize_col(name: str) -> str:
    stripped = name.strip().lower()
    if stripped in {"_source_day", "_source_file", "_ingest_ts"}:
        return stripped
    cleaned = re.sub(r"[^a-z0-9_]+", "_", stripped).strip("_")
    return cleaned or "col"


def list_data_keys(bucket: str, prefix: str) -> list[str]:
    keys = []
    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if (
                not key.endswith("/")
                and obj.get("Size", 0) > 0
                and key.lower().endswith((".csv", ".json"))
            ):
                keys.append(key)
    return sorted(keys)


def read_records_from_s3(bucket: str, key: str) -> tuple[list[str], list[dict[str, str]]]:
    """Read CSV or JSON (array / object / JSONL) records with normalized headers."""
    resp = s3.get_object(Bucket=bucket, Key=key)
    body = resp["Body"].read().decode("utf-8-sig")

    if key.lower().endswith(".json"):
        stripped = body.strip()
        if not stripped:
            return [], []
        if stripped.startswith("["):
            raw_list = json.loads(stripped)
        elif stripped.startswith("{"):
            try:
                parsed = json.loads(stripped)
                raw_list = parsed if isinstance(parsed, list) else [parsed]
            except json.JSONDecodeError:
                raw_list = [json.loads(line) for line in stripped.splitlines() if line.strip()]
        else:
            raw_list = [json.loads(line) for line in stripped.splitlines() if line.strip()]

        all_raw_keys: list[str] = []
        for item in raw_list:
            for k in item.keys():
                if k not in all_raw_keys:
                    all_raw_keys.append(k)
        norm_fields = [normalize_col(k) for k in all_raw_keys]
        col_map = dict(zip(all_raw_keys, norm_fields))
        rows = [
            {col_map[k]: ("" if v is None else str(v).strip()) for k, v in item.items()}
            for item in raw_list
        ]
        return norm_fields, rows

    reader = csv.DictReader(io.StringIO(body))
    if not reader.fieldnames:
        return [], []
    seen: dict[str, int] = {}
    col_map = {}
    norm_fields = []
    for raw in reader.fieldnames:
        base = normalize_col(raw)
        idx = seen.get(base, 0)
        seen[base] = idx + 1
        final = base if idx == 0 else f"{base}_{idx}"
        col_map[raw] = final
        norm_fields.append(final)

    rows = []
    for raw_row in reader:
        cleaned_row = {
            col_map[k]: (v.strip() if isinstance(v, str) else "")
            for k, v in raw_row.items()
            if k in col_map
        }
        rows.append(cleaned_row)
    return norm_fields, rows


def write_csv_to_s3(
    bucket: str, key: str, fieldnames: list[str], rows: list[dict[str, str]]
) -> None:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    s3.put_object(
        Bucket=bucket,
        Key=key,
        Body=buf.getvalue().encode("utf-8"),
        ContentType="text/csv",
    )


def compute_cycle_time_hours(actual_start: str, actual_completion: str, actual_hours: str) -> str:
    if actual_start and actual_completion:
        try:
            t1 = datetime.fromisoformat(actual_start.replace("Z", "+00:00"))
            t2 = datetime.fromisoformat(actual_completion.replace("Z", "+00:00"))
            diff = (t2 - t1).total_seconds() / 3600.0
            if diff >= 0:
                return f"{diff:.2f}"
        except ValueError:
            pass
    return actual_hours


def harmonize_row(entity: str, raw_row: dict[str, str]) -> dict[str, str]:
    """Standardize VIN, defect codes, enrichment proxies, and Day 1 / Day 2+ aliases."""
    row = dict(raw_row)
    if "vin" in row and row["vin"]:
        row["vin"] = re.sub(r"\s+", "", row["vin"]).upper()

    if entity == "production":
        completion_date = row.get("completion_date", "")
        if not completion_date and row.get("actual_completion"):
            completion_date = row["actual_completion"][:10]
        row["completion_date"] = completion_date
        if not row.get("status") and completion_date:
            row["status"] = "Completed"
        if not row.get("rework_hours"):
            row["rework_hours"] = "0"
        if not row.get("defect_count"):
            row["defect_count"] = "0"
        row["primary_defect_code"] = (row.get("primary_defect_code") or "NONE").strip().upper()
        if not row.get("cycle_time_hours"):
            row["cycle_time_hours"] = compute_cycle_time_hours(
                row.get("actual_start", ""),
                row.get("actual_completion", ""),
                row.get("actual_hours", ""),
            )
        if not row.get("first_pass_flag"):
            try:
                no_rework = float(row["rework_hours"]) == 0
                no_defects = float(row["defect_count"]) == 0
                row["first_pass_flag"] = (
                    "1" if (row.get("status") == "Completed" and no_rework and no_defects) else "0"
                )
            except ValueError:
                row["first_pass_flag"] = "0"
    elif entity == "sales":
        if "units_sold" not in row or row.get("units_sold", "") == "":
            if row.get("quantity", "") != "":
                row["units_sold"] = row["quantity"]
        if "gross_amount" not in row or row.get("gross_amount", "") == "":
            if row.get("gross_sales_amount", "") != "":
                row["gross_amount"] = row["gross_sales_amount"]
        if row.get("currency"):
            row["currency"] = row["currency"].upper()
        if row.get("net_sales_amount", "") == "" and row.get("gross_amount", "") != "":
            try:
                gross = float(row["gross_amount"])
                disc = float(row.get("discount_amount") or 0)
                row["net_sales_amount"] = f"{gross - disc:.2f}"
            except ValueError:
                pass
        if row.get("gross_amount", "") != "" and row.get("net_sales_amount", "") != "":
            try:
                gross = float(row["gross_amount"])
                net = float(row["net_sales_amount"])
                if gross != 0:
                    row["sales_realization_pct"] = f"{(net / gross) * 100.0:.2f}"
            except ValueError:
                pass
    elif entity == "quality_inspection":
        row["defect_code"] = (row.get("defect_code") or "NONE").strip().upper()
        if not row.get("defect_count"):
            row["defect_count"] = "0"
        if not row.get("rework_hours"):
            row["rework_hours"] = "0"
    return row


def validate_row(
    entity: str, row: dict[str, str], business_fields: list[str]
) -> str | None:
    """Return quarantine reason string if invalid, else None."""
    if all(row.get(c, "") == "" for c in business_fields):
        return "ALL_BUSINESS_COLUMNS_EMPTY"

    pk_cols = ENTITY_KEYS.get(entity, (business_fields[0],))
    for pk in pk_cols:
        if row.get(pk, "") == "":
            return f"EMPTY_PRIMARY_KEY:{pk}"

    if "vin" in row:
        vin = row["vin"]
        if len(vin) != 17 or not vin.isalnum():
            return f"INVALID_VIN:{vin}"

    for col in NON_NEGATIVE_COLS:
        val_str = row.get(col, "")
        if val_str != "":
            try:
                if float(val_str) < 0:
                    return f"NEGATIVE_VALUE:{col}={val_str}"
            except ValueError:
                return f"INVALID_NUMERIC:{col}={val_str}"

    if entity == "sales":
        for col in ("units_sold", "gross_amount", "discount_amount", "net_sales_amount"):
            val_str = row.get(col, "")
            if val_str != "":
                try:
                    float(val_str)
                except ValueError:
                    return f"INVALID_NUMERIC:{col}={val_str}"
        if row.get("units_sold") == "0":
            return "ZERO_SALES_QUANTITY"
        if all(row.get(c, "") != "" for c in ("gross_amount", "discount_amount", "net_sales_amount")):
            gross = float(row["gross_amount"])
            disc = float(row["discount_amount"])
            net = float(row["net_sales_amount"])
            if abs((gross - disc) - net) > 0.01:
                return f"NET_SALES_MISMATCH:{gross}-{disc}!={net}"

    return None


def make_composite_key(entity: str, row: dict[str, str], fallback_col: str) -> tuple[str, ...]:
    pk_cols = ENTITY_KEYS.get(entity, (fallback_col,))
    return tuple(row.get(c, "") for c in pk_cols)


def read_existing_silver(
    bucket: str, key: str, entity: str
) -> tuple[list[str], dict[tuple[str, ...], dict[str, str]]]:
    try:
        fields, rows = read_records_from_s3(bucket, key)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") in {"NoSuchKey", "404"}:
            return [], {}
        raise
    if not fields:
        return [], {}
    by_pk = {make_composite_key(entity, r, fields[0]): r for r in rows}
    return fields, by_pk


def get_silver_columns(entity: str, business_fields: list[str]) -> list[str]:
    if entity == "production":
        return list(PRODUCTION_SILVER_COLS)
    if entity == "sales":
        return list(SALES_SILVER_COLS)
    if entity == "quality_inspection":
        return list(INSPECTION_SILVER_COLS)
    return [c for c in business_fields if c not in {"batch_id", "change_timestamp", "operation"}]


def rollup_inspections_to_production(bucket: str, run_id: str) -> None:
    """Aggregate quality inspections at (production_order_id, vin) grain into Silver production."""
    insp_key = f"silver/quality_inspection/{SILVER_FILENAMES['quality_inspection']}"
    prod_key = f"silver/production/{SILVER_FILENAMES['production']}"
    _, insp_rows = read_records_from_s3(bucket, insp_key)
    prod_fields, prod_by_pk = read_existing_silver(bucket, prod_key, "production")
    if not insp_rows or not prod_by_pk:
        return

    agg: dict[tuple[str, str], dict] = {}
    for r in insp_rows:
        key = (r.get("production_order_id", ""), r.get("vin", ""))
        entry = agg.setdefault(key, {"defects": 0.0, "rework": 0.0, "codes": []})
        try:
            entry["defects"] += float(r.get("defect_count") or 0)
            entry["rework"] += float(r.get("rework_hours") or 0)
        except ValueError:
            pass
        code = (r.get("defect_code") or "NONE").strip().upper()
        if code and code != "NONE":
            entry["codes"].append(code)

    updated = False
    for key, stats in agg.items():
        if key in prod_by_pk:
            row = prod_by_pk[key]
            row["defect_count"] = str(int(stats["defects"]) if stats["defects"].is_integer() else stats["defects"])
            row["rework_hours"] = f"{stats['rework']:.2f}"
            row["primary_defect_code"] = stats["codes"][0] if stats["codes"] else "NONE"
            row["first_pass_flag"] = "1" if (stats["defects"] == 0 and stats["rework"] == 0) else "0"
            row["_ingest_ts"] = datetime.now(timezone.utc).isoformat()
            updated = True

    if updated:
        write_csv_to_s3(bucket, prod_key, prod_fields, list(prod_by_pk.values()))
        register_csv_table(
            glue_client=glue,
            database=GLUE_DATABASE,
            table_name="silver_production",
            s3_location=f"s3://{bucket}/silver/production/",
            columns=prod_fields,
        )


def process_prefix(
    bucket: str,
    prefix: str,
    day: str,
    entity: str,
    mode: str,
    run_id: str,
    specific_keys: list[str] | None = None,
) -> dict:
    keys = specific_keys if specific_keys is not None else list_data_keys(bucket, prefix)
    silver_filename = SILVER_FILENAMES.get(entity, f"{entity}.csv")
    silver_key = f"silver/{entity}/{silver_filename}"
    if not keys:
        return {
            "run_id": run_id,
            "load_day": day,
            "entity": entity,
            "source_path": f"s3://{bucket}/{prefix}",
            "target_path": f"s3://{bucket}/{silver_key}",
            "rows_read": 0,
            "rows_inserted": 0,
            "rows_updated": 0,
            "rows_deleted": 0,
            "rows_written": 0,
            "rows_quarantined": 0,
            "status": "SKIPPED_EMPTY",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        }

    ingest_ts = datetime.now(timezone.utc).isoformat()
    all_raw_rows: list[tuple[str, dict[str, str]]] = []
    discovered_fields: list[str] = []

    for key in keys:
        fields, rows = read_records_from_s3(bucket, key)
        if not fields:
            continue
        for f in fields:
            if f not in discovered_fields:
                discovered_fields.append(f)
        for row in rows:
            all_raw_rows.append((key, row))

    all_raw_rows.sort(key=lambda item: item[1].get("change_timestamp", ""))

    silver_business_cols = get_silver_columns(entity, discovered_fields)
    out_fields = silver_business_cols + ["_source_day", "_source_file", "_ingest_ts"]

    if mode == "merge":
        existing_fields, existing_by_pk = read_existing_silver(bucket, silver_key, entity)
        if existing_fields:
            out_fields = existing_fields
    else:
        existing_by_pk = {}

    quarantine_rows: list[dict[str, str]] = []
    seen_in_batch: set[tuple[tuple[str, ...], str, str]] = set()
    rows_read = len(all_raw_rows)
    rows_inserted = 0
    rows_updated = 0
    rows_deleted = 0

    for src_key, raw_row in all_raw_rows:
        row = harmonize_row(entity, raw_row)
        op = row.get("operation", "UPSERT").upper()
        reason = validate_row(entity, row, discovered_fields)
        if reason:
            q_row = dict(row)
            q_row["_quarantine_reason"] = reason
            q_row["_source_day"] = day
            q_row["_source_file"] = src_key
            quarantine_rows.append(q_row)
            continue

        pk = make_composite_key(entity, row, discovered_fields[0])
        # Quarantine duplicate key+timestamp+op rows within the same batch
        batch_sig = (pk, row.get("change_timestamp", ""), op)
        if batch_sig in seen_in_batch:
            q_row = dict(row)
            q_row["_quarantine_reason"] = f"DUPLICATE_KEY:{':'.join(pk)}"
            q_row["_source_day"] = day
            q_row["_source_file"] = src_key
            quarantine_rows.append(q_row)
            continue
        seen_in_batch.add(batch_sig)

        if op in {"DELETE", "CANCEL"}:
            if pk in existing_by_pk:
                del existing_by_pk[pk]
                rows_deleted += 1
        else:
            if pk in existing_by_pk:
                rows_updated += 1
            else:
                rows_inserted += 1
            s_row = {c: row.get(c, "") for c in silver_business_cols}
            s_row["_source_day"] = day
            s_row["_source_file"] = src_key
            s_row["_ingest_ts"] = ingest_ts
            existing_by_pk[pk] = s_row

    if quarantine_rows:
        q_fields = discovered_fields + ["_quarantine_reason", "_source_day", "_source_file"]
        q_key = f"quarantine/{entity}/load_day={day}/run_id={run_id}/{entity}_quarantine.csv"
        write_csv_to_s3(bucket, q_key, q_fields, quarantine_rows)
        register_csv_table(
            glue_client=glue,
            database=GLUE_DATABASE,
            table_name=f"quarantine_{entity}",
            s3_location=f"s3://{bucket}/quarantine/{entity}/",
            columns=q_fields,
        )

    final_rows = list(existing_by_pk.values())
    if final_rows or mode == "merge":
        write_csv_to_s3(bucket, silver_key, out_fields, final_rows)
        register_csv_table(
            glue_client=glue,
            database=GLUE_DATABASE,
            table_name=f"silver_{entity}",
            s3_location=f"s3://{bucket}/silver/{entity}/",
            columns=out_fields,
        )
        if entity == "quality_inspection" and final_rows:
            rollup_inspections_to_production(bucket, run_id)

    return {
        "run_id": run_id,
        "load_day": day,
        "entity": entity,
        "source_path": f"s3://{bucket}/{prefix}",
        "target_path": f"s3://{bucket}/{silver_key}",
        "rows_read": rows_read,
        "rows_inserted": rows_inserted,
        "rows_updated": rows_updated,
        "rows_deleted": rows_deleted,
        "rows_written": len(final_rows),
        "rows_quarantined": len(quarantine_rows),
        "status": "SUCCEEDED",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


def append_cdc_audit_table(bucket: str, records: list[dict]) -> None:
    """Append non-empty CDC runs to audit/cdc_reconciliation/data.csv and register Glue table."""
    active = [r for r in records if r.get("status") != "SKIPPED_EMPTY"]
    if not active:
        return
    audit_csv_key = "audit/cdc_reconciliation/cdc_reconciliation.csv"
    try:
        _, existing = read_records_from_s3(bucket, audit_csv_key)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") in {"NoSuchKey", "404"}:
            existing = []
        else:
            raise
    combined = existing + [{c: str(r.get(c, "")) for c in CDC_AUDIT_COLS} for r in active]
    write_csv_to_s3(bucket, audit_csv_key, CDC_AUDIT_COLS, combined)
    register_csv_table(
        glue_client=glue,
        database=GLUE_DATABASE,
        table_name="audit_cdc_reconciliation",
        s3_location=f"s3://{bucket}/audit/cdc_reconciliation/",
        columns=CDC_AUDIT_COLS,
    )


def match_prefix_for_key(key: str) -> tuple[str, str, str, str] | None:
    for day, specs in PIPELINE_SPEC.items():
        for prefix, entity, mode in specs:
            if key.startswith(prefix) and key.lower().endswith((".csv", ".json")):
                return day, prefix, entity, mode
    return None


def lambda_handler(event, context):
    run_id = getattr(
        context, "aws_request_id", datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    )
    audit_records = []
    bucket = DEFAULT_BUCKET

    if isinstance(event, dict) and "Records" in event:
        grouped: dict[tuple[str, str, str, str], list[str]] = {}
        for rec in event.get("Records", []):
            bucket = rec["s3"]["bucket"]["name"]
            key = unquote_plus(rec["s3"]["object"]["key"])
            matched = match_prefix_for_key(key)
            if matched:
                grouped.setdefault(matched, []).append(key)

        for (day, prefix, entity, mode), keys in grouped.items():
            audit_records.append(
                process_prefix(bucket, prefix, day, entity, mode, run_id, specific_keys=keys)
            )
    else:
        load_day = str((event or {}).get("load_day", "all")).strip().lower()
        bucket = (event or {}).get("bucket_name", DEFAULT_BUCKET)
        days = ["day1", "day2", "day3"] if load_day == "all" else [load_day]
        for day in days:
            if day not in PIPELINE_SPEC:
                raise ValueError(f"Unsupported load_day: {day}")
            for prefix, entity, mode in PIPELINE_SPEC[day]:
                audit_records.append(
                    process_prefix(bucket, prefix, day, entity, mode, run_id)
                )

    audit_key = f"audit/bronze_to_silver/run_id={run_id}/summary.json"
    s3.put_object(
        Bucket=bucket,
        Key=audit_key,
        Body=json.dumps(audit_records, indent=2).encode("utf-8"),
        ContentType="application/json",
    )
    append_cdc_audit_table(bucket, audit_records)

    return {
        "statusCode": 200,
        "run_id": run_id,
        "audit_path": f"s3://{bucket}/{audit_key}",
        "summary": audit_records,
    }
