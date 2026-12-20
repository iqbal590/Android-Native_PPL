# Script menjalankan Backend FastAPI untuk Demo Visual & Pengambilan Bukti UAS
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

if (-not (Test-Path "backend\.env")) {
    Copy-Item "backend\.env.example" "backend\.env"
    Write-Host "[INFO] File backend\.env dibuat dari .env.example (isi GEMINI_API_KEY bila ingin memakai Gemini live)." -ForegroundColor Yellow
}

Write-Host "[INFO] Menjalankan FastAPI di http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Write-Host "[INFO] Buka Dashboard Web: http://127.0.0.1:8000/" -ForegroundColor Green
Write-Host "[INFO] Buka Swagger API  : http://127.0.0.1:8000/docs" -ForegroundColor Green
Write-Host "[INFO] Untuk akses Data Seluler & Wokwi, jalankan di terminal lain: cloudflared tunnel --url http://127.0.0.1:8000" -ForegroundColor Yellow

& ".\backend\.venv\Scripts\uvicorn.exe" app.main:app --app-dir backend --host 0.0.0.0 --port 8000
