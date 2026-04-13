param(
    [switch]$SkipBuild
)

$ErrorActionPreference = "Stop"

Write-Host "[1/5] Starting backend dependencies..."
if ($SkipBuild) {
    docker-compose up -d redis neo4j backend | Out-Host
}
else {
    docker-compose up -d --build redis neo4j backend | Out-Host
}

Write-Host "[2/5] Checking backend health endpoint..."
$maxAttempts = 30
$healthOk = $false

for ($attempt = 1; $attempt -le $maxAttempts; $attempt++) {
    try {
        $health = Invoke-WebRequest -Uri "http://127.0.0.1:8000/api/health" -UseBasicParsing -TimeoutSec 10
        if ($health.StatusCode -eq 200) {
            $healthOk = $true
            break
        }
    }
    catch {
        # Backend may still be warming up.
    }

    if ($attempt -lt $maxAttempts) {
        Write-Host "Waiting for backend health... attempt $attempt/$maxAttempts"
        Start-Sleep -Seconds 2
    }
}

if (-not $healthOk) {
    throw "Health check failed after $maxAttempts attempts"
}

Write-Host "[3/5] Running full backend pytest suite in container..."
docker-compose exec backend python -m pytest -q | Out-Host
if ($LASTEXITCODE -ne 0) {
    throw "Pytest failed with exit code $LASTEXITCODE"
}

Write-Host "[4/5] Running API smoke tests for main intents..."
$payloads = @(
    @{ message = "Can I take Aspirin with Warfarin?" },
    @{ message = "What is the adult dose of paracetamol?" },
    @{ message = "What is metformin used for?" }
)

foreach ($payload in $payloads) {
    $json = $payload | ConvertTo-Json -Compress
    $resp = Invoke-WebRequest -Uri "http://127.0.0.1:8000/api/chat" -Method POST -ContentType "application/json" -Body $json -UseBasicParsing -TimeoutSec 300

    if ($resp.StatusCode -ne 200) {
        throw "Chat request failed with status code $($resp.StatusCode) for payload: $json"
    }

    $body = $resp.Content | ConvertFrom-Json
    if (-not $body.message -or -not $body.agent_type) {
        throw "Invalid response schema for payload: $json"
    }
}

Write-Host "[5/5] Final service status:"
docker-compose ps | Out-Host
Write-Host "One-shot backend verification PASSED."
