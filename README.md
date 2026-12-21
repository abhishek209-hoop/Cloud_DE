# ABC Motors — Automobile Manufacturing Cloud Data Lake

Serverless AWS Bronze → Silver → Gold data engineering pipeline and Athena analytics warehouse for **ABC Motors** (`ap-south-1`).

## Architecture Overview

- **Storage (`Amazon S3`):** `abc-motors-data-lake-346982419604-ap-south-1-an` (`account-regional` namespace, Block Public Access, Versioning, SSE-S3 + Bucket Key, SSE-C blocked, HTTPS-only `DenyInsecureTransport` policy, ABAC, CloudWatch Server Access Logs encrypted with CMK).
- **Bronze → Silver (`abc-motors-bronze-to-silver`):** S3-triggered (`bronze/*.csv`, `bronze/*.json`) Lambda performing header normalization, schema harmonization (Day 1 vs Day 2/3 CDC), 17-char VIN & business-rule validation, invalid/duplicate quarantine, quality inspection aggregation, and idempotent CDC `INSERT` / `UPDATE` / `DELETE` merges.
- **Silver → Gold (`abc-motors-silver-to-gold`):** S3-triggered (`silver/*.csv`) Lambda building **5 conformed dimensions** (`Dim_Date`, `Dim_Vehicle`, `Dim_Plant`, `Dim_Dealer`, `Dim_Defect`) and **2 fact tables** (`Fact_Production`, `Fact_Sales`) with deterministic surrogate keys and `-1` late-arriving dimension handling.
- **Analytics & Governance (`Amazon Athena` + `Glue Data Catalog` + `EventBridge`):** Workgroup `abc_motors_wg`, catalog database `abc_motors_db`, KPI & reconciliation views, saved queries, and `abc-motors-athena-result-namer` for automated report naming.

## Team Ownership & Branches

| Member | Branch | Responsibility |
| :--- | :--- | :--- |
| [Rohitsunkara14](https://github.com/Rohitsunkara14) | `Rohitsunkara14` | Cloud infrastructure & AWS orchestration |
| [PRABHATHVEMULA](https://github.com/PRABHATHVEMULA) | `PRABHATHVEMULA` | Data ingestion & processing |
| [prasanthrenamgi](https://github.com/prasanthrenamgi) | `prasanthrenamgi` | Reconciliation & business logic |
| [abhishek209-hoop](https://github.com/abhishek209-hoop) | `abhishek209-hoop` | Analytics, testing & integration analytics |
