<#
.SYNOPSIS
  Репетитор на tutor.ouroboros.day с ПК: выпустить main, посмотреть состояние, пригласить хозяина, передать ключи.

.EXAMPLE
  .\hosting\deploy.ps1            # выпустить то, что лежит в main на GitHub
  .\hosting\deploy.ps1 -Status    # что запущено, память, место
  .\hosting\deploy.ps1 -Invite    # ссылка для первого входа: одноразовая, на трое суток
  .\hosting\deploy.ps1 -Keys      # ключи из .env этого ПК — хозяину сайта. Запускает только он сам: значения уходят по SSH, на экран не выводятся, на сервере зашифрованы
  .\hosting\deploy.ps1 -Backup    # копия базы и записей прямо сейчас
#>
param([switch]$Status, [switch]$Invite, [switch]$Keys, [switch]$Backup)
$ErrorActionPreference = 'Stop'
if ($args.Count) { throw "Неизвестные аргументы: $($args -join ' ')" }
if (@($Status, $Invite, $Keys, $Backup).Where({ $_ }).Count -gt 1) { throw 'Укажи что-то одно.' }
$root = Split-Path -Parent $PSScriptRoot
$release = '/srv/lang-tutor/release.sh'
# Адрес сервера и ключ входа — с этого ПК: репозиторий открытый. -F none — личный ~/.ssh/config не читаем
$known = Join-Path $HOME '.aiglobal/hosting/known_hosts'
$server = 'ubuntu@' + ((Get-Content $known | Where-Object { $_ -match '^[^#\s]' } | Select-Object -First 1) -split '[ ,]')[0]
$key = Get-ChildItem (Join-Path $HOME '.ssh') -Filter '*ovh*' | Where-Object Extension -ne '.pub' | Select-Object -First 1 -ExpandProperty FullName
if (-not $key) { throw 'В ~/.ssh нет ключа сервера (*ovh*).' }
$ssh = @('-F', 'none', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '-o', 'StrictHostKeyChecking=yes', '-o', 'IdentitiesOnly=yes', '-o', 'ServerAliveInterval=20',
    '-o', "UserKnownHostsFile=$($known -replace '\\', '/')", '-i', $key)

function Invoke-Remote([string]$command) {
    & ssh @ssh $server $command
    if ($LASTEXITCODE -ne 0) { throw "ssh: код $LASTEXITCODE" }
}
function Send-Remote([string]$text, [string]$command) {
    # base64 -di пропускает метку, которую старый PowerShell 5.1 приписывает к началу
    [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($text)) | & ssh @ssh $server "base64 -di | $command"
    if ($LASTEXITCODE -ne 0) { throw 'Сервер не принял присланное.' }
}

if ($Status) { Invoke-Remote "sudo -n bash $release status"; return }
if ($Invite) { Invoke-Remote "sudo -n bash $release invite"; return }
if ($Backup) { Invoke-Remote "sudo -n bash $release backup"; return }
if ($Keys) {
    $have = @{}
    foreach ($line in Get-Content (Join-Path $root '.env')) {
        if ($line -match '^\s*([A-Z_]+)\s*=\s*"?([^"#\s]+)"?\s*$') { $have[$Matches[1]] = $Matches[2] }
    }
    if (-not $have.Count) { throw 'В .env нет ключей.' }
    Write-Host "Отправляю: $(($have.Keys | Sort-Object) -join ', ')"
    Send-Remote ($have | ConvertTo-Json -Compress) 'sudo -n docker exec -i lang-tutor python -m tutor.store keys'
    return
}

# Выпуск: общий замок сервера, свежий release.sh (только LF: его исполняет bash) и адрес для Caddy
$label = "lang-tutor $(Get-Date -Format 'yyyyMMdd-HHmmss')"
Invoke-Remote "mkdir /home/ubuntu/release-lock 2>/dev/null && echo '$label' > /home/ubuntu/release-lock/owner || { echo 'Идёт другой выпуск (/home/ubuntu/release-lock):' >&2; cat /home/ubuntu/release-lock/owner >&2; exit 1; }"
try {
    foreach ($name in 'release.sh', 'tutor.caddy') {
        Send-Remote ([IO.File]::ReadAllText((Join-Path $PSScriptRoot $name)) -replace "`r`n", "`n") "sudo -n install -D -m 0755 -o root -g root /dev/stdin /srv/lang-tutor/$name"
    }
    Invoke-Remote "sudo -n bash $release && sudo -n bash $release caddy /srv/lang-tutor/tutor.caddy"
}
finally {
    & ssh @ssh $server "[ `"`$(cat /home/ubuntu/release-lock/owner 2>/dev/null)`" = '$label' ] && rm -rf /home/ubuntu/release-lock"
}
