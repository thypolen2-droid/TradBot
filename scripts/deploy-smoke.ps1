param(
    [string]$BaseUrl = "http://127.0.0.1:8000"
)

$ErrorActionPreference = "Stop"

$health = Invoke-WebRequest -UseBasicParsing -Uri "$BaseUrl/health" -TimeoutSec 10
$status = Invoke-WebRequest -UseBasicParsing -Uri "$BaseUrl/status" -TimeoutSec 10
$readiness = Invoke-WebRequest -UseBasicParsing -Uri "$BaseUrl/deployment/readiness" -TimeoutSec 10

Write-Output "health=$($health.StatusCode) $($health.Content)"
Write-Output "status=$($status.StatusCode) $($status.Content)"
Write-Output "deployment_readiness=$($readiness.StatusCode) $($readiness.Content)"
