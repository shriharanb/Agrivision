# GreenLensAI - Stop All Running Services (Windows 11)

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

function Write-Color([string]$text, [ConsoleColor]$color) {
    Write-Host $text -ForegroundColor $color
}

Write-Color "[STOP] Stopping GreenLensAI Services..." Yellow

function Kill-Port([int]$port) {
    try {
        $connections = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
        foreach ($conn in $connections) {
            if ($conn.OwningProcess -gt 0) {
                Write-Color "   Terminating process on port $port (PID: $($conn.OwningProcess))..." Gray
                Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
            }
        }
    } catch {}
}

Kill-Port 8000
Kill-Port 3000

# Remove lock file if still present
$PSScriptRoot = Split-Path -Parent -Path $MyInvocation.MyCommand.Definition
if (-not $PSScriptRoot) { $PSScriptRoot = Get-Location }
$LockFile = Join-Path $PSScriptRoot "backend_django\vectordb\.lock"
if (Test-Path $LockFile) {
    Remove-Item $LockFile -Force -ErrorAction SilentlyContinue
}

Write-Color "[OK] GreenLensAI services stopped and ports cleared." Green
