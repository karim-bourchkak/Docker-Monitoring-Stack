$ErrorActionPreference = "Stop"

# Selbstsigniertes Laborzertifikat akzeptieren (nur fuer diese Pruefung).
# Eine kompilierte Policy ist noetig, weil ein ScriptBlock im TLS-Callback
# unter Windows PowerShell 5.1 ohne Runspace nicht ausgefuehrt werden kann.
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
if (-not ("TrustAllPolicy" -as [type])) {
    Add-Type -TypeDefinition @"
using System.Net;
using System.Security.Cryptography.X509Certificates;

public class TrustAllPolicy : ICertificatePolicy
{
    public bool CheckValidationResult(ServicePoint sp, X509Certificate cert, WebRequest request, int problem)
    {
        return true;
    }
}
"@
}
[Net.ServicePointManager]::CertificatePolicy = New-Object TrustAllPolicy

Write-Host "== Docker-Monitoring-Labor: Verifikation ==" -ForegroundColor Cyan
$failures = 0

$root = Split-Path -Parent $PSScriptRoot
$settings = @{}
Get-Content (Join-Path $root ".env") | Where-Object { $_ -match '^[A-Z_]+=' } | ForEach-Object {
    $key, $value = $_ -split '=', 2
    $settings[$key] = $value
}

function New-BasicAuthHeader {
    param([string]$User, [string]$Password)
    $pair = "${User}:${Password}"
    return @{ Authorization = "Basic " + [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes($pair)) }
}

$monitoringHeaders = New-BasicAuthHeader -User $settings["MONITORING_ADMIN_USER"] -Password $settings["MONITORING_ADMIN_PASSWORD"]
$grafanaHeaders = New-BasicAuthHeader -User $settings["GF_SECURITY_ADMIN_USER"] -Password $settings["GF_SECURITY_ADMIN_PASSWORD"]

function Test-Endpoint {
    param(
        [string]$Name,
        [string]$Url,
        [int]$ExpectedStatus = 200,
        [hashtable]$Headers = @{}
    )
    try {
        $response = Invoke-WebRequest -Uri $Url -Headers $Headers -UseBasicParsing -TimeoutSec 10
        $code = [int]$response.StatusCode
    }
    catch {
        if ($_.Exception.Response) {
            $code = [int]$_.Exception.Response.StatusCode
        }
        else {
            Write-Host "[FAIL] $Name - $($_.Exception.Message)" -ForegroundColor Red
            $script:failures++
            return
        }
    }

    if ($code -eq $ExpectedStatus) {
        Write-Host "[OK]   $Name ($code)" -ForegroundColor Green
    }
    else {
        Write-Host "[FAIL] $Name - Status $code, erwartet $ExpectedStatus" -ForegroundColor Red
        $script:failures++
    }
}

Test-Endpoint -Name "Webseite ueber nginx (HTTP)" -Url "http://localhost:8080/"
Test-Endpoint -Name "Webseite ueber nginx (HTTPS)" -Url "https://localhost:8443/"
Test-Endpoint -Name "Healthcheck" -Url "http://localhost:8080/healthz"
Test-Endpoint -Name "Prometheus ohne Login" -Url "https://localhost:9090/-/healthy" -ExpectedStatus 401
Test-Endpoint -Name "Prometheus mit Login" -Url "https://localhost:9090/-/healthy" -Headers $monitoringHeaders
Test-Endpoint -Name "Alertmanager ohne Login" -Url "https://localhost:9093/-/healthy" -ExpectedStatus 401
Test-Endpoint -Name "Alertmanager mit Login" -Url "https://localhost:9093/-/healthy" -Headers $monitoringHeaders
Test-Endpoint -Name "Grafana Health" -Url "https://localhost:3000/api/health"
Test-Endpoint -Name "Grafana Login" -Url "https://localhost:3000/api/user" -Headers $grafanaHeaders

Write-Host "`n== Prometheus-Scrape-Ziele ==" -ForegroundColor Cyan
$targets = Invoke-RestMethod -Uri "https://localhost:9090/api/v1/targets?state=active" -Headers $monitoringHeaders -TimeoutSec 10
foreach ($target in $targets.data.activeTargets) {
    $state = $target.health
    $color = if ($state -eq "up") { "Green" } else { "Red" }
    Write-Host ("[{0}] {1} - {2}" -f $state.ToUpper(), $target.labels.job, $target.scrapeUrl) -ForegroundColor $color
    if ($state -ne "up") { $script:failures++ }
}

Write-Host "`n== Alertmanager ==" -ForegroundColor Cyan
$alertmanagers = Invoke-RestMethod -Uri "https://localhost:9090/api/v1/alertmanagers" -Headers $monitoringHeaders -TimeoutSec 10
foreach ($am in $alertmanagers.data.activeAlertmanagers) {
    Write-Host "[OK]   Alertmanager erreichbar: $($am.url)" -ForegroundColor Green
}

Write-Host "`n== Container-Status ==" -ForegroundColor Cyan
docker compose ps

if ($failures -gt 0) {
    Write-Host "`n$failures Pruefung(en) fehlgeschlagen." -ForegroundColor Red
    exit 1
}

Write-Host "`nAlle Pruefungen bestanden." -ForegroundColor Green
