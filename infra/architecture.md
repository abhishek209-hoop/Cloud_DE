# Cloud Infrastructure & AWS Orchestration

## Core AWS Resources (`ap-south-1`)

1. **S3 Data Lake Bucket (`abc-motors-data-lake-<account>-ap-south-1-an`)**
   - Created in `--bucket-namespace account-regional`
   - Public Access Block enabled (all 4 controls), `BucketOwnerEnforced`
   - Versioning `Enabled`, SSE-S3 (`AES256`) with `BucketKeyEnabled=true` and `BlockedEncryptionTypes=[SSE-C]`
   - Bucket policy enforcing `aws:SecureTransport=true` (`DenyInsecureTransport`), ABAC `Enabled`
2. **CloudWatch Server Access Logging**
   - Customer-managed KMS key (`kms:EncryptionContext:aws:logs:arn` scoped to the vended log group)
   - Log Group `/aws/vendedlogs/s3/<bucket>/S3_SERVER_ACCESS_LOGS` (`365`-day retention)
   - Vended delivery source + destination + delivery (`S3_SERVER_ACCESS_LOGS`)
3. **IAM Execution Roles (Least Privilege)**
   - `ABCMotorsBronzeToSilverLambdaRole`: CloudWatch Logs, bucket S3 read/write, and `abc_motors_db` Glue Catalog permissions
   - `ABCMotorsSilverToGoldLambdaRole`: CloudWatch Logs, `silver/*`, `gold/*`, `audit/*` S3 permissions, and `abc_motors_db` Glue Catalog permissions
   - `ABCMotorsAthenaResultNamerRole`: CloudWatch Logs, Athena read (`GetQueryExecution`), and `audit/athena_results/*` S3 permissions
4. **Event-Driven Orchestration**
   - S3 Bucket Notifications:
     - `BronzeCsvToSilverLambda` (`bronze/*.csv`) → `abc-motors-bronze-to-silver`
     - `BronzeJsonToSilverLambda` (`bronze/*.json`) → `abc-motors-bronze-to-silver`
     - `SilverCsvToGoldLambda` (`silver/*.csv`) → `abc-motors-silver-to-gold`
   - EventBridge Rule `AthenaQuerySucceededAbcMotorsWg` (`aws.athena` → `Athena Query State Change`, `workgroupName=abc_motors_wg`, `currentState=SUCCEEDED`) → `abc-motors-athena-result-namer`
5. **Athena & Glue Data Catalog**
   - Glue database `abc_motors_db`
   - Athena workgroup `abc_motors_wg` (Engine v3, SSE-S3 output encryption, 1 GB `BytesScannedCutoffPerQuery`)
