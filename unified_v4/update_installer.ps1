param([Parameter(Mandatory=$true)][string]$Plan)
$ErrorActionPreference='Stop'
$updatePlan=Get-Content -LiteralPath $Plan -Raw -Encoding UTF8 | ConvertFrom-Json
$receipt=Join-Path (Split-Path -Parent $Plan) 'result.json'
try {
    $parentProcess=Get-Process -Id $updatePlan.pid -ErrorAction SilentlyContinue
    if ($parentProcess -and -not $parentProcess.WaitForExit(300000)) { throw 'TaskTimer is still running; update cancelled' }
    $hashAlgorithm=[System.Security.Cryptography.SHA256]::Create()
    $installerStream=[System.IO.File]::OpenRead($updatePlan.installer)
    try { $installerHash=[BitConverter]::ToString($hashAlgorithm.ComputeHash($installerStream)).Replace('-','').ToLowerInvariant() }
    finally { $installerStream.Dispose(); $hashAlgorithm.Dispose() }
    if ($installerHash -ne $updatePlan.sha256) { throw 'Installer checksum mismatch' }
    $directoryArgument='/DIR="'+$updatePlan.root+'"'
    $logArgument='/LOG="'+(Join-Path (Split-Path -Parent $Plan) 'installer.log')+'"'
    $arguments=@('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/NOCLOSEAPPLICATIONS',$directoryArgument,$logArgument)
    $setup=Start-Process -FilePath $updatePlan.installer -ArgumentList $arguments -WindowStyle Hidden -PassThru -Wait
    if ($setup.ExitCode -ne 0) { throw ('Installer exit code '+$setup.ExitCode) }
    Start-Process -FilePath $updatePlan.executable -WorkingDirectory $updatePlan.root -WindowStyle Hidden
    @{ok=$true;text='Обновление установлено.'} | ConvertTo-Json | Set-Content -LiteralPath $receipt -Encoding UTF8
    exit 0
} catch {
    @{ok=$false;text=('Обновление не установлено: '+$_.Exception.Message)} | ConvertTo-Json | Set-Content -LiteralPath $receipt -Encoding UTF8
    if (Test-Path -LiteralPath $updatePlan.executable -PathType Leaf) { Start-Process -FilePath $updatePlan.executable -WorkingDirectory $updatePlan.root -WindowStyle Hidden }
    exit 1
}
