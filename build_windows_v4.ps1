[CmdletBinding()]
param([string]$PythonExe = '', [switch]$BuildInstaller, [string]$IsccExe = '', [switch]$ReleaseCompliance)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not $PythonExe) { $PythonExe = Join-Path $PSScriptRoot '.venv-v4\Scripts\python.exe' }
if (-not (Test-Path -LiteralPath $PythonExe)) { throw 'Prepare a clean x64 build environment with prepare_environment.ps1 first.' }
# Never resolve Qt/ICU against unrelated tools injected by a host application's PATH.
if ($BuildInstaller -and -not $IsccExe) {
    $innoCommand = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($innoCommand) { $IsccExe = $innoCommand.Source }
}
$pythonFolder = Split-Path -Parent (Resolve-Path -LiteralPath $PythonExe).Path
$env:PATH = @($pythonFolder,(Join-Path $env:SystemRoot 'System32'),(Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0'),$env:SystemRoot) -join ';'
foreach ($variable in @('PYTHONPATH','PYTHONHOME','QT_PLUGIN_PATH','QML2_IMPORT_PATH')) { Remove-Item -LiteralPath ('Env:\'+$variable) -ErrorAction SilentlyContinue }
$env:PYTHONUTF8='1'
& $PythonExe -c "import sys,struct; assert sys.platform == 'win32'; assert struct.calcsize('P') == 8; assert sys.version_info[:2] == (3,12)"
if ($LASTEXITCODE -ne 0) { throw 'A real Windows x64 Python is required; cross compilation is not supported.' }
& $PythonExe -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed.' }
& $PythonExe -B (Join-Path $PSScriptRoot 'tools\run_checks.py') --report (Join-Path $PSScriptRoot 'reports\windows-source-tests.json')
if ($LASTEXITCODE -ne 0) { throw 'Source tests failed; build stopped.' }
& $PythonExe -B (Join-Path $PSScriptRoot 'tools\gui_smoke.py') --quick
if ($LASTEXITCODE -ne 0) { throw 'Real GUI smoke failed; build stopped.' }
$build = Join-Path $PSScriptRoot 'build\v4'
$dist = Join-Path $PSScriptRoot 'dist\v4'
if (Test-Path -LiteralPath $dist) {
    $oldBuild=Join-Path $PSScriptRoot ('dist\v4-previous-'+(Get-Date -Format 'yyyyMMdd-HHmmss'))
    foreach($candidate in @($dist,$oldBuild)) {
        if(-not [IO.Path]::GetFullPath($candidate).StartsWith($PSScriptRoot+'\',[StringComparison]::OrdinalIgnoreCase)){throw 'Unsafe build archive path'}
    }
    if((Get-Item -LiteralPath $dist).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Linked build directory refused'}
    Move-Item -LiteralPath $dist -Destination $oldBuild
    Write-Host ('Previous build preserved: '+$oldBuild)
}
if ([IO.Path]::GetFullPath($build) -ne [IO.Path]::GetFullPath((Join-Path $PSScriptRoot 'build\v4'))) { throw 'Unsafe build cleanup path' }
if (Test-Path -LiteralPath $build) { Remove-Item -LiteralPath $build -Recurse -Force }
& $PythonExe -m PyInstaller --clean --noconfirm --workpath $build --distpath $dist (Join-Path $PSScriptRoot 'TaskTimer.spec')
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed.' }
$licenseReport = Join-Path $PSScriptRoot 'reports\windows-release-licenses.json'
$licenseArgs = @('-B', (Join-Path $PSScriptRoot 'tools\collect_release_licenses.py'), '--bundle', (Join-Path $dist 'TaskTimer'), '--report', $licenseReport)
if ($ReleaseCompliance) { $licenseArgs += '--require-reviewed' }
& $PythonExe @licenseArgs
if ($LASTEXITCODE -ne 0) { throw 'License collection or release review failed. Installer not compiled.' }
$licenseResult = Get-Content -LiteralPath $licenseReport -Raw -Encoding UTF8 | ConvertFrom-Json
if ($licenseResult.status -ne 'OWNER_REVIEW_RECORDED') { Write-Warning 'LOCAL TEST BUILD ONLY: license/source review is incomplete. Do not publish.' }
& $PythonExe -B (Join-Path $PSScriptRoot 'tools\verify_frozen.py') --bundle (Join-Path $dist 'TaskTimer') --output (Join-Path $PSScriptRoot 'reports\windows-frozen-check.json')
if ($LASTEXITCODE -ne 0) { throw 'Frozen application check failed. No release was declared.' }
if ($BuildInstaller) {
    if (-not $IsccExe) {
        $command = Get-Command ISCC.exe -ErrorAction SilentlyContinue
        if ($command) { $IsccExe = $command.Source }
    }
    if (-not $IsccExe) { throw 'Pass -IsccExe with an installed Inno Setup compiler.' }
    & $IsccExe (Join-Path $PSScriptRoot 'build_installer.iss')
    if ($LASTEXITCODE -ne 0) { throw 'Installer compilation failed.' }
    $installerDir = Join-Path $PSScriptRoot 'dist\v4-installer'
    $installer = Join-Path $installerDir 'TaskTimer_4.0_Setup.exe'
    if (-not (Test-Path -LiteralPath $installer -PathType Leaf)) { throw 'Expected installer missing.' }
    $installerHash = (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash.ToLowerInvariant()
    Set-Content -LiteralPath (Join-Path $installerDir 'SHA256SUMS.txt') -Encoding ASCII -Value ($installerHash + '  TaskTimer_4.0_Setup.exe')
    Copy-Item -LiteralPath $licenseReport -Destination (Join-Path $installerDir 'BUILD_LICENSE_REPORT.json') -Force

}
Write-Host ('PASS Build and local frozen smoke completed. License review: ' + $licenseResult.status + '. CLEAN WINDOWS VM ACCEPTANCE IS STILL REQUIRED.')
