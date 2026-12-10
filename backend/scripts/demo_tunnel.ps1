# Bat buoi E2E / demo online bang MOT lenh: mo Cloudflare Tunnel, lay link https, bat backend Sepolia dung link do.
# Chay o goc repo (PowerShell):
#     powershell -ExecutionPolicy Bypass -File backend/scripts/demo_tunnel.ps1
# Gui link in ra cho nhom (moi nguoi mo tren may minh, MetaMask chon Sepolia). Ctrl+C de tat ca backend lan tunnel.
# Tham so them chuyen thang cho demo_sepolia.py, vd: -File backend/scripts/demo_tunnel.ps1 --skip-build
# Can cai cloudflared mot lan: winget install --id Cloudflare.cloudflared -e
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$py = Join-Path $repo ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Host "Khong thay .venv o goc repo ($py)"; exit 1 }

$cf = (Get-Command cloudflared -ErrorAction SilentlyContinue).Source
if (-not $cf) {
    foreach ($p in @("${env:ProgramFiles(x86)}\cloudflared\cloudflared.exe", "$env:ProgramFiles\cloudflared\cloudflared.exe")) {
        if (Test-Path $p) { $cf = $p; break }
    }
}
if (-not $cf) { Write-Host "Chua co cloudflared: winget install --id Cloudflare.cloudflared -e"; exit 1 }

$busy = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if ($busy) { Write-Host "Cong 8000 dang bi tien trinh khac dung (PID $($busy[0].OwningProcess)), tat no truoc"; exit 1 }

$log = Join-Path $env:TEMP "depegguard-tunnel.log"
Remove-Item $log -ErrorAction SilentlyContinue
# cloudflared ghi log (co dong link) ra stderr
$tunnel = Start-Process -FilePath $cf -ArgumentList "tunnel", "--no-autoupdate", "--url", "http://localhost:8000" `
    -RedirectStandardError $log -WindowStyle Hidden -PassThru
try {
    $url = $null
    for ($i = 0; $i -lt 60 -and -not $url; $i++) {
        Start-Sleep -Seconds 1
        if ($tunnel.HasExited) { break }
        if (Test-Path $log) {
            $m = Select-String -Path $log -Pattern 'https://[a-z0-9-]+\.trycloudflare\.com' | Select-Object -First 1
            if ($m) { $url = $m.Matches[0].Value }
        }
    }
    if (-not $url) { Write-Host "Khong lay duoc link tunnel (mang chan Cloudflare?). Xem log: $log"; exit 1 }
    Write-Host ""
    Write-Host "=== Link gui nhom: $url ==="
    Write-Host ""
    & $py (Join-Path $repo "backend\scripts\demo_sepolia.py") --origin $url --check @args
}
finally {
    if ($tunnel -and -not $tunnel.HasExited) { Stop-Process -Id $tunnel.Id -Force }
    Write-Host "Da tat tunnel. Link cu khong con dung duoc."
}
