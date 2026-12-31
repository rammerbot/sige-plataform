# SIGE - Reset de base y arranque limpio (Windows PowerShell)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot\..

Write-Host "==> Deteniendo y eliminando volúmenes..." -ForegroundColor Cyan
docker compose down -v

Write-Host "==> Build y arranque..." -ForegroundColor Cyan
docker compose up -d --build

Write-Host "==> Esperando backend saludable (migraciones)..." -ForegroundColor Cyan
$ok = $false
for ($i = 1; $i -le 40; $i++) {
    Start-Sleep -Seconds 3
    try {
        $r = Invoke-WebRequest -Uri "http://localhost:8000/api/v1/health/" -UseBasicParsing -TimeoutSec 3
        if ($r.StatusCode -eq 200) { $ok = $true; break }
    } catch {}
    Write-Host "  intento $i/40..."
}
if (-not $ok) {
    Write-Host "Backend no respondió. Logs:" -ForegroundColor Red
    docker compose logs backend --tail 40
    exit 1
}

Write-Host "==> Seed demo..." -ForegroundColor Cyan
docker compose exec backend python manage.py seed_demo

Write-Host ""
Write-Host "Listo." -ForegroundColor Green
Write-Host "  API:  http://localhost:8000/api/v1/health/"
Write-Host "  Docs: http://localhost:8000/api/docs/"
Write-Host "  Demo: demo@example.local / (ver salida de seed_demo)"
