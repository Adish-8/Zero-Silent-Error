[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$')]
    [string]$StateBucket,

    [string]$Region = "ap-south-1",

    [ValidatePattern('^[A-Za-z0-9._-]{1,64}$')]
    [string]$ImageTag = (Get-Date -Format "yyyyMMddHHmmss")
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$terraformDirectory = Join-Path $PSScriptRoot "terraform"
$variablesFile = Join-Path $terraformDirectory "production.tfvars"

foreach ($tool in @("aws", "terraform", "docker")) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        throw "$tool is required and must be available on PATH."
    }
}
if (-not (Test-Path -LiteralPath $variablesFile -PathType Leaf)) {
    throw "Copy infra\terraform\production.tfvars.example to production.tfvars and set your domain, certificate ARN, and Cognito prefix."
}

& aws sts get-caller-identity --region $Region | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "AWS credentials are unavailable or invalid."
}

Write-Host "This will create billable AWS resources in $Region, including Multi-AZ RDS and NAT gateways."
Write-Host "Use synthetic or explicitly permitted public documents only."
$confirmation = Read-Host "Type PROVISION to continue"
if ($confirmation -cne "PROVISION") {
    throw "Deployment cancelled."
}

Push-Location $terraformDirectory
try {
    & terraform init -reconfigure -input=false `
        "-backend-config=bucket=$StateBucket" `
        "-backend-config=key=bharatdoc/prod/terraform.tfstate" `
        "-backend-config=region=$Region" `
        "-backend-config=encrypt=true" `
        "-backend-config=use_lockfile=true"
    if ($LASTEXITCODE -ne 0) { throw "Terraform initialization failed." }

    $baseArguments = @(
        "apply",
        "-var-file=$variablesFile",
        "-var=aws_region=$Region",
        "-var=api_image_tag=$ImageTag",
        "-var=web_image_tag=$ImageTag"
    )

    & terraform @baseArguments "-var=create_services=false"
    if ($LASTEXITCODE -ne 0) { throw "Initial AWS infrastructure deployment failed." }

    $loadBalancerDns = (& terraform output -raw load_balancer_dns_name).Trim()
    if ($LASTEXITCODE -ne 0) { throw "Could not read the load balancer DNS name." }
    $domain = (& terraform output -raw application_url).Trim()
    if ($LASTEXITCODE -ne 0) { throw "Could not read the application URL." }

    Write-Host "Load balancer DNS: $loadBalancerDns"
    Write-Host "Application URL: $domain"
    Write-Host "Configure your domain's Route 53 alias or DNS CNAME to this load balancer."
    $dnsConfirmation = Read-Host "After DNS points to the load balancer and resolves, type DNS-READY"
    if ($dnsConfirmation -cne "DNS-READY") {
        throw "Stopped after infrastructure creation. No ECS services were started; AWS resources may still incur charges."
    }

    $apiRepository = (& terraform output -raw ecr_api_repository_url).Trim()
    if ($LASTEXITCODE -ne 0) { throw "Could not read the API ECR repository." }
    $webRepository = (& terraform output -raw ecr_web_repository_url).Trim()
    if ($LASTEXITCODE -ne 0) { throw "Could not read the web ECR repository." }
    $registry = $apiRepository.Split("/")[0]

    & aws ecr get-login-password --region $Region |
        docker login --username AWS --password-stdin $registry
    if ($LASTEXITCODE -ne 0) { throw "ECR login failed." }

    & docker build --tag "${apiRepository}:$ImageTag" (Join-Path $root "backend")
    if ($LASTEXITCODE -ne 0) { throw "API image build failed." }
    & docker build --build-arg "VITE_API_URL=/api" `
        --tag "${webRepository}:$ImageTag" (Join-Path $root "frontend")
    if ($LASTEXITCODE -ne 0) { throw "Frontend image build failed." }
    & docker push "${apiRepository}:$ImageTag"
    if ($LASTEXITCODE -ne 0) { throw "API image push failed." }
    & docker push "${webRepository}:$ImageTag"
    if ($LASTEXITCODE -ne 0) { throw "Frontend image push failed." }

    & terraform @baseArguments "-var=create_services=false"
    if ($LASTEXITCODE -ne 0) { throw "Could not register the application task definitions." }

    $cluster = (& terraform output -raw ecs_cluster_name).Trim()
    $taskDefinition = (& terraform output -raw ecs_api_task_definition).Trim()
    $securityGroup = (& terraform output -raw ecs_tasks_security_group_id).Trim()
    $subnetsJson = & terraform output -json private_subnet_ids
    if ($LASTEXITCODE -ne 0) { throw "Could not read the migration task network configuration." }
    $subnets = @($subnetsJson | ConvertFrom-Json)
    $networkConfiguration = "awsvpcConfiguration={subnets=[$($subnets -join ',')],securityGroups=[$securityGroup],assignPublicIp=DISABLED}"
    $overrides = '{"containerOverrides":[{"name":"bharatdoc-api","command":["alembic","upgrade","head"]}]}'
    $taskOutput = & aws ecs run-task --cluster $cluster --task-definition $taskDefinition `
        --launch-type FARGATE --network-configuration $networkConfiguration `
        --overrides $overrides --region $Region
    if ($LASTEXITCODE -ne 0) { throw "Could not start the one-off database migration task." }
    $migration = $taskOutput | ConvertFrom-Json
    if ($migration.failures.Count -gt 0 -or $migration.tasks.Count -ne 1) {
        throw "The database migration task was rejected by ECS."
    }

    $migrationArn = $migration.tasks[0].taskArn
    & aws ecs wait tasks-stopped --cluster $cluster --tasks $migrationArn --region $Region
    if ($LASTEXITCODE -ne 0) { throw "Timed out waiting for the database migration task." }
    $taskDescription = & aws ecs describe-tasks --cluster $cluster --tasks $migrationArn --region $Region
    if ($LASTEXITCODE -ne 0) { throw "Could not read the migration task result." }
    $migrationResult = $taskDescription | ConvertFrom-Json
    $apiContainer = $migrationResult.tasks[0].containers |
        Where-Object { $_.name -eq "bharatdoc-api" } | Select-Object -First 1
    if ($null -eq $apiContainer -or $apiContainer.exitCode -ne 0) {
        throw "Database migration failed. Inspect the API log group before retrying."
    }

    & terraform @baseArguments "-var=create_services=true"
    if ($LASTEXITCODE -ne 0) { throw "ECS service deployment failed." }

    $apiService = (& terraform output -raw ecs_api_service_name).Trim()
    $webService = (& terraform output -raw ecs_web_service_name).Trim()
    & aws ecs wait services-stable --cluster $cluster --services $apiService $webService --region $Region
    if ($LASTEXITCODE -ne 0) { throw "ECS services did not become stable. Inspect ECS service events and CloudWatch logs." }

    $ready = Invoke-RestMethod -Uri "$domain/health/ready" -Method Get
    if ($ready.status -ne "ready") { throw "Application readiness endpoint did not return ready." }
    Write-Host "Deployment is ready at $domain"
} finally {
    Pop-Location
}
