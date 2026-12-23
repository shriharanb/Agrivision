# GreenLensAI - Windows 11 One-Click Setup Script
# Encoding: UTF-8

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

$PSScriptRoot = Split-Path -Parent -Path $MyInvocation.MyCommand.Definition
if (-not $PSScriptRoot) { $PSScriptRoot = Get-Location }

function Write-Color([string]$text, [ConsoleColor]$color) {
    Write-Host $text -ForegroundColor $color
}

Write-Color "==================================================" Cyan
Write-Color "   GreenLensAI - Windows 11 Environment Setup     " Green
Write-Color "==================================================" Cyan

$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

# 1. Check Python
Write-Color "`n[1/5] Checking Python installation..." Yellow
$pythonCmd = Get-Command python.exe -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    Write-Color "[ERROR] Python is not installed or not in your PATH." Red
    Write-Color "Please install Python 3.10, 3.11, or 3.12 from python.org." Yellow
    pause
    exit 1
}
$pyVer = & python.exe --version
Write-Color "   Found: $pyVer" Green

# 2. Virtual Environment
Write-Color "`n[2/5] Setting up virtual environment (GreenLensEnv)..." Yellow
$VenvDir = Join-Path $PSScriptRoot "GreenLensEnv"
$PythonExec = Join-Path $VenvDir "Scripts\python.exe"

if (-not (Test-Path $PythonExec)) {
    Write-Color "   Creating virtual environment..." Gray
    python.exe -m venv GreenLensEnv
} else {
    Write-Color "   Virtual environment already exists." Green
}

# 3. Install Dependencies
Write-Color "`n[3/5] Installing dependencies..." Yellow
& $PythonExec -m pip install --upgrade pip

# Check for NVIDIA GPU
$hasNvidia = $false
try {
    $gpu = Get-CimInstance Win32_VideoController | Where-Object { $_.Name -like "*NVIDIA*" }
    if ($gpu) { $hasNvidia = $true }
} catch {}

if ($hasNvidia) {
    Write-Color "   NVIDIA GPU detected. Installing PyTorch with CUDA support..." Gray
    & $PythonExec -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124
} else {
    Write-Color "   No NVIDIA GPU detected. Installing lightweight PyTorch CPU..." Gray
    & $PythonExec -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
}

Write-Color "   Installing remaining requirements..." Gray
& $PythonExec -m pip install -r (Join-Path $PSScriptRoot "requirements.txt")

# 4. Environment (.env) Configuration
Write-Color "`n[4/5] Checking configuration (.env)..." Yellow
$EnvFile = Join-Path $PSScriptRoot ".env"
$EnvExample = Join-Path $PSScriptRoot ".env.example"

if (-not (Test-Path $EnvFile)) {
    if (Test-Path $EnvExample) {
        Copy-Item $EnvExample $EnvFile
        Write-Color "   Created .env from .env.example. Please review your DB credentials." Yellow
    }
} else {
    Write-Color "   .env exists." Green
}

# 5. Database Migrations
Write-Color "`n[5/5] Running database migrations..." Yellow
$DjangoDir = Join-Path $PSScriptRoot "backend_django"
try {
    & $PythonExec (Join-Path $DjangoDir "manage.py") migrate
    Write-Color "   Migrations applied successfully!" Green
} catch {
    Write-Color "   [WARNING] Could not apply migrations automatically. Please ensure PostgreSQL is running and DB exists." Yellow
}

Write-Color "`n==================================================" Green
Write-Color "  Setup Complete! You can now start the server:   " Green
Write-Color "  Run: .\start_server.ps1  or  start_server.bat   " Cyan
Write-Color "==================================================" Green
