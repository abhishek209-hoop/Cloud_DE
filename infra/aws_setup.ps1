<#
.SYNOPSIS
  Provisions and configures the ABC Motors Data Lake infrastructure in AWS (ap-south-1).
#>
param(
  [string]$Profile = "New_project",
  [string]$Region = "ap-south-1",
  [string]$AccountId = "346982419604",
  [string]$DatabaseName = "abc_motors_db",
  [string]$WorkGroupName = "abc_motors_wg"
)

$ErrorActionPreference = "Stop"
$Bucket = "abc-motors-data-lake-$AccountId-$Region-an"

Write-Output "1. Creating hardened S3 bucket: $Bucket"
aws s3api create-bucket `
  --bucket $Bucket `
  --bucket-namespace account-regional `
  --region $Region `
  --create-bucket-configuration LocationConstraint=$Region `
  --profile $Profile

aws s3api put-bucket-versioning --bucket $Bucket --versioning-configuration Status=Enabled --region $Region --profile $Profile
aws s3api put-bucket-encryption --bucket $Bucket --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"},"BucketKeyEnabled":true,"BlockedEncryptionTypes":{"EncryptionType":["SSE-C"]}}]}' --region $Region --profile $Profile
aws s3api put-bucket-abac --bucket $Bucket --abac-status Status=Enabled --region $Region --profile $Profile

$HttpsPolicy = @{
  Version = "2012-10-17"
  Statement = @(@{
    Sid = "DenyInsecureTransport"
    Effect = "Deny"
    Principal = "*"
    Action = "s3:*"
    Resource = @("arn:aws:s3:::$Bucket/*", "arn:aws:s3:::$Bucket")
    Condition = @{ Bool = @{ "aws:SecureTransport" = "false" } }
  })
} | ConvertTo-Json -Depth 10
$PolicyFile = Join-Path $env:TEMP "s3-https-policy.json"
$HttpsPolicy | Set-Content -Path $PolicyFile -Encoding utf8NoBOM
aws s3api put-bucket-policy --bucket $Bucket --policy "file://$PolicyFile" --region $Region --profile $Profile
Remove-Item $PolicyFile -ErrorAction SilentlyContinue

Write-Output "2. Creating S3 medallion prefixes..."
$Prefixes = @(
  "bronze/day1/vehicle_master/", "bronze/day1/model_catalog/", "bronze/day1/plant_master/",
  "bronze/day1/dealer_master/", "bronze/day1/calendar/", "bronze/day1/production_orders/",
  "bronze/day1/dealer_sales/", "bronze/day1/quality_inspection/",
  "bronze/day2/production_incremental/", "bronze/day2/sales_incremental/", "bronze/day2/quality_inspection/",
  "bronze/day3/production_incremental/", "bronze/day3/sales_incremental/", "bronze/day3/quality_inspection/",
  "silver/vehicle/", "silver/model_catalog/", "silver/plant/", "silver/dealer/",
  "silver/calendar/", "silver/production/", "silver/sales/", "silver/quality_inspection/",
  "gold/dimensions/dim_date/", "gold/dimensions/dim_vehicle/", "gold/dimensions/dim_plant/",
  "gold/dimensions/dim_dealer/", "gold/dimensions/dim_defect/",
  "gold/facts/fact_production/", "gold/facts/fact_sales/",
  "quarantine/", "audit/", "scripts/"
)
foreach ($Key in $Prefixes) {
  $null = aws s3api put-object --bucket $Bucket --key $Key --region $Region --profile $Profile
}

Write-Output "3. Creating Athena workgroup ($WorkGroupName)..."
$WgCfg = @{
  ResultConfiguration = @{
    OutputLocation = "s3://$Bucket/audit/athena_raw/"
    EncryptionConfiguration = @{ EncryptionOption = "SSE_S3" }
  }
  EnforceWorkGroupConfiguration = $true
  PublishCloudWatchMetricsEnabled = $true
  BytesScannedCutoffPerQuery = 1073741824
  EngineVersion = @{ SelectedEngineVersion = "AUTO" }
} | ConvertTo-Json -Depth 10
$WgFile = Join-Path $env:TEMP "athena-wg.json"
$WgCfg | Set-Content -Path $WgFile -Encoding utf8NoBOM
aws athena create-work-group --name $WorkGroupName --configuration "file://$WgFile" --region $Region --profile $Profile 2>$null
Remove-Item $WgFile -ErrorAction SilentlyContinue

Write-Output "Infrastructure setup script complete. Deploy Lambdas and S3/EventBridge triggers next."
