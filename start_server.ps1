# GreenLensAI - Windows 11 Startup Script (PowerShell)
# Encoding: UTF-8

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

$PSScriptRoot = Split-Path -Parent -Path $MyInvocation.MyCommand.Definition
if (-not $PSScriptRoot) {
    $PSScriptRoot = Get-Location
}

# Colors
function Write-Color([string]$text, [ConsoleColor]$color) {
    Write-Host $text -ForegroundColor $color
}

Write-Color "==================================================" Cyan
Write-Color "  GreenLensAI 1.0 - Windows 11 System Startup     " Green
Write-Color "==================================================" Cyan

# Environment variables for UTF-8 and Hugging Face on Windows
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"

# 0. Locate Python
$PythonExec = $null
$CandidatePaths = @(
    (Join-Path $PSScriptRoot "GreenLensEnv\Scripts\python.exe"),
    (Join-Path $PSScriptRoot ".venv\Scripts\python.exe"),
    (Join-Path $PSScriptRoot "venv\Scripts\python.exe")
)

foreach ($path in $CandidatePaths) {
    if (Test-Path $path) {
        $PythonExec = $path
        break
    }
}

if (-not $PythonExec) {
    $SysPython = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($SysPython) {
        $PythonExec = $SysPython.Source
    } else {
        Write-Color "[ERROR] Python was not found! Please create a virtual environment or install Python." Red
        Write-Color "Run: setup_windows.bat or setup_windows.ps1" Yellow
        pause
        exit 1
    }
}

Write-Color "[INFO] Using Python: $PythonExec" Gray

# 1. Check PostgreSQL
Write-Color "`n[1/6] Checking PostgreSQL..." Yellow
$MaxDbRetries = 20
$DbReady = $false

for ($i = 0; $i -lt $MaxDbRetries; $i++) {
    try {
        $tcp = New-Object System.Net.Sockets.TcpClient
        $tcp.Connect("127.0.0.1", 5432)
        if ($tcp.Connected) {
            $tcp.Close()
            $DbReady = $true
            break
        }
    } catch {
        # Check if service is stopped and try starting it
        $pgService = Get-Service *postgres* -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($pgService -and $pgService.Status -ne 'Running') {
            Write-Color "   Starting $($pgService.Name) service..." Gray
            Start-Service $pgService.Name -ErrorAction SilentlyContinue
        }
        Start-Sleep -Seconds 1
    }
}

if (-not $DbReady) {
    Write-Color "[ERROR] PostgreSQL is not responding on port 5432." Red
    Write-Color "Please ensure PostgreSQL service is running." Yellow
    pause
    exit 1
}
Write-Color "[OK] PostgreSQL is active." Green

# 2. Free up ports 8000 and 3000 if occupied
Write-Color "`n[2/6] Checking ports 8000 (Django) and 3000 (Frontend)..." Yellow
function Kill-Port([int]$port) {
    try {
        $connections = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
        foreach ($conn in $connections) {
            if ($conn.OwningProcess -gt 0) {
                Write-Color "   Freeing port $port (PID: $($conn.OwningProcess))..." Gray
                Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
            }
        }
    } catch {}
}
Kill-Port 8000
Kill-Port 3000

# 3. Clean up stale Qdrant lock file
$LockFile = Join-Path $PSScriptRoot "backend_django\vectordb\.lock"
if (Test-Path $LockFile) {
    Write-Color "`n[3/6] Removing stale Qdrant lock file..." Yellow
    Remove-Item $LockFile -Force -ErrorAction SilentlyContinue
}

# 4. Prepare Logs directory
$LogDir = Join-Path $PSScriptRoot "logs"
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}
$DjangoLog = Join-Path $LogDir "django_server.log"
$DjangoErr = Join-Path $LogDir "django_server.err.log"
$FrontendLog = Join-Path $LogDir "frontend_server.log"

# Clear old logs
"" | Out-File -FilePath $DjangoLog -Encoding utf8
"" | Out-File -FilePath $DjangoErr -Encoding utf8
"" | Out-File -FilePath $FrontendLog -Encoding utf8

# 5. Start Django Backend Server
Write-Color "`n[4/6] Starting Django Backend on http://localhost:8000..." Yellow
$DjangoDir = Join-Path $PSScriptRoot "backend_django"
$DjangoProcess = Start-Process -FilePath $PythonExec `
    -ArgumentList "-u", "manage.py", "runserver", "0.0.0.0:8000" `
    -WorkingDirectory $DjangoDir `
    -RedirectStandardOutput $DjangoLog `
    -RedirectStandardError $DjangoErr `
    -NoNewWindow `
    -PassThru

# 6. Start Frontend HTTP Server
Write-Color "`n[5/6] Starting Frontend Server on http://localhost:3000..." Yellow
$FrontendDir = Join-Path $PSScriptRoot "frontend"
$FrontendProcess = Start-Process -FilePath $PythonExec `
    -ArgumentList "-u", "-m", "http.server", "3000" `
    -WorkingDirectory $FrontendDir `
    -RedirectStandardOutput $FrontendLog `
    -RedirectStandardError (Join-Path $LogDir "frontend_err.log") `
    -NoNewWindow `
    -PassThru

# 7. Health Check Loop
Write-Color "`n[6/6] Waiting for backend initialization..." Cyan
$HealthUrl = "http://127.0.0.1:8000/api/health/"
$MaxRetries = 35
$Healthy = $false

for ($r = 0; $r -lt $MaxRetries; $r++) {
    try {
        $res = Invoke-WebRequest -Uri $HealthUrl -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
        if ($res.StatusCode -eq 200) {
            $Healthy = $true
            break
        }
    } catch {
        Write-Host "." -NoNewline
        Start-Sleep -Seconds 1
    }
}
Write-Host ""

if (-not $Healthy) {
    Write-Color "`n[ERROR] Backend failed to respond after $MaxRetries seconds." Red
    Write-Color "Checking ${DjangoErr}:" Yellow
    if (Test-Path $DjangoErr) {
        Get-Content $DjangoErr -Tail 20
    }
    Stop-Process -Id $DjangoProcess.Id -Force -ErrorAction SilentlyContinue
    Stop-Process -Id $FrontendProcess.Id -Force -ErrorAction SilentlyContinue
    pause
    exit 1
}

Write-Color "`n[OK] Backend is healthy!" Green

# Open Browser
$LoginUrl = "http://localhost:3000/Pages/login.html"
Write-Color "`n==================================================" Green
Write-Color "  GreenLensAI is LIVE!                            " Green
Write-Color "  - Backend:  http://localhost:8000               " White
Write-Color "  - Frontend: http://localhost:3000               " White
Write-Color "  - Login:    $LoginUrl                           " Cyan
Write-Color "==================================================" Green
Write-Color "Opening browser to Login page..." Gray

try {
    Start-Process $LoginUrl
} catch {
    Write-Color "Please open manually: $LoginUrl" Yellow
}

Write-Color "`nPress Ctrl+C or type 'stop' in this window to stop all services." Yellow

# Keep alive loop and cleanup on exit
try {
    while ($true) {
        if ($DjangoProcess.HasExited) {
            Write-Color "`n[WARNING] Django backend exited unexpectedly!" Red
            break
        }
        if ($FrontendProcess.HasExited) {
            Write-Color "`n[WARNING] Frontend server exited unexpectedly!" Red
            break
        }
        Start-Sleep -Seconds 2
    }
} finally {
    Write-Color "`nStopping GreenLensAI services..." Yellow
    if ($DjangoProcess -and -not $DjangoProcess.HasExited) {
        Stop-Process -Id $DjangoProcess.Id -Force -ErrorAction SilentlyContinue
    }
    if ($FrontendProcess -and -not $FrontendProcess.HasExited) {
        Stop-Process -Id $FrontendProcess.Id -Force -ErrorAction SilentlyContinue
    }
    Kill-Port 8000
    Kill-Port 3000
    Write-Color "[OK] All services stopped." Green
}
