# Starts the demo and gives it a public https link for the presentation.
#
#   powershell -ExecutionPolicy Bypass -File demo\start_public.ps1
#
# 1. builds the page, 2. starts the API (it serves the page too) in its own window,
# 3. opens a free Cloudflare quick tunnel and copies the public link to the clipboard.
# The link works while this window stays open; it changes every time you run this.
#
# Permanent link: put the https address of the GitHub repository in demo\tools\pages-repo.txt
# (or pass -PagesRepo). The script then pushes the new tunnel address to that repository's
# gh-pages branch (only the forwarding page and link.json live there, so main stays clean).
# With Pages serving that branch, https://<owner>.github.io/<repo>/ always forwards to the
# running demo, and shows "offline" after you close it.
param([int]$Port = 8000, [string]$PagesRepo = "", [string]$PagesBranch = "gh-pages")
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

$pagesFile = Join-Path $PSScriptRoot "tools\pages-repo.txt"
if (-not $PagesRepo -and (Test-Path $pagesFile)) { $PagesRepo = (Get-Content $pagesFile -Raw).Trim() }

# Writes link.json (and the forwarding page) to the Pages repository. Never stops the demo.
function Publish-Link([string]$Url, [bool]$Live) {
    if (-not $PagesRepo) { return }
    $dir = Join-Path $PSScriptRoot "tools\pages"
    try {
        $ErrorActionPreference = "Continue"
        if (-not (Test-Path (Join-Path $dir ".git"))) {
            New-Item -ItemType Directory -Force $dir | Out-Null
            git -C $dir init -q 2>&1 | Out-Null
            git -C $dir remote add origin $PagesRepo 2>&1 | Out-Null
        }
        # Start from the branch on GitHub; the very first time it doesn't exist yet.
        git -C $dir fetch -q origin $PagesBranch 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) { git -C $dir checkout -q -f -B $PagesBranch FETCH_HEAD 2>&1 | Out-Null }
        else { git -C $dir checkout -q --orphan $PagesBranch 2>&1 | Out-Null }
        Copy-Item -Force (Join-Path $PSScriptRoot "link-page\index.html") (Join-Path $dir "index.html")
        $info = [ordered]@{ url = $Url; live = $Live; updated = (Get-Date).ToUniversalTime().ToString("o") }
        [IO.File]::WriteAllText((Join-Path $dir "link.json"), ($info | ConvertTo-Json))
        git -C $dir add index.html link.json 2>&1 | Out-Null
        git -C $dir commit -q -m ($(if ($Live) { "Demo online: $Url" } else { "Demo offline" })) 2>&1 | Out-Null
        git -C $dir push -q origin "HEAD:$PagesBranch" 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "git push failed" }
        $owner, $name = ($PagesRepo -replace '\.git$', '').Split('/')[-2..-1]
        Write-Host "  Permanent link updated: https://$($owner.ToLower()).github.io/$name/" -ForegroundColor Green
    } catch {
        Write-Host "  Couldn't update the permanent link ($_). The tunnel link above still works." -ForegroundColor Yellow
    } finally { $ErrorActionPreference = "Stop" }
}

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
Publish-Link $url $true
Write-Host ""
Read-Host "Press Enter to close the public link"
Stop-Process $tunnel -ErrorAction SilentlyContinue
Publish-Link $url $false
Write-Host "Public link closed. The API window is still running; close it when you're done."
