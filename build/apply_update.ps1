param(
    [Parameter(Mandatory = $true)][string]$InstallDir,
    [Parameter(Mandatory = $true)][int]$ParentId,
    [Parameter(Mandatory = $true)][string]$LogFile
)
$ErrorActionPreference = 'Stop'
$source = Join-Path $PSScriptRoot 'app'
$parent = Split-Path $InstallDir -Parent
$backup = Join-Path $PSScriptRoot 'previous'
$oldMoved = $false
$newMoved = $false
$lock = $null
try {
    $lock = [IO.File]::Open((Join-Path $parent '.bocut-install-update.lock'), 'OpenOrCreate', 'Write', 'None')
    $app = Get-Process -Id $ParentId -ErrorAction SilentlyContinue
    if ($app -and -not $app.WaitForExit(120000)) { throw 'The application did not close.' }

    Get-ChildItem -LiteralPath $InstallDir -Filter 'unins*' -File | Copy-Item -Destination $source
    Move-Item -LiteralPath $InstallDir -Destination $backup
    $oldMoved = $true
    Move-Item -LiteralPath $source -Destination $InstallDir
    $newMoved = $true
    $started = Start-Process -FilePath (Join-Path $InstallDir 'boCut.exe') -WorkingDirectory $InstallDir -PassThru
    if ($started.WaitForExit(7000)) { throw "The updated application exited with code $($started.ExitCode)." }
    $oldMoved = $false
    Remove-Item -LiteralPath $backup -Recurse -Force -ErrorAction SilentlyContinue
    Add-Content -LiteralPath $LogFile -Value 'Update installed.'
} catch {
    Add-Content -LiteralPath $LogFile -Value $_.Exception.Message -ErrorAction SilentlyContinue
    if ($oldMoved) {
        if ($newMoved) { Move-Item -LiteralPath $InstallDir -Destination $source }
        Move-Item -LiteralPath $backup -Destination $InstallDir
    }
    if (Test-Path (Join-Path $InstallDir 'boCut.exe')) {
        Start-Process -FilePath (Join-Path $InstallDir 'boCut.exe') -WorkingDirectory $InstallDir
    }
    exit 1
} finally {
    if ($lock) { $lock.Dispose() }
}
