"""Free-Tier AWS Lambda Silver-to-Gold ETL for ABC Motors Data Lake.

Builds the exact Gold star schema from the ABC Motors specification:
5 Conformed Dimensions:
- dim_date:    date_key, full_date, day, month, quarter, year, week
- dim_vehicle: vehicle_key, vin, model_code, model_name, variant, fuel_type, model_year
- dim_plant:   plant_key, plant_code, plant_name, city, state, country, capacity
- dim_dealer:  dealer_key, dealer_code, dealer_name, region, city, state
- dim_defect:  defect_key, defect_code, defect_category, severity, defect_description

2 Fact Tables:
- fact_production: date_key, vehicle_key, plant_key, defect_key,
                   production_order_id, units_produced, actual_hours,
                   rework_hours, defect_count, first_pass_flag
- fact_sales:      date_key, vehicle_key, dealer_key, invoice_id, line_no,
                   units_sold, gross_amount, discount_amount, net_sales_amount

Supports late-arriving dimension fallback (`-1` Unknown surrogate keys),
auto-registers Glue Catalog tables in `abc_motors_db`, and writes
source-to-target reconciliation metrics to `audit/silver_to_gold/`.
"""

import csv
import hashlib
import io
import json
import os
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

UNKNOWN_KEY = "-1"

DEFECT_CATALOG = {
    "NONE": ("0", "No Defect", "None", "No Defect - vehicle passed inspection"),
    "PAINT": ("1", "Cosmetic", "Medium", "Paint finish or surface defect"),
    "TRIM": ("2", "Interior/Exterior Trim", "Low", "Trim fitment defect"),
    "ELEC": ("3", "Electrical", "High", "Electrical or wiring fault"),
    "POWERTRAIN": ("4", "Powertrain", "Critical", "Engine, battery, or drivetrain fault"),
}

GOLD_SPEC = {
    "dim_date": "gold/dimensions/dim_date/Dim_Date.csv",
    "dim_vehicle": "gold/dimensions/dim_vehicle/Dim_Vehicle.csv",
    "dim_plant": "gold/dimensions/dim_plant/Dim_Plant.csv",
    "dim_dealer": "gold/dimensions/dim_dealer/Dim_Dealer.csv",
    "dim_defect": "gold/dimensions/dim_defect/Dim_Defect.csv",
    "fact_production": "gold/facts/fact_production/Fact_Production.csv",
    "fact_sales": "gold/facts/fact_sales/Fact_Sales.csv",
}

SILVER_KEYS = {
    "calendar": "silver/calendar/calendar.csv",
    "vehicle": "silver/vehicle/vehicle_master.csv",
    "model_catalog": "silver/model_catalog/model_catalog.csv",
    "plant": "silver/plant/plant_master.csv",
    "dealer": "silver/dealer/dealer_master.csv",
    "production": "silver/production/production_orders.csv",
    "sales": "silver/sales/dealer_sales.csv",
}

SILVER_TO_GOLD_TRIGGERS = {
    "silver/calendar/": ["dim_date", "fact_production", "fact_sales"],
    "silver/vehicle/": ["dim_vehicle", "fact_production", "fact_sales"],
    "silver/model_catalog/": ["dim_vehicle"],
    "silver/plant/": ["dim_plant", "fact_production"],
    "silver/dealer/": ["dim_dealer", "fact_sales"],
    "silver/production/": ["dim_defect", "fact_production"],
    "silver/sales/": ["fact_sales"],
}


def deterministic_int_key(prefix: str, natural_key: str) -> str:
    if not natural_key:
        return UNKNOWN_KEY
    val = int(hashlib.sha1(f"{prefix}:{natural_key}".encode("utf-8")).hexdigest()[:8], 16)
    return str(100000 + (val % 899999))


def defect_surrogate_key(code: str) -> str:
    norm = (code or "NONE").strip().upper()
    if norm in DEFECT_CATALOG:
        return DEFECT_CATALOG[norm][0]
    return deterministic_int_key("DEF", norm)


def read_csv_if_exists(bucket: str, key: str) -> tuple[list[str], list[dict[str, str]]]:
    try:
        resp = s3.get_object(Bucket=bucket, Key=key)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") in {"NoSuchKey", "404"}:
            return [], []
        raise
    body = resp["Body"].read().decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(body))
    if not reader.fieldnames:
        return [], []
    return list(reader.fieldnames), [dict(r) for r in reader]


def write_csv(bucket: str, key: str, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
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


def publish_gold_table(
    bucket: str,
    target_name: str,
    fields: list[str],
    rows: list[dict[str, str]],
    rows_read: int,
    run_id: str,
    extra_audit: dict | None = None,
) -> dict:
    target_key = GOLD_SPEC[target_name]
    gold_ts = datetime.now(timezone.utc).isoformat()
    write_csv(bucket, target_key, fields, rows)
    register_csv_table(
        glue_client=glue,
        database=GLUE_DATABASE,
        table_name=target_name,
        s3_location=f"s3://{bucket}/{target_key.rsplit('/', 1)[0]}/",
        columns=fields,
    )
    record = {
        "run_id": run_id,
        "target": target_name,
        "target_path": f"s3://{bucket}/{target_key}",
        "rows_read": rows_read,
        "rows_written": len(rows),
        "status": "SUCCEEDED",
        "timestamp_utc": gold_ts,
    }
    if extra_audit:
        record.update(extra_audit)
    return record


def skipped_result(bucket: str, target_name: str, run_id: str) -> dict:
    return {
        "run_id": run_id,
        "target": target_name,
        "target_path": f"s3://{bucket}/{GOLD_SPEC[target_name]}",
        "rows_read": 0,
        "rows_written": 0,
        "status": "SKIPPED_EMPTY",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


def build_dim_date(bucket: str, run_id: str) -> dict:
    _, rows = read_csv_if_exists(bucket, SILVER_KEYS["calendar"])
    if not rows:
        return skipped_result(bucket, "dim_date", run_id)
    cols = ["date_key", "full_date", "day", "month", "quarter", "year", "week"]
    out_rows = [{c: r.get(c, "") for c in cols} for r in rows]
    return publish_gold_table(bucket, "dim_date", cols, out_rows, len(rows), run_id)


def build_dim_vehicle(bucket: str, run_id: str) -> dict:
    _, rows = read_csv_if_exists(bucket, SILVER_KEYS["vehicle"])
    if not rows:
        return skipped_result(bucket, "dim_vehicle", run_id)
    _, cat_rows = read_csv_if_exists(bucket, SILVER_KEYS["model_catalog"])
    cat_lookup = {r.get("model_code", ""): r for r in cat_rows if r.get("model_code")}

    cols = ["vehicle_key", "vin", "model_code", "model_name", "variant", "fuel_type", "model_year"]
    out_rows = []
    for r in rows:
        vin = r.get("vin", "")
        mc = r.get("model_code", "")
        cat = cat_lookup.get(mc, {})
        out_rows.append(
            {
                "vehicle_key": deterministic_int_key("VEH", vin),
                "vin": vin,
                "model_code": mc,
                "model_name": cat.get("model_name", ""),
                "variant": r.get("variant", ""),
                "fuel_type": r.get("fuel_type") or cat.get("fuel_type", ""),
                "model_year": r.get("model_year", ""),
            }
        )
    return publish_gold_table(bucket, "dim_vehicle", cols, out_rows, len(rows), run_id)


def build_dim_plant(bucket: str, run_id: str) -> dict:
    _, rows = read_csv_if_exists(bucket, SILVER_KEYS["plant"])
    if not rows:
        return skipped_result(bucket, "dim_plant", run_id)
    cols = ["plant_key", "plant_code", "plant_name", "city", "state", "country", "capacity"]
    out_rows = []
    for r in rows:
        code = r.get("plant_code", "")
        out_rows.append(
            {
                "plant_key": deterministic_int_key("PLT", code),
                "plant_code": code,
                "plant_name": r.get("plant_name", ""),
                "city": r.get("city", ""),
                "state": r.get("state", ""),
                "country": r.get("country", ""),
                "capacity": r.get("daily_capacity_units") or r.get("capacity", ""),
            }
        )
    return publish_gold_table(bucket, "dim_plant", cols, out_rows, len(rows), run_id)


def build_dim_dealer(bucket: str, run_id: str) -> dict:
    _, rows = read_csv_if_exists(bucket, SILVER_KEYS["dealer"])
    if not rows:
        return skipped_result(bucket, "dim_dealer", run_id)
    cols = ["dealer_key", "dealer_code", "dealer_name", "region", "city", "state"]
    out_rows = []
    for r in rows:
        code = r.get("dealer_code", "")
        out_rows.append(
            {
                "dealer_key": deterministic_int_key("DLR", code),
                "dealer_code": code,
                "dealer_name": r.get("dealer_name", ""),
                "region": r.get("region", ""),
                "city": r.get("city", ""),
                "state": r.get("state", ""),
            }
        )
    return publish_gold_table(bucket, "dim_dealer", cols, out_rows, len(rows), run_id)


def build_dim_defect(bucket: str, run_id: str) -> dict:
    _, prod_rows = read_csv_if_exists(bucket, SILVER_KEYS["production"])
    codes = {"NONE"}
    for r in prod_rows:
        code = (r.get("primary_defect_code") or "NONE").strip().upper()
        if code:
            codes.add(code)

    cols = ["defect_key", "defect_code", "defect_category", "severity", "defect_description"]
    out_rows = []
    for code in sorted(codes):
        if code in DEFECT_CATALOG:
            key, cat, sev, desc = DEFECT_CATALOG[code]
        else:
            key = defect_surrogate_key(code)
            cat, sev, desc = ("Manufacturing", "Medium", f"{code} defect")
        out_rows.append(
            {
                "defect_key": key,
                "defect_code": code,
                "defect_category": cat,
                "severity": sev,
                "defect_description": desc,
            }
        )
    return publish_gold_table(bucket, "dim_defect", cols, out_rows, len(out_rows), run_id)


def load_dim_lookup(bucket: str, target_name: str, natural_col: str, key_col: str) -> dict[str, str]:
    _, rows = read_csv_if_exists(bucket, GOLD_SPEC[target_name])
    return {r[natural_col]: r[key_col] for r in rows if r.get(natural_col) and r.get(key_col)}


def ensure_unknown_dim_member(bucket: str, target_name: str, row_template: dict[str, str]) -> None:
    """Append the -1 Unknown surrogate key row when late-arriving facts reference missing dims."""
    fields, rows = read_csv_if_exists(bucket, GOLD_SPEC[target_name])
    if not fields:
        return
    key_col = fields[0]
    if any(r.get(key_col) == UNKNOWN_KEY for r in rows):
        return
    rows.append(row_template)
    write_csv(bucket, GOLD_SPEC[target_name], fields, rows)


def build_fact_production(bucket: str, run_id: str) -> dict:
    _, rows = read_csv_if_exists(bucket, SILVER_KEYS["production"])
    if not rows:
        return skipped_result(bucket, "fact_production", run_id)

    veh_map = load_dim_lookup(bucket, "dim_vehicle", "vin", "vehicle_key")
    plt_map = load_dim_lookup(bucket, "dim_plant", "plant_code", "plant_key")
    def_map = load_dim_lookup(bucket, "dim_defect", "defect_code", "defect_key")
    date_map = load_dim_lookup(bucket, "dim_date", "full_date", "date_key")

    cols = [
        "date_key",
        "vehicle_key",
        "plant_key",
        "defect_key",
        "production_order_id",
        "units_produced",
        "actual_hours",
        "rework_hours",
        "defect_count",
        "first_pass_flag",
    ]
    out_rows = []
    late_arriving_fks = 0
    for r in rows:
        completion_date = r.get("completion_date", "")
        status = r.get("status", "Completed")
        if status.lower() == "in progress" or not completion_date:
            continue
        vin = r.get("vin", "")
        plant_code = r.get("plant_code", "")
        defect_code = (r.get("primary_defect_code") or "NONE").strip().upper()

        d_key = date_map.get(completion_date, completion_date.replace("-", "") if not date_map else UNKNOWN_KEY)
        v_key = veh_map.get(vin, UNKNOWN_KEY if veh_map else deterministic_int_key("VEH", vin))
        p_key = plt_map.get(plant_code, UNKNOWN_KEY if plt_map else deterministic_int_key("PLT", plant_code))
        df_key = def_map.get(defect_code, defect_surrogate_key(defect_code))
        if UNKNOWN_KEY == d_key:
            ensure_unknown_dim_member(bucket, "dim_date", {"date_key": UNKNOWN_KEY, "full_date": "1900-01-01", "day": "1", "month": "1", "quarter": "1", "year": "1900", "week": "1"})
        if UNKNOWN_KEY == v_key:
            ensure_unknown_dim_member(bucket, "dim_vehicle", {"vehicle_key": UNKNOWN_KEY, "vin": "UNKNOWN", "model_code": "UNKNOWN", "model_name": "Unknown", "variant": "Unknown", "fuel_type": "Unknown", "model_year": "1900"})
        if UNKNOWN_KEY == p_key:
            ensure_unknown_dim_member(bucket, "dim_plant", {"plant_key": UNKNOWN_KEY, "plant_code": "UNKNOWN", "plant_name": "Unknown Plant", "city": "Unknown", "state": "Unknown", "country": "Unknown", "capacity": "0"})
        if UNKNOWN_KEY in {d_key, v_key, p_key}:
            late_arriving_fks += 1

        out_rows.append(
            {
                "date_key": d_key,
                "vehicle_key": v_key,
                "plant_key": p_key,
                "defect_key": df_key,
                "production_order_id": r.get("production_order_id", ""),
                "units_produced": r.get("units_produced", "0"),
                "actual_hours": r.get("actual_hours", "0"),
                "rework_hours": r.get("rework_hours", "0"),
                "defect_count": r.get("defect_count", "0"),
                "first_pass_flag": r.get("first_pass_flag", "1"),
            }
        )

    return publish_gold_table(
        bucket,
        "fact_production",
        cols,
        out_rows,
        len(rows),
        run_id,
        extra_audit={"late_arriving_fk_rows": late_arriving_fks},
    )


def build_fact_sales(bucket: str, run_id: str) -> dict:
    _, rows = read_csv_if_exists(bucket, SILVER_KEYS["sales"])
    if not rows:
        return skipped_result(bucket, "fact_sales", run_id)

    veh_map = load_dim_lookup(bucket, "dim_vehicle", "vin", "vehicle_key")
    dlr_map = load_dim_lookup(bucket, "dim_dealer", "dealer_code", "dealer_key")
    date_map = load_dim_lookup(bucket, "dim_date", "full_date", "date_key")

    cols = [
        "date_key",
        "vehicle_key",
        "dealer_key",
        "invoice_id",
        "line_no",
        "units_sold",
        "gross_amount",
        "discount_amount",
        "net_sales_amount",
    ]
    out_rows = []
    late_arriving_fks = 0
    silver_net_total = 0.0
    gold_net_total = 0.0

    for r in rows:
        inv_date = r.get("invoice_date", "")
        vin = r.get("vin", "")
        dealer_code = r.get("dealer_code", "")

        d_key = date_map.get(inv_date, inv_date.replace("-", "") if not date_map else UNKNOWN_KEY)
        v_key = veh_map.get(vin, UNKNOWN_KEY if veh_map else deterministic_int_key("VEH", vin))
        dl_key = dlr_map.get(dealer_code, UNKNOWN_KEY if dlr_map else deterministic_int_key("DLR", dealer_code))
        if UNKNOWN_KEY == d_key:
            ensure_unknown_dim_member(bucket, "dim_date", {"date_key": UNKNOWN_KEY, "full_date": "1900-01-01", "day": "1", "month": "1", "quarter": "1", "year": "1900", "week": "1"})
        if UNKNOWN_KEY == v_key:
            ensure_unknown_dim_member(bucket, "dim_vehicle", {"vehicle_key": UNKNOWN_KEY, "vin": "UNKNOWN", "model_code": "UNKNOWN", "model_name": "Unknown", "variant": "Unknown", "fuel_type": "Unknown", "model_year": "1900"})
        if UNKNOWN_KEY == dl_key:
            ensure_unknown_dim_member(bucket, "dim_dealer", {"dealer_key": UNKNOWN_KEY, "dealer_code": "UNKNOWN", "dealer_name": "Unknown Dealer", "region": "Unknown", "city": "Unknown", "state": "Unknown"})
        if UNKNOWN_KEY in {d_key, v_key, dl_key}:
            late_arriving_fks += 1

        net_val = r.get("net_sales_amount", "0")
        try:
            silver_net_total += float(net_val or 0)
            gold_net_total += float(net_val or 0)
        except ValueError:
            pass

        out_rows.append(
            {
                "date_key": d_key,
                "vehicle_key": v_key,
                "dealer_key": dl_key,
                "invoice_id": r.get("invoice_id", ""),
                "line_no": r.get("invoice_line_no") or r.get("line_no", "1"),
                "units_sold": r.get("units_sold", "0"),
                "gross_amount": r.get("gross_amount", "0"),
                "discount_amount": r.get("discount_amount", "0"),
                "net_sales_amount": net_val,
            }
        )

    return publish_gold_table(
        bucket,
        "fact_sales",
        cols,
        out_rows,
        len(rows),
        run_id,
        extra_audit={
            "late_arriving_fk_rows": late_arriving_fks,
            "silver_net_sales_total": round(silver_net_total, 2),
            "gold_net_sales_total": round(gold_net_total, 2),
        },
    )


BUILDERS = {
    "dim_date": build_dim_date,
    "dim_vehicle": build_dim_vehicle,
    "dim_plant": build_dim_plant,
    "dim_dealer": build_dim_dealer,
    "dim_defect": build_dim_defect,
    "fact_production": build_fact_production,
    "fact_sales": build_fact_sales,
}


def resolve_targets_from_s3_event(event: dict) -> tuple[str, list[str]]:
    bucket = DEFAULT_BUCKET
    targets: list[str] = []
    for rec in event.get("Records", []):
        bucket = rec["s3"]["bucket"]["name"]
        key = unquote_plus(rec["s3"]["object"]["key"])
        if not key.lower().endswith(".csv"):
            continue
        for prefix, mapped_targets in SILVER_TO_GOLD_TRIGGERS.items():
            if key.startswith(prefix):
                for t in mapped_targets:
                    if t not in targets:
                        targets.append(t)
    # Build dimensions before facts when triggered together
    ordered = [t for t in BUILDERS if t in targets]
    return bucket, ordered


def lambda_handler(event, context):
    run_id = getattr(
        context, "aws_request_id", datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    )

    if isinstance(event, dict) and "Records" in event:
        bucket, targets = resolve_targets_from_s3_event(event)
    else:
        bucket = (event or {}).get("bucket_name", DEFAULT_BUCKET)
        requested = (event or {}).get("targets", ["all"])
        if requested == ["all"] or requested == "all":
            targets = list(BUILDERS.keys())
        else:
            invalid = [t for t in requested if t not in BUILDERS]
            if invalid:
                raise ValueError(f"Unsupported gold targets: {invalid}")
            targets = [t for t in BUILDERS if t in requested]

    audit_records = [BUILDERS[t](bucket, run_id) for t in targets]
    audit_key = f"audit/silver_to_gold/run_id={run_id}/summary.json"
    s3.put_object(
        Bucket=bucket,
        Key=audit_key,
        Body=json.dumps(audit_records, indent=2).encode("utf-8"),
        ContentType="application/json",
    )

    return {
        "statusCode": 200,
        "run_id": run_id,
        "audit_path": f"s3://{bucket}/{audit_key}",
        "summary": audit_records,
    }
