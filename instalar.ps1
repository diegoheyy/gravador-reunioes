# Instala/atualiza o Gravador de reunioes neste PC (pode rodar de novo sem medo).
#   powershell -ExecutionPolicy Bypass -File .\instalar.ps1
#   powershell -ExecutionPolicy Bypass -File .\instalar.ps1 -SemTecla      (nao mexe na tecla da calculadora)
#   powershell -ExecutionPolicy Bypass -File .\instalar.ps1 -Modelo small  (modelo mais leve)
param(
    [switch]$SemTecla,
    [ValidateSet('turbo', 'small')][string]$Modelo = 'turbo'
)
$ErrorActionPreference = 'Stop'
$Pasta = $PSScriptRoot
$Obs = Join-Path $env:ProgramFiles 'obs-studio\bin\64bit\obs64.exe'
$ObsCfg = Join-Path $env:APPDATA 'obs-studio'
$Gravacoes = Join-Path $env:USERPROFILE 'Videos\Reunioes'

function Passo($t) { Write-Host "`n== $t" -ForegroundColor Cyan }
function Ok($t) { Write-Host "   ok  $t" -ForegroundColor Green }
function Aviso($t) { Write-Host "   !!  $t" -ForegroundColor Yellow }

Passo 'Pre-requisitos'
if (-not (Test-Path $Obs)) { throw 'OBS Studio nao encontrado. Instale com: winget install OBSProject.OBSStudio' }
Ok "OBS $((Get-Item $Obs).VersionInfo.ProductVersion)"
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { throw 'ffmpeg nao encontrado. Instale com: winget install Gyan.FFmpeg (e abra um terminal novo)' }
Ok 'ffmpeg'
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw 'Python nao encontrado. Instale com: winget install Python.Python.3.13' }
Ok (python --version)

Passo 'Ambiente Python (.venv)'
$Py = Join-Path $Pasta '.venv\Scripts\python.exe'
if (-not (Test-Path $Py)) { python -m venv (Join-Path $Pasta '.venv') }
& $Py -m pip install --quiet --upgrade pip
& $Py -m pip install --quiet -r (Join-Path $Pasta 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'pip falhou' }
Ok 'bibliotecas instaladas'

Passo "Modelo de transcricao ($Modelo)"
# Download direto (a listagem anonima do Hugging Face costuma responder 429).
$Repos = @{
    turbo = @('mobiuslabsgmbh/faster-whisper-large-v3-turbo', @('config.json', 'preprocessor_config.json', 'tokenizer.json', 'vocabulary.json', 'model.bin'))
    small = @('Systran/faster-whisper-small', @('config.json', 'tokenizer.json', 'vocabulary.txt', 'model.bin'))
}
$repo, $arquivos = $Repos[$Modelo]
$Dest = Join-Path $Pasta "modelos\$Modelo"
New-Item -ItemType Directory -Force $Dest | Out-Null
foreach ($a in $arquivos) {
    $f = Join-Path $Dest $a
    if ((Test-Path $f) -and (Get-Item $f).Length -gt 0) { continue }
    Write-Host "   baixando $a ..."
    curl.exe -sSLf -o $f "https://huggingface.co/$repo/resolve/main/$a"
    if ($LASTEXITCODE -ne 0) { Remove-Item $f -ErrorAction SilentlyContinue; throw "falha ao baixar $a" }
}
Ok "modelos\$Modelo"
$CfgJson = Join-Path $Pasta 'config.json'
$cfg = Get-Content $CfgJson -Raw | ConvertFrom-Json
if ($cfg.modelo_whisper -ne $Modelo) {
    (Get-Content $CfgJson -Raw) -replace '"modelo_whisper":\s*"[^"]*"', "`"modelo_whisper`": `"$Modelo`"" | Set-Content $CfgJson -Encoding utf8
    Ok "config.json agora usa $Modelo"
}

Passo 'OBS: perfil e cenas "Reunioes"'
New-Item -ItemType Directory -Force $Gravacoes | Out-Null
$Perfil = Join-Path $ObsCfg 'basic\profiles\Reunioes'
if (-not (Test-Path (Join-Path $Perfil 'basic.ini'))) {
    $gpu = (Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name) -join ' '
    $enc = if ($gpu -match 'NVIDIA') { 'nvenc' } elseif ($gpu -match 'AMD|Radeon') { 'amd' } elseif ($gpu -match 'Intel') { 'qsv' } else { 'x264' }
    New-Item -ItemType Directory -Force $Perfil | Out-Null
    (Get-Content (Join-Path $Pasta 'obs\basic.ini.modelo') -Raw).Replace('{PASTA_GRAVACOES}', $Gravacoes.Replace('\', '\\')).Replace('{ENCODER}', $enc) |
        Set-Content (Join-Path $Perfil 'basic.ini') -Encoding utf8
    Ok "perfil criado (codificador $enc)"
} else { Ok 'perfil ja existe' }
$Cenas = Join-Path $ObsCfg 'basic\scenes'
New-Item -ItemType Directory -Force $Cenas | Out-Null
if (-not (Test-Path (Join-Path $Cenas 'Reunioes.json'))) {
    Copy-Item (Join-Path $Pasta 'obs\Reunioes.json') (Join-Path $Cenas 'Reunioes.json')
    Ok 'colecao de cenas criada'
} else { Ok 'colecao de cenas ja existe' }

Passo 'OBS: websocket (controle local)'
$Ws = Join-Path $ObsCfg 'plugin_config\obs-websocket\config.json'
New-Item -ItemType Directory -Force (Split-Path $Ws) | Out-Null
if (Test-Path $Ws) { $w = Get-Content $Ws -Raw | ConvertFrom-Json } else { $w = [pscustomobject]@{} }
$mudou = $false
foreach ($p in @{ server_enabled = $true; auth_required = $true; server_port = 4455; first_load = $false; alerts_enabled = $false }.GetEnumerator()) {
    if ($w.PSObject.Properties.Name -notcontains $p.Key) { $w | Add-Member $p.Key $p.Value; $mudou = $true }
    elseif ($p.Key -in 'server_enabled', 'auth_required' -and -not $w.($p.Key)) { $w.($p.Key) = $true; $mudou = $true }
}
if (-not $w.server_password) {
    $senha = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 20 | ForEach-Object { [char]$_ })
    if ($w.PSObject.Properties.Name -contains 'server_password') { $w.server_password = $senha } else { $w | Add-Member server_password $senha }
    $mudou = $true
}
if ($mudou) {
    if (Get-Process obs64 -ErrorAction SilentlyContinue) { Aviso 'feche o OBS e rode de novo para ligar o websocket' }
    else { $w | ConvertTo-Json | Set-Content $Ws -Encoding ascii; Ok 'websocket ligado (senha so neste PC)' }
} else { Ok 'websocket ja ligado' }

Passo 'Atalhos'
$Sh = New-Object -ComObject WScript.Shell
$l = $Sh.CreateShortcut((Join-Path $Pasta 'OBS Reunioes.lnk'))
$l.TargetPath = $Obs; $l.WorkingDirectory = Split-Path $Obs; $l.WindowStyle = 7
$l.Arguments = '--profile Reunioes --collection Reunioes --scene Gravacao --minimize-to-tray --disable-shutdown-check --disable-updater'
$l.Save()
$Pyw = Join-Path $Pasta '.venv\Scripts\pythonw.exe'
$l = $Sh.CreateShortcut((Join-Path $Pasta 'Gravar reuniao (liga-desliga).lnk'))
$l.TargetPath = $Pyw; $l.Arguments = "`"$(Join-Path $Pasta 'gravar.pyw')`""; $l.WorkingDirectory = $Pasta
$l.IconLocation = (Join-Path $Pasta 'assets\app.ico'); $l.Save()
Ok 'OBS Reunioes.lnk e Gravar reuniao (liga-desliga).lnk'

Passo 'Avisos do Windows'
$k = 'HKCU:\Software\Classes\AppUserModelId\GravadorReunioes.App'
New-Item -Path $k -Force | Out-Null
Set-ItemProperty $k DisplayName ("Gravador de reuni" + [char]0x00F5 + "es")
Set-ItemProperty $k IconUri (Join-Path $Pasta 'assets\app.png')
Set-ItemProperty $k IconBackgroundColor 'FF202124'
Ok 'nome e icone registrados'

if (-not $SemTecla) {
    Passo 'Tecla da calculadora'
    $k = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\AppKey\18'
    New-Item -Path $k -Force | Out-Null
    Set-ItemProperty $k ShellExecute "`"$Pyw`" `"$(Join-Path $Pasta 'gravar.pyw')`""
    Ok 'tecla da calculadora agora liga/desliga a gravacao'
}

Write-Host "`nPronto. Aperte a tecla da calculadora (ou o atalho) para gravar." -ForegroundColor Green
Write-Host "Gravacoes em $Gravacoes"
