param(
    [Parameter(Mandatory = $true)][int]$Disk,
    [Parameter(Mandatory = $true)][switch]$EraseOptane
)

$ErrorActionPreference = 'Stop'
if (!$EraseOptane) { throw 'Conferma la scrittura con -EraseOptane.' }
$project = Split-Path -Parent $PSScriptRoot
$image = Join-Path $project 'build\os-ai-ex.img'
$writer = Join-Path $PSScriptRoot 'flash_windows.py'
$log = Join-Path $project 'build\flash.log'
$python = (Get-Command python.exe).Source

& $python -u $writer --disk $Disk --image $image --erase-optane 2>&1 |
    ForEach-Object { "$_" } | Tee-Object -FilePath $log
exit $LASTEXITCODE
