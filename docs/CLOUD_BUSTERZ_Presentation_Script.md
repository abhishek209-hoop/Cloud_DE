# Team CLOUD BUSTERZ — 22-Minute Hackathon Presentation & Demo Script

**Total Duration:** ~22 minutes (18 min presentation + live demo, ~4 min Q&A buffer — fits cleanly inside 20–25 min)  
**Deck:** `docs/ABC_Motors_Cloud_Busterz_Hackathon.pptx`

---

## Pre-Demo Browser & Window Setup (Before Joining the Call)

1. **PowerPoint:** `docs/ABC_Motors_Cloud_Busterz_Hackathon.pptx` (Full-Screen Presenter View)
2. **GitHub Repo:** `https://github.com/Rohitsunkara14/HCL_Ai_Cloud_Engineer` (showing `main` + 4 member branches)
3. **AWS Console (`ap-south-1`, Account `346982419604`):**
   - S3 Bucket `abc-motors-data-lake-346982419604-ap-south-1-an` (Permissions, Properties, `bronze/`, `silver/`, `gold/`, `quarantine/`, `audit/`)
   - AWS Lambda (`abc-motors-bronze-to-silver`, `abc-motors-silver-to-gold`, `abc-motors-athena-result-namer`)
   - Amazon Athena (`abc_motors_wg` workgroup, `abc_motors_db` database, **Saved queries** tab)
4. **Power BI:** `powerbi/ABC_Motors_Executive.pbip` open in Power BI Desktop (plus `powerbi/abc_motors_powerbi_dashboard.html` open in browser as fast backup)
5. **VS Code:** `scripts/lambda_bronze_to_silver.py`, `scripts/lambda_silver_to_gold.py`, `tests/test_etl_lambdas.py`

---

## Timeline Overview

| Time | Speaker | Slides | Focus & Live Screen Action |
| :--- | :--- | :--- | :--- |
| **0:00 – 5:00** (5 min) | **ROHIT** (`Rohitsunkara14`) | Slides **1, 2, 3, 4, 8** | Intro, Problem, AWS Architecture, Git Workflow, Security (show S3 + EventBridge + GitHub) |
| **5:00 – 10:00** (5 min) | **PRABHATH** (`PRABHATHVEMULA`) | Slides **6, 9** *(part)* | Bronze→Silver Ingestion, Data Quality, Quarantine, JSON Rollup, Lambda vs Glue Defense |
| **10:00 – 14:30** (4.5 min) | **PRASANTH** (`prasanthrenamgi`) | Slides **5, 7, 10** *(part)* | Gold 5 Dims + 2 Facts, Surrogate Keys + `-1`, Day 1–3 CDC Reconciliation & Typo Catch |
| **14:30 – 19:00** (4.5 min) | **ABHISHEK** (`abhishek209-hoop`) | Slides **10, 11, 12** | Athena Views & Result Namer, Live KPI Walkthrough, Power BI Demo, Tests & Future Scope |
| **19:00 – 22:30** (3.5 min) | **ALL** (assigned per topic) | Q&A | Judge Questions & Alternatives Defense |

---

## Part 1: ROHIT — Intro, Architecture, Git Flow & Security (0:00 – 5:00)

### What to Show
- **0:00 – 2:30:** Slides **1, 2, 3**
- **2:30 – 3:30:** Slide **4** → Alt-tab to **GitHub Repo** (`branches` dropdown showing `Rohitsunkara14`, `PRABHATHVEMULA`, `prasanthrenamgi`, `abhishek209-hoop`)
- **3:30 – 5:00:** Slide **8** → Alt-tab to **AWS S3 Console** (`abc-motors-data-lake-346982419604-ap-south-1-an` → **Permissions** tab showing Block Public Access & `DenyInsecureTransport`, then **Properties** showing Event Notifications)

### Script
> **Slide 1:** "Good afternoon, everyone. We are Team **CLOUD BUSTERZ** — Rohit, Prabhath, Prasanth, and Abhishek. Today we'll present our live, serverless AWS Cloud Data Engineering & BI platform built for **ABC Motors** in `ap-south-1`."
>
> **Slide 2:** "Starting with the problem statement: ABC Motors manufactures vehicles across two assembly plants — Chennai (`PL01`) and Pune (`PL02`) — and sells through three regional dealerships (`DL01` South, `DL02` West, `DL03` North). They generate CSV master files, CDC production orders, JSON quality inspections, and dealer sales invoices across Day 1, Day 2, and Day 3 batches. Without a governed pipeline, in-progress orders pollute completed production KPIs, cancellations corrupt revenue, and bad VINs break downstream reporting."
>
> **Slide 3:** "Here is our live deployed architecture in AWS `ap-south-1`. Everything is 100% event-driven — zero manual triggers. When Day 1, 2, or 3 CSV or JSON files land in `bronze/`, an S3 event notification invokes our `abc-motors-bronze-to-silver` Lambda. It cleans, harmonizes schemas, quarantines bad/duplicate rows into `quarantine/`, logs CDC metrics into `audit/`, and writes Silver files while auto-updating the Glue Data Catalog. Writing to `silver/` automatically triggers `abc-motors-silver-to-gold`, which builds our 5 conformed dimensions and 2 fact tables in `gold/`. Finally, Amazon Athena queries those tables through workgroup `abc_motors_wg`, an EventBridge rule triggers `abc-motors-athena-result-namer` to name reports cleanly, and Power BI consumes the Gold star schema."
>
> **Slide 4 *(switch briefly to GitHub)*:** "Here is our team's Git workflow on `Rohitsunkara14/HCL_Ai_Cloud_Engineer`. We initialized `main` with `.gitignore` and `README.md`, and each member owns an isolated branch off `main` — mine (`Rohitsunkara14`) for `infra/aws_setup.ps1` and architecture docs, Prabhath for Bronze-to-Silver ingestion, Prasanth for Gold modeling and reconciliation, and Abhishek for Athena KPIs, testing, and Power BI."
>
> **Slide 8 *(switch briefly to S3 Permissions & Properties)*:** "On security, we built controls from Day 0: `--bucket-namespace account-regional` prevents bucket squatting, all 4 Block Public Access settings are enabled, ACLs are disabled with `BucketOwnerEnforced`, Versioning and ABAC are active, SSE-S3 with Bucket Keys is enforced while blocking external SSE-C keys, and `DenyInsecureTransport` enforces TLS-only traffic. S3 server access logs flow into CloudWatch encrypted with a Customer Managed KMS Key scoped by `EncryptionContext`, and each Lambda has its own least-privilege IAM role. Now Prabhath will cover ingestion and data quality."

---

## Part 2: PRABHATH — Bronze→Silver Ingestion, Quality, Quarantine & Compute Choice (5:00 – 10:00)

### What to Show
- **5:00 – 7:30:** Slide **6** → Open **VS Code** (`scripts/lambda_bronze_to_silver.py`) highlighting `harmonize_row()`, `validate_row()`, and `rollup_inspections_to_production()`.
- **7:30 – 8:30:** Switch to **S3 Console** (`bronze/`, `silver/`, `quarantine/`) — explain why `quarantine/` is clean and reference the live negative test.
- **8:30 – 10:00:** Slide **9** (Lambda vs Glue/Spark, OpenCSVSerde vs Iceberg/Parquet, S3 Events vs Airflow).

### Script
> **Slide 6 *(start on slide, then briefly show `lambda_bronze_to_silver.py`)*:** "Thanks, Rohit. I handled Data Ingestion & Bronze-to-Silver processing. Looking at our Day 1 vs Day 2/3 source files, we faced real-world schema evolution: Day 1 `dealer_sales.csv` uses `quantity` and `gross_sales_amount`, whereas Day 2 and Day 3 incremental files use `units_sold` and `gross_amount`, plus CDC columns (`batch_id`, `change_timestamp`, `operation`). Similarly, Day 1 `production_orders_cdc.csv` has `actual_completion` timestamps and `In Progress` orders, while Day 2/3 bring `completion_date`, `rework_hours`, `defect_count`, and `primary_defect_code`."
>
> "In `harmonize_row()`, our Bronze-to-Silver Lambda unifies these schemas, normalizes VINs (uppercase, strip whitespace), and derives Silver enrichment columns like `cycle_time_hours` (`55.00` hours) and `sales_realization_pct`. We also added `.json` S3 trigger support (`BronzeJsonToSilverLambda`) so Quality Inspection JSON feeds are retained at inspection grain in Silver and aggregated at `(production_order_id, vin)` grain into `silver/production/`—avoiding duplicated production measures."
>
> "In `validate_row()`, every record passes 7 checks: 17-character alphanumeric VINs, non-null composite keys, blank-row rejection, duplicate key detection (`DUPLICATE_KEY`), `Net_Sales_Amount = Gross_Amount - Discount_Amount` verification (`NET_SALES_MISMATCH`), non-negative numeric checks, and `First_Pass_Flag` consistency."
>
> *(Show S3 `quarantine/`)* "When you look at `quarantine/` right now, it is empty because all 154 rows across the Day 1–3 CSVs passed every rule. To prove quarantine works end-to-end in AWS, we uploaded a negative-test CSV with `BAD_VIN` and `1000 - 100 != 999`; the S3 trigger immediately routed both rows to `quarantine/sales/.../sales_quarantine.csv` while keeping `Fact_Sales` untouched at 15 rows."
>
> **Slide 9:** "Why **AWS Lambda (Python 3.13, ARM64)** instead of **AWS Glue PySpark or EMR**? First, AWS Glue ETL returned `AccessDeniedException` on this Free Tier account plan; second, for MB-scale daily CDC batches, Lambda runs in ~550 ms at zero idle cost. Still, we already built and uploaded `scripts/bronze_to_silver.py` for **Glue 5.1 + Apache Iceberg** so migrating to TB-scale is turnkey on a Paid Plan. Over to Prasanth for Gold modeling and reconciliation."

---

## Part 3: PRASANTH — Gold Star Schema, CDC Merges & Reconciliation (10:00 – 14:30)

### What to Show
- **10:00 – 11:30:** Slide **5** → Briefly show **S3 `gold/dimensions/` & `gold/facts/`** (`Dim_Date.csv`..`Dim_Defect.csv`, `Fact_Production.csv`, `Fact_Sales.csv`).
- **11:30 – 13:15:** Slide **7** → Briefly open **`audit/cdc_reconciliation/cdc_reconciliation.csv`**.
- **13:15 – 14:30:** Slide **10** *(Deterministic Surrogate Keys & `-1` Late-Arriving Dimensions)*.

### Script
> **Slide 5 *(with brief S3 Gold view)*:** "Thanks, Prabhath. I owned the Silver-to-Gold dimensional model, business logic, and reconciliation. Every Gold file and column matches the case-study Word document word-for-word: 5 conformed dimensions (`Dim_Date.csv`, `Dim_Vehicle.csv` enriched with `model_catalog`, `Dim_Plant.csv` exposing `capacity`, `Dim_Dealer.csv`, and `Dim_Defect.csv` with `0 = NONE / No Defect` and `1 = PAINT`) and 2 lean fact tables (`Fact_Production.csv` and `Fact_Sales.csv` with `line_no`)."
>
> **Slide 10 (Modeling):** "Why deterministic SHA1-based integer surrogate keys instead of auto-incrementing IDs? Auto-increment requires a stateful database and breaks idempotency on reruns. Deterministic keys guarantee identical surrogate IDs every time a batch reruns with zero external state DB. And for late-arriving dimensions, unmatched natural keys resolve to `-1` (`UNKNOWN`) and auto-materialize the `-1` dimension row so inner joins never drop facts."
>
> **Slide 7:** "For CDC reconciliation: on Day 1, `production_orders_cdc.csv` had 20 rows, with 2 `In Progress` (`PO00019`, `PO00020`), so Silver kept 20 while Gold started with **18** completed rows. On Day 2, those 2 completed (`+2`) and `PO00006` updated with a `PAINT` defect (`1.5` rework hrs), giving **20**. On Day 3, 2 updated and `PO00018` deleted, giving **19**."
>
> "For Sales: Day 1 started with **13** invoices. Day 2 added 2, updated 1, and deleted `INV00008`, giving **14**. Day 3 added 2, updated 1, and deleted `INV00010`, giving **15** active sales lines. Note that `README_Day3.txt` had a typo saying '14 sales', whereas `13 + 2 - 1 + 2 - 1 = 15`. Our Athena `vw_reconciliation` proves Silver and Gold match 100%: **19 = 19** production, **15 = 15** sales, and **₹22,059,000 = ₹22,059,000** Net Sales. Over to Abhishek."

---

## Part 4: ABHISHEK — Athena, Result Namer, KPIs, Power BI & Future Scope (14:30 – 19:00)

### What to Show
- **14:30 – 15:45:** Slide **10** *(rows 2 & 3)* → Switch to **Athena Console** (`abc_motors_wg` → **Saved queries** tab + S3 `audit/athena_results/`).
- **15:45 – 17:45:** Slide **11** → Switch to **Power BI Desktop** (`ABC_Motors_Executive.pbip`) or the **Interactive HTML BI Dashboard**, clicking **Plant** and **Region** slicers live.
- **17:45 – 19:00:** Slide **12** → Flash **VS Code** (`tests/test_etl_lambdas.py` — `Ran 2 tests ... OK`) and wrap up on Future Scope.

### Script
> **Slide 10 *(show Athena Saved Queries + `audit/athena_results/`)*:** "Thanks, Prasanth. I built the analytics serving layer, automated testing, and Power BI dashboards. Our shared `glue_catalog_helper.py` auto-registers all 14+ external tables in `abc_motors_db`. In Athena workgroup `abc_motors_wg` — guarded by a `1 GB` scan limit — we created 4 views and 6 Saved Queries. To solve Athena's native `<QueryExecutionId>.csv` UUID naming, our EventBridge rule (`AthenaQuerySucceededAbcMotorsWg`) invokes `abc-motors-athena-result-namer` on succeeded queries and outputs clean report filenames in `audit/athena_results/`."
>
> **Slide 11 *(switch to Power BI `.pbip` / Interactive Dashboard and click slicers)*:** "We packaged 17 Core KPI DAX measures inside a version-controlled `.pbip` project (`ABC_Motors_Executive.pbip` using TMDL + PBIR) alongside an interactive HTML dashboard. Here are the business insights:"
> - "Across **19** completed vehicles, **First-Pass Yield is 84.21%** (`26.32` defects/100, `17.13` avg hours). **Pune (`PL02`) is our benchmark at 100% FPY and 0 defects** (`16.50` hrs), while **Chennai (`PL01`) drops to 66.67% FPY** (`55.56` defects/100, `17.82` hrs) — all 3 rework orders are `PAINT` defects."
> - "On Sales: **15 vehicles sold** generated **₹22.06M Net Revenue** (`₹1.47M` ASP, `3.04%` discount). **South (`DL01`)** leads at **₹8.55M** with lowest discounts (`2.0%–2.8%`), while **North (`DL03`)** gives `4.0%–4.37%`. Average **Lead Time** is **9.67 days** (`5–17` days)."
>
> **Slide 12 *(briefly show `test_etl_lambdas.py`)*:** "Our unit tests pass `2/2` (`test_etl_lambdas.py`). For **Future Scope**: Phase 1 upgrades to a Paid Plan to run our staged `bronze_to_silver.py` on **Glue 5.1 + Apache Iceberg**; Phase 2 adds **Kinesis/IoT** real-time paint-shop alerts; Phase 3 adds **SQS DLQs, CloudWatch Alarms, S3 Lifecycle rules, and GitHub Actions CI/CD**; and Phase 4 adds **SageMaker** predictive defect modeling and **Power BI Service** auto-refresh with dealership RLS. Thank you — we're ready for questions!"

---

## Judge Q&A Rapid-Defense Cheat Sheet (19:00 – 22:30)

1. **"Why Lambda instead of Glue / Spark?"** *(Prabhath/Rohit)* — Glue ETL returned `AccessDeniedException` on the Free Tier plan; Lambda executes in ~550 ms at `$0` idle cost, and `scripts/bronze_to_silver.py` (Glue 5.1 Iceberg) is already built in S3 for TB-scale.
2. **"Why CSV/OpenCSVSerde instead of Parquet/Iceberg?"** *(Prasanth/Abhishek)* — Zero external dependency & Free-Tier native today; quoted-comma safe; Iceberg/Parquet upgrade path cuts Athena scans 80–90% at scale.
3. **"How do you handle duplicate or out-of-order CDC records?"** *(Prabhath/Prasanth)* — Sorted by `change_timestamp`, same-batch duplicates quarantined as `DUPLICATE_KEY`, composite-key idempotent merges on `(production_order_id, vin)` and `(invoice_id, invoice_line_no)`.
4. **"What if a fact arrives before its dimension?"** *(Prasanth)* — Resolves to `-1` (`UNKNOWN`), auto-inserts the `-1` dimension row, and flags `late_arriving_fk_rows` in `audit/silver_to_gold/`.
5. **"Why is `quarantine/` empty?"** *(Prabhath)* — All 154 provided rows are valid; live negative test (`BAD_VIN`, `NET_SALES_MISMATCH`) verified automatic routing to `quarantine/sales/...` in ~2s.
6. **"Why `.pbip` instead of `.pbix`?"** *(Abhishek)* — `.pbip` (TMDL + PBIR) is clean, Git-diffable, and reviewable per PR instead of a binary blob.
