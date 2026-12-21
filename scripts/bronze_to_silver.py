"""AWS Glue 5.1 Bronze-to-Silver ETL job for ABC Motors Data Lake.

Reads CSV files from the Bronze layer (`day1`, `day2`, `day3`), standardizes
columns, quarantines invalid/null-key records, writes/merges Apache Iceberg
tables into the Silver layer (`glue_catalog.<database>.silver_<entity>`), and
records per-entity audit metrics to `audit/bronze_to_silver/`.
"""

import json
import re
import sys
from datetime import datetime, timezone

import boto3
from awsglue.context import GlueContext
from awsglue.job import Job
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F


# Mapping of load_day -> list of (bronze_subpath, silver_entity, write_mode)
PIPELINE_SPEC = {
    "day1": [
        ("bronze/day1/vehicle_master/", "vehicle", "overwrite"),
        ("bronze/day1/model_catalog/", "model_catalog", "overwrite"),
        ("bronze/day1/plant_master/", "plant", "overwrite"),
        ("bronze/day1/dealer_master/", "dealer", "overwrite"),
        ("bronze/day1/calendar/", "calendar", "overwrite"),
        ("bronze/day1/production_orders/", "production", "overwrite"),
        ("bronze/day1/dealer_sales/", "sales", "overwrite"),
    ],
    "day2": [
        ("bronze/day2/production_incremental/", "production", "merge"),
        ("bronze/day2/sales_incremental/", "sales", "merge"),
    ],
    "day3": [
        ("bronze/day3/production_incremental/", "production", "merge"),
        ("bronze/day3/sales_incremental/", "sales", "merge"),
    ],
}


def normalize_col_name(name: str) -> str:
    """Convert raw header names to lowercase snake_case Iceberg-safe names."""
    cleaned = re.sub(r"[^a-z0-9_]+", "_", name.strip().lower()).strip("_")
    return cleaned or "col"


def has_data_files(s3_client, bucket: str, prefix: str) -> bool:
    """Return True if the S3 prefix contains at least one non-empty object."""
    paginator = s3_client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            if not obj["Key"].endswith("/") and obj.get("Size", 0) > 0:
                return True
    return False


def standardize_dataframe(df: DataFrame, source_day: str) -> DataFrame:
    """Normalize column names, trim strings, and attach lineage metadata."""
    seen = {}
    renamed_cols = []
    for raw_col in df.columns:
        base = normalize_col_name(raw_col)
        idx = seen.get(base, 0)
        seen[base] = idx + 1
        final_name = base if idx == 0 else f"{base}_{idx}"
        renamed_cols.append((raw_col, final_name))

    out = df
    for raw_col, final_name in renamed_cols:
        if raw_col != final_name:
            out = out.withColumnRenamed(raw_col, final_name)

    for field in out.schema.fields:
        if field.dataType.simpleString() == "string":
            out = out.withColumn(
                field.name,
                F.when(F.trim(F.col(field.name)) == "", F.lit(None)).otherwise(
                    F.trim(F.col(field.name))
                ),
            )

    return (
        out.withColumn("_source_day", F.lit(source_day))
        .withColumn("_source_file", F.input_file_name())
        .withColumn("_ingest_ts", F.current_timestamp())
    )


def split_valid_and_quarantine(
    df: DataFrame, business_cols: list[str]
) -> tuple[DataFrame, DataFrame, str]:
    """Separate valid records from null-key or all-null rows."""
    if not business_cols:
        return df, df.limit(0), "none"

    key_col = business_cols[0]
    all_null_expr = F.lit(True)
    for col_name in business_cols:
        all_null_expr = all_null_expr & F.col(col_name).isNull()

    invalid_cond = all_null_expr | F.col(key_col).isNull()
    quarantine_df = df.filter(invalid_cond).withColumn(
        "_quarantine_reason",
        F.when(all_null_expr, F.lit("ALL_BUSINESS_COLUMNS_NULL")).otherwise(
            F.lit(f"NULL_PRIMARY_KEY:{key_col}")
        ),
    )
    valid_df = df.filter(~invalid_cond).dropDuplicates(business_cols)

    # Deduplicate by primary key within the batch (keep latest by _source_file)
    win = Window.partitionBy(F.col(key_col)).orderBy(F.col("_source_file").desc())
    valid_df = (
        valid_df.withColumn("_rn", F.row_number().over(win))
        .filter(F.col("_rn") == 1)
        .drop("_rn")
    )
    return valid_df, quarantine_df, key_col


def ensure_database(spark: SparkSession, catalog: str, database: str) -> None:
    spark.sql(f"CREATE NAMESPACE IF NOT EXISTS {catalog}.{database}")


def table_exists(spark: SparkSession, full_table_name: str) -> bool:
    try:
        spark.table(full_table_name)
        return True
    except Exception:
        return False


def write_silver_iceberg(
    spark: SparkSession,
    df: DataFrame,
    full_table_name: str,
    location: str,
    mode: str,
    key_col: str,
) -> None:
    """Create/overwrite or MERGE INTO an Apache Iceberg table in Glue Catalog."""
    exists = table_exists(spark, full_table_name)

    if mode == "overwrite" or not exists:
        (
            df.writeTo(full_table_name)
            .tableProperty("location", location)
            .tableProperty("format-version", "2")
            .using("iceberg")
            .createOrReplace()
        )
        return

    # Incremental MERGE INTO on key_col
    df.createOrReplaceTempView("bronze_batch_updates")
    all_cols = df.columns
    set_clause = ", ".join(f"t.`{c}` = s.`{c}`" for c in all_cols if c != key_col)
    insert_cols = ", ".join(f"`{c}`" for c in all_cols)
    insert_vals = ", ".join(f"s.`{c}`" for c in all_cols)

    merge_sql = f"""
        MERGE INTO {full_table_name} t
        USING bronze_batch_updates s
        ON t.`{key_col}` = s.`{key_col}`
        WHEN MATCHED THEN UPDATE SET {set_clause}
        WHEN NOT MATCHED THEN INSERT ({insert_cols}) VALUES ({insert_vals})
    """
    spark.sql(merge_sql)


def main() -> None:
    args = getResolvedOptions(
        sys.argv,
        ["JOB_NAME", "bucket_name", "database_name", "load_day"],
    )
    bucket = args["bucket_name"]
    database = args["database_name"]
    load_day = args["load_day"].strip().lower()
    job_run_id = args.get("JOB_RUN_ID", datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))

    if load_day == "all":
        days_to_run = ["day1", "day2", "day3"]
    elif load_day in PIPELINE_SPEC:
        days_to_run = [load_day]
    else:
        raise ValueError(f"Unsupported --load_day '{load_day}'. Expected day1, day2, day3, or all.")

    sc = SparkContext()
    glue_context = GlueContext(sc)
    spark = glue_context.spark_session
    job = Job(glue_context)
    job.init(args["JOB_NAME"], args)

    catalog = "glue_catalog"
    ensure_database(spark, catalog, database)

    s3_client = boto3.client("s3")
    audit_records = []

    for day in days_to_run:
        for bronze_prefix, entity, mode in PIPELINE_SPEC[day]:
            source_path = f"s3://{bucket}/{bronze_prefix}"
            silver_location = f"s3://{bucket}/silver/{entity}/"
            target_table = f"{catalog}.{database}.silver_{entity}"

            if not has_data_files(s3_client, bucket, bronze_prefix):
                audit_records.append(
                    {
                        "job_run_id": job_run_id,
                        "load_day": day,
                        "entity": entity,
                        "source_path": source_path,
                        "target_table": target_table,
                        "rows_read": 0,
                        "rows_written": 0,
                        "rows_quarantined": 0,
                        "status": "SKIPPED_EMPTY",
                        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    }
                )
                continue

            raw_df = (
                spark.read.option("header", "true")
                .option("inferSchema", "true")
                .option("mode", "PERMISSIVE")
                .csv(source_path)
            )
            rows_read = raw_df.count()
            standardized_df = standardize_dataframe(raw_df, day)
            business_cols = [
                c
                for c in standardized_df.columns
                if c not in {"_source_day", "_source_file", "_ingest_ts"}
            ]

            valid_df, quarantine_df, key_col = split_valid_and_quarantine(
                standardized_df, business_cols
            )
            rows_quarantined = quarantine_df.count()
            rows_written = valid_df.count()

            if rows_quarantined > 0:
                quarantine_path = f"s3://{bucket}/quarantine/{entity}/load_day={day}/run_id={job_run_id}/"
                quarantine_df.write.mode("append").parquet(quarantine_path)

            if rows_written > 0:
                write_silver_iceberg(
                    spark=spark,
                    df=valid_df,
                    full_table_name=target_table,
                    location=silver_location,
                    mode=mode,
                    key_col=key_col,
                )

            audit_records.append(
                {
                    "job_run_id": job_run_id,
                    "load_day": day,
                    "entity": entity,
                    "source_path": source_path,
                    "target_table": target_table,
                    "rows_read": rows_read,
                    "rows_written": rows_written,
                    "rows_quarantined": rows_quarantined,
                    "status": "SUCCEEDED",
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                }
            )

    audit_key = f"audit/bronze_to_silver/run_id={job_run_id}/summary.json"
    s3_client.put_object(
        Bucket=bucket,
        Key=audit_key,
        Body=json.dumps(audit_records, indent=2).encode("utf-8"),
        ContentType="application/json",
    )
    job.commit()


if __name__ == "__main__":
    main()
