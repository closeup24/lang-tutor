# Запуск репетитора: http://127.0.0.1:8791
Set-Location $PSScriptRoot
if (-not (Test-Path .env)) { Write-Host 'Нет файла .env с OPENROUTER_API_KEY (образец — .env.example)'; exit 1 }
$env:PYTHONIOENCODING = 'utf8'; $env:TRANSFORMERS_VERBOSITY = 'error'
uv run --no-sync python -W ignore server.py
