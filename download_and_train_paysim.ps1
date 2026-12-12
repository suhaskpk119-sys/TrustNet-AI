$ErrorActionPreference = 'Stop'

# TRUSTNET AI - Fetch the public PaySim CSV, verify its checksum, and train the ML model.
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot
$DataDir = Join-Path $ProjectRoot 'data\raw'
$ModelDir = Join-Path $ProjectRoot 'models'
New-Item -ItemType Directory -Force -Path $DataDir, $ModelDir | Out-Null

$CsvPath = Join-Path $DataDir 'PS_20174392719_1491204439457_log.csv'
$ExpectedSha256 = '16910f90577b0d981bf8ff289714510bb89bc71bff7d3f220f024e287e4eea6b'
$DatasetUrl = 'https://huggingface.co/datasets/vitaliy-sharandin/synthetic-fraud-detection/resolve/main/PS_20174392719_1491204439457_log.csv?download=true'

# Reuse an already-downloaded CSV if one of the common filenames exists.
$ExistingCandidates = @(
    (Join-Path $DataDir 'paysim.csv'),
    (Join-Path $DataDir 'PS_20174392719_1491204439457_log.csv')
)
$ExistingCsv = $ExistingCandidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1

if ($null -eq $ExistingCsv) {
    Write-Host 'PaySim CSV not found locally. Downloading the public copy of the Kaggle PaySim dataset...' -ForegroundColor Cyan
    Write-Host 'Expected download size: approximately 494 MB. This may take some time.' -ForegroundColor Yellow
    $TempPath = "$CsvPath.part"
    if (Test-Path -LiteralPath $TempPath) { Remove-Item -LiteralPath $TempPath -Force }

    $Curl = Get-Command curl.exe -ErrorAction SilentlyContinue
    if ($null -eq $Curl) {
        throw 'curl.exe was not found. Install/enable Windows curl, or download the Kaggle CSV manually into data\raw\.'
    }
    & curl.exe --fail --location --retry 3 --retry-delay 2 --output $TempPath $DatasetUrl
    if ($LASTEXITCODE -ne 0) {
        throw 'Dataset download failed. You can download it from https://www.kaggle.com/datasets/ealaxi/paysim1 and put the CSV in data\raw\.'
    }
    Move-Item -LiteralPath $TempPath -Destination $CsvPath -Force
    $ExistingCsv = $CsvPath
}

Write-Host "Checking dataset file: $ExistingCsv" -ForegroundColor Cyan
$ActualHash = (Get-FileHash -LiteralPath $ExistingCsv -Algorithm SHA256).Hash.ToLowerInvariant()
if ($ActualHash -ne $ExpectedSha256) {
    if ((Split-Path -Leaf $ExistingCsv) -eq 'paysim.csv') {
        Write-Warning 'The local paysim.csv has a different checksum from the published public copy. It may still be the official Kaggle file; verify that it is the original PaySim CSV.'
    } else {
        throw "Dataset checksum mismatch. Expected $ExpectedSha256 but received $ActualHash. Do not train on this file until its source is verified."
    }
}

# Create or reuse the Python environment. Python 3.13 is the project's tested target.
$VenvPython = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $VenvPython)) {
    Write-Host 'Creating .venv with Python 3.13...' -ForegroundColor Cyan
    & py -3.13 -m venv (Join-Path $ProjectRoot '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the virtual environment with Python 3.13.' }
}

Write-Host 'Installing/checking project dependencies...' -ForegroundColor Cyan
& $VenvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'pip upgrade failed.' }
& $VenvPython -m pip install -r (Join-Path $ProjectRoot 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }

Write-Host 'Training TRUSTNET AI PaySim LightGBM model...' -ForegroundColor Cyan
& $VenvPython -m ml.train_paysim --data $ExistingCsv
if ($LASTEXITCODE -ne 0) { throw 'Model training failed. Review the training error above.' }

Write-Host ''
Write-Host 'TRAINING COMPLETE' -ForegroundColor Green
Write-Host "Model:   $(Join-Path $ModelDir 'paysim_lgbm.joblib')"
Write-Host "Metrics: $(Join-Path $ModelDir 'paysim_metrics.json')"
Write-Host 'Restart TRUSTNET AI with: .\.venv\Scripts\python.exe app.py'
