[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$PythonExe, [string]$Root = $PSScriptRoot)
$ErrorActionPreference = 'Stop'
if ((Split-Path -Leaf $Root) -ne 'TaskTimer-4-DEV') { throw 'Only TaskTimer-4-DEV is allowed.' }
if (-not (Test-Path -LiteralPath $Root)) { New-Item -ItemType Directory -Path $Root | Out-Null }
Set-Location -LiteralPath $Root
& $PythonExe -c "import sys,struct; assert sys.version_info[:2] == (3,12); assert struct.calcsize('P') == 8"
if ($LASTEXITCODE -ne 0) { throw 'The reference build requires Python 3.12 x64.' }
$venv = Join-Path $Root '.venv-v4'
if (Test-Path -LiteralPath $venv) { throw '.venv-v4 already exists. Reuse it or choose a fresh checkout; it will not be overwritten.' }
& $PythonExe -m venv $venv
if ($LASTEXITCODE -ne 0) { throw 'venv creation failed.' }
$python = Join-Path $venv 'Scripts\python.exe'
$requirements = Join-Path $PSScriptRoot 'requirements-v4-build.txt'
if (-not (Test-Path -LiteralPath $requirements)) { $requirements = Join-Path $PSScriptRoot 'files\requirements-v4-build.txt' }
& $python -m pip install --only-binary=:all: --requirement $requirements
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. No source install or launch was performed.' }
& $python -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency compatibility check failed.' }
Write-Host 'PASS Environment prepared. Run verify, install, test, launch in that order.'
