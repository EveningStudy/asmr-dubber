[CmdletBinding()]
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Arguments
)

$ErrorActionPreference = "Stop"
$LaunchSnapshot = $env:ASMR_DUBBER_LAUNCH_SNAPSHOT
$env:ASMR_DUBBER_LAUNCH_SNAPSHOT = $null
$EnvironmentBefore = @{}
Get-ChildItem Env: | ForEach-Object { $EnvironmentBefore[$_.Name] = $_.Value }
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $Root
. (Join-Path $Root "scripts\mirrors.ps1")
$MirrorConfiguration = Get-ASMRDubberMirrorConfiguration -Root $Root
$HuggingFaceEndpoints = @(Set-ASMRDubberHuggingFaceEnvironment `
    -Configuration $MirrorConfiguration)
. (Join-Path $Root "scripts\portable-runtime.ps1")
$Paths = Initialize-ASMRDubberPortableEnvironment -Root $Root -Create
$Python = $Paths.Python
. (Join-Path $Root "scripts\windows-runtime.ps1")
. (Join-Path $PSScriptRoot "recommended-dependencies.ps1")
if (-not (Test-ASMRDubberCoreRuntime -PortableRoot $Paths.Home)) {
    & (Join-Path $PSScriptRoot "setup.ps1") -Profile Core
    if ($LASTEXITCODE -ne 0 -or -not (Test-ASMRDubberCoreRuntime -PortableRoot $Paths.Home)) {
        throw "基础运行环境准备失败。"
    }
}
$DataRoot = $Paths.Home
$SharedFFmpegBin = Enable-ASMRDubberSharedFFmpeg -DataRoot $DataRoot

if ($LaunchSnapshot -and $SharedFFmpegBin) {
    # The launcher starts Python directly with these values while nothing relevant changed.
    $Lines = @(Get-ChildItem Env: | Where-Object { $EnvironmentBefore[$_.Name] -cne $_.Value } | ForEach-Object {
        if ($_.Name -ne "PATH") { "$($_.Name)=$($_.Value)" }
        elseif ($_.Value.EndsWith($EnvironmentBefore["PATH"])) {
            "+PATH=" + $_.Value.Substring(0, $_.Value.Length - $EnvironmentBefore["PATH"].Length)
        }
    })
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $LaunchSnapshot) | Out-Null
    [System.IO.File]::WriteAllLines($LaunchSnapshot, [string[]]$Lines, (New-Object System.Text.UTF8Encoding($false)))
}

$ProcessArguments = @("-m", "asmr_dubber.cli") + $Arguments
$ExitCode = Invoke-ASMRDubberProcess -FilePath $Python `
    -ArgumentList $ProcessArguments -WorkingDirectory $Root
exit $ExitCode
