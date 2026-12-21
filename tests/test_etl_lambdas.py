"""Unit tests for Bronze-to-Silver and Silver-to-Gold Lambda ETL handlers."""

import csv
import io
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace


class _StubClientError(Exception):
    def __init__(self, error_response, operation_name):
        super().__init__(str(error_response))
        self.response = error_response
        self.operation_name = operation_name


if "boto3" not in sys.modules:
    sys.modules["boto3"] = SimpleNamespace(client=lambda *_a, **_kw: None)
if "botocore" not in sys.modules:
    sys.modules["botocore"] = types.ModuleType("botocore")
    botocore_exc = types.ModuleType("botocore.exceptions")
    botocore_exc.ClientError = _StubClientError
    sys.modules["botocore.exceptions"] = botocore_exc

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import lambda_bronze_to_silver as b2s  # noqa: E402
import lambda_silver_to_gold as s2g  # noqa: E402


class InMemoryS3:
    def __init__(self):
        self.objects: dict[str, bytes] = {}
        self.exceptions = SimpleNamespace(NoSuchKey=KeyError)

    def put_object(self, Bucket: str, Key: str, Body: bytes, **_kwargs):
        self.objects[Key] = Body

    def get_object(self, Bucket: str, Key: str):
        if Key not in self.objects:
            raise _StubClientError(
                {"Error": {"Code": "NoSuchKey", "Message": "Not Found"}}, "GetObject"
            )
        return {"Body": io.BytesIO(self.objects[Key])}

    def get_paginator(self, _name: str):
        parent = self

        class Paginator:
            def paginate(self, Bucket: str, Prefix: str):
                contents = [
                    {"Key": k, "Size": len(v)}
                    for k, v in sorted(parent.objects.items())
                    if k.startswith(Prefix)
                ]
                return [{"Contents": contents}]

        return Paginator()


class InMemoryGlue:
    def __init__(self):
        self.tables: dict[tuple[str, str], dict] = {}

    def get_table(self, DatabaseName: str, Name: str):
        key = (DatabaseName, Name)
        if key not in self.tables:
            raise _StubClientError(
                {"Error": {"Code": "EntityNotFoundException", "Message": "Not Found"}},
                "GetTable",
            )
        return {"Table": self.tables[key]}

    def create_table(self, DatabaseName: str, TableInput: dict):
        self.tables[(DatabaseName, TableInput["Name"])] = TableInput

    def update_table(self, DatabaseName: str, TableInput: dict):
        self.tables[(DatabaseName, TableInput["Name"])] = TableInput


def parse_csv_bytes(raw: bytes) -> tuple[list[str], list[dict[str, str]]]:
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    return list(reader.fieldnames or []), list(reader)


class TestBronzeSilverGoldPipeline(unittest.TestCase):
    def setUp(self):
        self.mock_s3 = InMemoryS3()
        self.mock_glue = InMemoryGlue()
        b2s.s3 = self.mock_s3
        b2s.glue = self.mock_glue
        s2g.s3 = self.mock_s3
        s2g.glue = self.mock_glue
        self.ctx = SimpleNamespace(aws_request_id="test-run-001")

    def test_exact_gold_schema_cdc_and_quarantine(self):
        self.mock_s3.put_object(
            Bucket="b",
            Key="bronze/day1/calendar/cal.csv",
            Body="date_key,full_date,day,month,quarter,year,week,day_name\n20261003,2026-10-03,3,10,4,2026,40,Saturday\n20261009,2026-10-09,9,10,4,2026,41,Friday\n".encode("utf-8"),
        )
        self.mock_s3.put_object(
            Bucket="b",
            Key="bronze/day1/plant_master/plant.csv",
            Body="plant_code,plant_name,city,state,country,daily_capacity_units\nPL02,Pune Assembly,Pune,Maharashtra,India,220\n".encode("utf-8"),
        )
        self.mock_s3.put_object(
            Bucket="b",
            Key="bronze/day1/dealer_master/dealer.csv",
            Body="dealer_code,dealer_name,region,city,state\nDL02,Western Motors Pune,West,Pune,Maharashtra\n".encode("utf-8"),
        )
        self.mock_s3.put_object(
            Bucket="b",
            Key="bronze/day1/model_catalog/models.csv",
            Body="model_code,model_name,body_type,engine_type,fuel_type\nSED01,Aster,Sedan,1.5L I4,Petrol\n".encode("utf-8"),
        )
        self.mock_s3.put_object(
            Bucket="b",
            Key="bronze/day1/vehicle_master/vehicles.csv",
            Body="vin,model_code,variant,engine_type,fuel_type,model_year\nsynthcar000000001,SED01,Plus,1.5L I4,Petrol,2026\nBAD,SED01,Plus,1.5L I4,Petrol,2026\n".encode("utf-8"),
        )
        self.mock_s3.put_object(
            Bucket="b",
            Key="bronze/day1/production_orders/prod.csv",
            Body=(
                "production_order_id,vin,plant_code,planned_start,planned_completion,actual_start,actual_completion,status,units_produced,standard_hours,actual_hours\n"
                "PO00001,SYNTHCAR000000001,PL02,2026-10-01T08:00:00,2026-10-03T17:00:00,2026-10-01T09:00:00,2026-10-03T16:00:00,Completed,1,16,15.3\n"
            ).encode("utf-8"),
        )
        self.mock_s3.put_object(
            Bucket="b",
            Key="bronze/day1/dealer_sales/sales.csv",
            Body=(
                "invoice_id,invoice_line_no,vin,dealer_code,invoice_date,quantity,gross_sales_amount,discount_amount,net_sales_amount,currency\n"
                "INV00001,1,SYNTHCAR000000001,DL02,2026-10-09,1,1350000,40500.0,1309500.0,INR\n"
                "INV00002,1,SYNTHCAR000000001,DL02,2026-10-09,1,1000,100,999,INR\n"
            ).encode("utf-8"),
        )

        b2s.lambda_handler({"load_day": "day1", "bucket_name": "b"}, self.ctx)
        s2g.lambda_handler({"bucket_name": "b", "targets": ["all"]}, self.ctx)

        self.assertEqual(parse_csv_bytes(self.mock_s3.objects["gold/dimensions/dim_date/Dim_Date.csv"])[0], ["date_key", "full_date", "day", "month", "quarter", "year", "week"])
        self.assertEqual(parse_csv_bytes(self.mock_s3.objects["gold/dimensions/dim_vehicle/Dim_Vehicle.csv"])[0], ["vehicle_key", "vin", "model_code", "model_name", "variant", "fuel_type", "model_year"])
        self.assertEqual(parse_csv_bytes(self.mock_s3.objects["gold/dimensions/dim_plant/Dim_Plant.csv"])[0], ["plant_key", "plant_code", "plant_name", "city", "state", "country", "capacity"])
        self.assertEqual(parse_csv_bytes(self.mock_s3.objects["gold/dimensions/dim_dealer/Dim_Dealer.csv"])[0], ["dealer_key", "dealer_code", "dealer_name", "region", "city", "state"])
        self.assertEqual(parse_csv_bytes(self.mock_s3.objects["gold/dimensions/dim_defect/Dim_Defect.csv"])[0], ["defect_key", "defect_code", "defect_category", "severity", "defect_description"])
        self.assertEqual(parse_csv_bytes(self.mock_s3.objects["gold/facts/fact_production/Fact_Production.csv"])[0], ["date_key", "vehicle_key", "plant_key", "defect_key", "production_order_id", "units_produced", "actual_hours", "rework_hours", "defect_count", "first_pass_flag"])
        self.assertEqual(parse_csv_bytes(self.mock_s3.objects["gold/facts/fact_sales/Fact_Sales.csv"])[0], ["date_key", "vehicle_key", "dealer_key", "invoice_id", "line_no", "units_sold", "gross_amount", "discount_amount", "net_sales_amount"])

        _, sales_q = parse_csv_bytes(self.mock_s3.objects["quarantine/sales/load_day=day1/run_id=test-run-001/sales_quarantine.csv"])
        self.assertEqual(len(sales_q), 1)
        self.assertIn("NET_SALES_MISMATCH", sales_q[0]["_quarantine_reason"])
        self.assertIn(("abc_motors_db", "audit_cdc_reconciliation"), self.mock_glue.tables)

    def test_duplicate_quarantine_json_inspection_and_late_arriving_unknown(self):
        # Seed plant/date/vehicle (missing SYNTHCAR000000099 for late-arriving check)
        self.mock_s3.put_object(
            Bucket="b",
            Key="bronze/day1/calendar/cal.csv",
            Body="date_key,full_date,day,month,quarter,year,week\n20261003,2026-10-03,3,10,4,2026,40\n".encode("utf-8"),
        )
        self.mock_s3.put_object(
            Bucket="b",
            Key="bronze/day1/plant_master/plant.csv",
            Body="plant_code,plant_name,city,state,country,daily_capacity_units\nPL02,Pune Assembly,Pune,Maharashtra,India,220\n".encode("utf-8"),
        )
        self.mock_s3.put_object(
            Bucket="b",
            Key="bronze/day1/vehicle_master/vehicles.csv",
            Body=(
                "vin,model_code,variant,engine_type,fuel_type,model_year\n"
                "SYNTHCAR000000001,SED01,Plus,1.5L I4,Petrol,2026\n"
                "SYNTHCAR000000001,SED01,Plus,1.5L I4,Petrol,2026\n"
            ).encode("utf-8"),
        )
        self.mock_s3.put_object(
            Bucket="b",
            Key="bronze/day1/production_orders/prod.csv",
            Body=(
                "production_order_id,vin,plant_code,planned_start,planned_completion,actual_start,actual_completion,status,units_produced,standard_hours,actual_hours\n"
                "PO00001,SYNTHCAR000000099,PL02,2026-10-01T08:00:00,2026-10-03T17:00:00,2026-10-01T09:00:00,2026-10-03T16:00:00,Completed,1,16,15.3\n"
            ).encode("utf-8"),
        )
        self.mock_s3.put_object(
            Bucket="b",
            Key="bronze/day1/quality_inspection/insp.json",
            Body=(
                '[{"inspection_id":"INS01","vin":"SYNTHCAR000000099","production_order_id":"PO00001","defect_count":1,"defect_code":"ELEC","inspection_outcome":"Fail","rework_hours":1.2},'
                '{"inspection_id":"INS02","vin":"SYNTHCAR000000099","production_order_id":"PO00001","defect_count":1,"defect_code":"NONE","inspection_outcome":"Pass","rework_hours":0.8}]'
            ).encode("utf-8"),
        )

        b2s.lambda_handler({"load_day": "day1", "bucket_name": "b"}, self.ctx)
        _, veh_q = parse_csv_bytes(self.mock_s3.objects["quarantine/vehicle/load_day=day1/run_id=test-run-001/vehicle_quarantine.csv"])
        self.assertEqual(veh_q[0]["_quarantine_reason"], "DUPLICATE_KEY:SYNTHCAR000000001")

        _, silver_prod = parse_csv_bytes(self.mock_s3.objects["silver/production/production_orders.csv"])
        self.assertEqual(silver_prod[0]["defect_count"], "2")
        self.assertEqual(silver_prod[0]["rework_hours"], "2.00")
        self.assertEqual(silver_prod[0]["primary_defect_code"], "ELEC")

        res_gold = s2g.lambda_handler({"bucket_name": "b", "targets": ["all"]}, self.ctx)
        fp_audit = [r for r in res_gold["summary"] if r["target"] == "fact_production"][0]
        self.assertEqual(fp_audit["late_arriving_fk_rows"], 1)
        _, dim_veh = parse_csv_bytes(self.mock_s3.objects["gold/dimensions/dim_vehicle/Dim_Vehicle.csv"])
        self.assertIn("-1", [r["vehicle_key"] for r in dim_veh])


if __name__ == "__main__":
    unittest.main()
