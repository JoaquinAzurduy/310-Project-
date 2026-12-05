# Starts the demo and gives it a public https link for the presentation.
#
#   powershell -ExecutionPolicy Bypass -File demo\start_public.ps1
#
# 1. builds the page, 2. starts the API (it serves the page too) in its own window,
# 3. opens a free Cloudflare quick tunnel and copies the public link to the clipboard.
# The link works while this window stays open; it changes every time you run this.
param([int]$Port = 8000)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

# cloudflared lives next to this script (demo\tools, gitignored). If it isn't there or on
# PATH, download Cloudflare's official build once and check its signature.
$cloudflared = Join-Path $PSScriptRoot "tools\cloudflared.exe"
if (-not (Test-Path $cloudflared)) {
    $cmd = Get-Command cloudflared -ErrorAction SilentlyContinue
    if ($cmd) { $cloudflared = $cmd.Source }
    else {
        Write-Host "Downloading cloudflared (about 50 MB, once)..." -ForegroundColor Cyan
        New-Item -ItemType Directory -Force (Split-Path $cloudflared) | Out-Null
        $part = "$cloudflared.part"
        $ProgressPreference = "SilentlyContinue"
        Invoke-WebRequest -UseBasicParsing -OutFile $part `
            "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
        $sig = Get-AuthenticodeSignature $part
        if ($sig.Status -ne "Valid" -or $sig.SignerCertificate.Subject -notmatch "Cloudflare") {
            Remove-Item $part
            throw "The downloaded cloudflared isn't signed by Cloudflare; not using it."
        }
        Move-Item -Force $part $cloudflared
    }
}

Write-Host "Building the page..." -ForegroundColor Cyan
if (-not (Test-Path (Join-Path $root "demo\node_modules"))) { npm --prefix (Join-Path $root "demo") install }
npm --prefix (Join-Path $root "demo") run build | Out-Null

$status = "http://localhost:$Port/api/status"
function Get-ApiStatus { try { Invoke-RestMethod $status -TimeoutSec 3 } catch { $null } }

if (-not (Get-ApiStatus)) {
    Write-Host "Starting the API in a new window..." -ForegroundColor Cyan
    Start-Process powershell -WorkingDirectory $root -ArgumentList @(
        "-NoExit", "-Command",
        "`$host.UI.RawUI.WindowTitle = 'Fridge demo API'; python -m uvicorn api.server:app --port $Port")
}

$last = ""
while ($true) {
    $s = Get-ApiStatus
    if ($s -and $s.ready) { break }
    if ($s -and $s.error) { throw "The API failed to load: $($s.error)" }
    $stage = if ($s) { $s.stage } else { "starting" }
    if ($stage -ne $last) { Write-Host "  $stage"; $last = $stage }
    Start-Sleep -Seconds 2
}
Write-Host "API ready: $($s.recipes) recipes." -ForegroundColor Green

Write-Host "Opening the public link..." -ForegroundColor Cyan
$log = Join-Path $env:TEMP "fridge-demo-tunnel.log"
Remove-Item $log -ErrorAction SilentlyContinue
$tunnel = Start-Process $cloudflared -PassThru -WindowStyle Hidden -RedirectStandardError $log `
    -ArgumentList @("tunnel", "--no-autoupdate", "--url", "http://localhost:$Port")

$url = $null
for ($i = 0; $i -lt 60 -and -not $url; $i++) {
    Start-Sleep -Seconds 1
    if (Test-Path $log) {
        $m = Select-String -Path $log -Pattern "https://[a-z0-9-]+\.trycloudflare\.com" | Select-Object -First 1
        if ($m) { $url = $m.Matches[0].Value }
    }
}
if (-not $url) { Stop-Process $tunnel -ErrorAction SilentlyContinue; throw "No public link after 60 s. See $log" }

Set-Clipboard $url
Write-Host ""
Write-Host "  Public demo link (copied to the clipboard):" -ForegroundColor Green
Write-Host "  $url" -ForegroundColor Yellow
Write-Host ""
Write-Host "  Put it on the slide's button: select the button, Ctrl+K, paste."
Write-Host "  It can take up to a minute before the link opens everywhere."
Write-Host ""
Read-Host "Press Enter to close the public link"
Stop-Process $tunnel -ErrorAction SilentlyContinue
Write-Host "Public link closed. The API window is still running; close it when you're done."
