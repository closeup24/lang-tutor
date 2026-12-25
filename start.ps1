# Запуск репетитора: http://127.0.0.1:8791
Set-Location $PSScriptRoot
if (-not (Test-Path .env)) { Write-Host 'Нет файла .env с OPENROUTER_API_KEY (образец — .env.example)'; exit 1 }
# голос MBROLA нужен одной кнопке в чешском: без Docker всё остальное работает
if (Get-Command docker -ErrorAction SilentlyContinue) {
    if (-not (docker ps -a --format '{{.Names}}' 2>$null | Select-String -Quiet '^lt-mbrola$')) {
        docker build -q -t lang-tutor-mbrola tools/mbrola; docker run -d --name lt-mbrola lang-tutor-mbrola sleep infinity | Out-Null
    } else { docker start lt-mbrola | Out-Null }
}
$env:PYTHONIOENCODING = 'utf8'; $env:TRANSFORMERS_VERBOSITY = 'error'
uv run --no-sync python -W ignore server.py
