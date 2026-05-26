$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$CloudflaredExe = Join-Path $ProjectRoot "tools\cloudflared.exe"
$OutputsDir = Join-Path $ProjectRoot "outputs"
$StreamlitLog = Join-Path $OutputsDir "streamlit.log"
$StreamlitErr = Join-Path $OutputsDir "streamlit.err.log"
$TunnelLog = Join-Path $OutputsDir "cloudflared.log"
$TunnelErr = Join-Path $OutputsDir "cloudflared.err.log"
$Port = 8501
$SecretsPath = Join-Path $ProjectRoot ".streamlit\secrets.toml"
$PasswordConfigured = Test-Path $SecretsPath

if (!(Test-Path $PythonExe)) {
    throw "Python virtual environment was not found: $PythonExe. Run: python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
}

New-Item -ItemType Directory -Force -Path $OutputsDir | Out-Null

Write-Host "Starting FinReport Analyst..." -ForegroundColor Cyan

$existingListeners = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
foreach ($conn in $existingListeners) {
    Write-Host "Stopping existing process on port ${Port}: PID $($conn.OwningProcess)"
    Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
}

Start-Sleep -Seconds 1

Remove-Item -LiteralPath $StreamlitLog, $StreamlitErr -Force -ErrorAction SilentlyContinue

Start-Process `
    -FilePath $PythonExe `
    -ArgumentList @("-m", "streamlit", "run", "app.py", "--server.headless", "true", "--server.port", "$Port", "--browser.gatherUsageStats", "false") `
    -WorkingDirectory $ProjectRoot `
    -WindowStyle Hidden `
    -RedirectStandardOutput $StreamlitLog `
    -RedirectStandardError $StreamlitErr

$ready = $false
for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Seconds 1
    try {
        $response = Invoke-WebRequest -Uri "http://localhost:$Port" -UseBasicParsing -TimeoutSec 3
        if ($response.StatusCode -eq 200) {
            $ready = $true
            break
        }
    } catch {
        # Keep waiting while Streamlit starts.
    }
}

if (!$ready) {
    Write-Host "Streamlit did not respond yet. Check: $StreamlitErr" -ForegroundColor Yellow
} else {
    Write-Host "Local app is ready: http://localhost:$Port" -ForegroundColor Green
}

$publicUrl = ""
if (Test-Path $CloudflaredExe) {
    Get-Process cloudflared -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -eq $CloudflaredExe } |
        ForEach-Object {
            Write-Host "Stopping existing Cloudflare tunnel: PID $($_.Id)"
            Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue
        }

    Start-Sleep -Seconds 1

    for ($attempt = 1; $attempt -le 3 -and !$publicUrl; $attempt++) {
        if ($attempt -gt 1) {
            Write-Host "Retrying public tunnel creation (attempt $attempt of 3)..." -ForegroundColor Yellow
            Get-Process cloudflared -ErrorAction SilentlyContinue |
                Where-Object { $_.Path -eq $CloudflaredExe } |
                ForEach-Object { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue }
            Start-Sleep -Seconds 2
        }

        Remove-Item -LiteralPath $TunnelLog, $TunnelErr -Force -ErrorAction SilentlyContinue

        Start-Process `
            -FilePath $CloudflaredExe `
            -ArgumentList @("tunnel", "--url", "http://localhost:$Port", "--no-autoupdate") `
            -WorkingDirectory $ProjectRoot `
            -WindowStyle Hidden `
            -RedirectStandardOutput $TunnelLog `
            -RedirectStandardError $TunnelErr

        for ($i = 0; $i -lt 30; $i++) {
            Start-Sleep -Seconds 1
            if (Test-Path $TunnelErr) {
                $match = Select-String -Path $TunnelErr -Pattern "https://(?!api\.)[-a-z0-9]+\.trycloudflare\.com" -AllMatches -ErrorAction SilentlyContinue |
                    ForEach-Object { $_.Matches.Value } |
                    Select-Object -Last 1
                if ($match) {
                    $publicUrl = $match
                    break
                }
                if (Select-String -Path $TunnelErr -Pattern "failed to request quick Tunnel" -Quiet -ErrorAction SilentlyContinue) {
                    break
                }
            }
        }
    }
}

Write-Host ""
Write-Host "FinReport Analyst is running." -ForegroundColor Green
Write-Host "Local URL:  http://localhost:$Port"
if ($publicUrl) {
    Write-Host "Public URL: $publicUrl" -ForegroundColor Green
} else {
    Write-Host "Public URL: unavailable after retries. Run this script again or check: $TunnelErr" -ForegroundColor Yellow
}
if ($PasswordConfigured) {
    Write-Host "Password:   configured in .streamlit/secrets.toml"
} else {
    Write-Host "Password:   not configured" -ForegroundColor Yellow
}
Write-Host ""
Write-Host "Keep this computer awake while others use the public URL."
Write-Host "Quick Tunnel URLs can change after reboot; use the URL printed above each time."

$summaryPath = Join-Path $OutputsDir "latest_urls.txt"
$publicSummary = if ($publicUrl) { $publicUrl } else { "Unavailable - rerun start_finreport.bat" }
@(
    "FinReport Analyst"
    "Started at: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
    "Local URL: http://localhost:$Port"
    "Public URL: $publicSummary"
    "Password: configured separately in .streamlit/secrets.toml"
    "Note: Quick Tunnel public URLs can change after reboot."
) | Set-Content -LiteralPath $summaryPath -Encoding UTF8
