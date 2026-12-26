[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$')]
    [string]$BucketName,

    [string]$Region = "ap-south-1"
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command aws -ErrorAction SilentlyContinue)) {
    throw "AWS CLI v2 is required."
}

& aws sts get-caller-identity --region $Region | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "AWS credentials are unavailable or invalid."
}

Write-Host "This creates an encrypted, versioned S3 bucket for Terraform state."
Write-Host "State may contain infrastructure secrets. Restrict access to this bucket."
$confirmation = Read-Host "Type CREATE to create s3://$BucketName in $Region"
if ($confirmation -cne "CREATE") {
    throw "State bucket creation cancelled."
}

if ($Region -eq "us-east-1") {
    & aws s3api create-bucket --bucket $BucketName --region $Region
} else {
    & aws s3api create-bucket --bucket $BucketName --region $Region `
        --create-bucket-configuration "LocationConstraint=$Region"
}
if ($LASTEXITCODE -ne 0) {
    throw "Could not create the state bucket. Check the bucket name, region, and AWS permissions."
}

& aws s3api put-bucket-ownership-controls --bucket $BucketName `
    --ownership-controls "Rules=[{ObjectOwnership=BucketOwnerEnforced}]" --region $Region
if ($LASTEXITCODE -ne 0) { throw "Could not enforce bucket ownership controls." }

& aws s3api put-public-access-block --bucket $BucketName `
    --public-access-block-configuration "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true" `
    --region $Region
if ($LASTEXITCODE -ne 0) { throw "Could not block public bucket access." }

& aws s3api put-bucket-encryption --bucket $BucketName `
    --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}' `
    --region $Region
if ($LASTEXITCODE -ne 0) { throw "Could not enable bucket encryption." }

& aws s3api put-bucket-versioning --bucket $BucketName `
    --versioning-configuration "Status=Enabled" --region $Region
if ($LASTEXITCODE -ne 0) { throw "Could not enable state versioning." }

$bucketArn = "arn:aws:s3:::$BucketName"
$policy = @{
    Version   = "2012-10-17"
    Statement = @(
        @{
            Sid       = "DenyInsecureTransport"
            Effect    = "Deny"
            Principal = "*"
            Action    = "s3:*"
            Resource  = @($bucketArn, "$bucketArn/*")
            Condition = @{ Bool = @{ "aws:SecureTransport" = "false" } }
        }
    )
} | ConvertTo-Json -Depth 8
$policyFile = [System.IO.Path]::GetTempFileName()
try {
    [System.IO.File]::WriteAllText($policyFile, $policy)
    & aws s3api put-bucket-policy --bucket $BucketName `
        --policy "file://$policyFile" --region $Region
    if ($LASTEXITCODE -ne 0) { throw "Could not require TLS for bucket access." }
} finally {
    Remove-Item -LiteralPath $policyFile -Force -ErrorAction SilentlyContinue
}

Write-Host "Terraform state bucket configured: s3://$BucketName"
