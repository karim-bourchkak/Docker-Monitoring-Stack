$ErrorActionPreference = "Stop"

Write-Host "== Docker-Monitoring-Labor: Verifikation ==" -ForegroundColor Cyan
$failures = 0

function Test-Endpoint {
    param(
        [string]$Name,
        [string]$Url,
        [int]$ExpectedStatus = 200
    )
    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 10
        if ($response.StatusCode -eq $ExpectedStatus) {
            Write-Host "[OK]   $Name ($($response.StatusCode))" -ForegroundColor Green
        }
        else {
            Write-Host "[FAIL] $Name - Status $($response.StatusCode), erwartet $ExpectedStatus" -ForegroundColor Red
            $script:failures++
        }
    }
    catch {
        Write-Host "[FAIL] $Name - $($_.Exception.Message)" -ForegroundColor Red
        $script:failures++
    }
}

Test-Endpoint -Name "Webseite ueber nginx" -Url "http://localhost:8080/"
Test-Endpoint -Name "Healthcheck" -Url "http://localhost:8080/healthz"
Test-Endpoint -Name "Prometheus" -Url "http://localhost:9090/-/healthy"
Test-Endpoint -Name "Grafana" -Url "http://localhost:3000/api/health"

Write-Host "`n== Prometheus-Scrape-Ziele ==" -ForegroundColor Cyan
$targets = Invoke-RestMethod -Uri "http://localhost:9090/api/v1/targets?state=active" -TimeoutSec 10
foreach ($target in $targets.data.activeTargets) {
    $state = $target.health
    $color = if ($state -eq "up") { "Green" } else { "Red" }
    Write-Host ("[{0}] {1} - {2}" -f $state.ToUpper(), $target.labels.job, $target.scrapeUrl) -ForegroundColor $color
    if ($state -ne "up") { $script:failures++ }
}

Write-Host "`n== Container-Status ==" -ForegroundColor Cyan
docker compose ps

if ($failures -gt 0) {
    Write-Host "`n$failures Pruefung(en) fehlgeschlagen." -ForegroundColor Red
    exit 1
}

Write-Host "`nAlle Pruefungen bestanden." -ForegroundColor Green
