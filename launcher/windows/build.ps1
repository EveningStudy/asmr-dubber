[CmdletBinding()]
param(
    [string]$Output = ""
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version 2.0

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
. (Join-Path $ProjectRoot "scripts\mirrors.ps1")
$Sources = @(
    @{
        Source = @(Get-ChildItem -LiteralPath $PSScriptRoot -Filter "*.cs" | Sort-Object Name | ForEach-Object { $_.FullName })
        Output = if ($Output) { $Output } else { Join-Path $ProjectRoot "ASMR-Dubber.exe" }
    }
)

$WebView = Join-Path $PSScriptRoot "webview2"
$CompilerCandidates = @(
    (Join-Path $env:WINDIR "Microsoft.NET\Framework64\v4.0.30319\csc.exe"),
    (Join-Path $env:WINDIR "Microsoft.NET\Framework\v4.0.30319\csc.exe")
)
$Compiler = $CompilerCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Compiler) {
    throw "找不到 Windows .NET Framework C# 编译器。"
}

foreach ($Item in $Sources) {
    $TemporaryOutput = Join-Path `
        ([System.IO.Path]::GetDirectoryName($Item.Output)) `
        ([System.IO.Path]::GetFileNameWithoutExtension($Item.Output) + ".new.exe")
    Remove-Item -Force -ErrorAction SilentlyContinue $TemporaryOutput
    try {
        $CompileExitCode = Invoke-ASMRDubberProcess -FilePath $Compiler `
            -ArgumentList (@(
                "/nologo",
                "/target:winexe",
                "/platform:x64",
                "/optimize+",
                "/codepage:65001",
                "/out:$TemporaryOutput",
                "/win32icon:$(Join-Path $PSScriptRoot "icon.ico")",
                "/win32manifest:$(Join-Path $PSScriptRoot "app.manifest")",
                "/reference:System.dll",
                "/reference:System.Core.dll",
                "/reference:System.Drawing.dll",
                "/reference:System.Windows.Forms.dll",
                "/reference:System.Web.Extensions.dll",
                "/reference:$(Join-Path $WebView "Microsoft.Web.WebView2.Core.dll")",
                "/reference:$(Join-Path $WebView "Microsoft.Web.WebView2.WinForms.dll")"
            ) + @($Item.Source)) `
            -WorkingDirectory $ProjectRoot
        if ($CompileExitCode -ne 0 -or -not (Test-Path $TemporaryOutput)) {
            throw "Windows 启动器编译失败（退出码 $CompileExitCode）。"
        }
        [void][System.Reflection.AssemblyName]::GetAssemblyName($TemporaryOutput)
        if (Test-Path -LiteralPath $Item.Output -PathType Leaf) {
            # Move-Item -Force does not reliably replace an existing file on
            # every supported PowerShell version. Both files are on the same
            # volume, so File.Replace gives us an atomic launcher update. A
            # running old launcher can keep its backup locked until exit; put
            # that backup below the ignored portable temp tree, not beside the
            # release executables.
            $BackupDirectory = Join-Path $ProjectRoot ".asmr-dubber\temp\launcher-backups"
            New-Item -ItemType Directory -Force -Path $BackupDirectory | Out-Null
            $BackupOutput = Join-Path $BackupDirectory (
                [System.IO.Path]::GetFileName($Item.Output) + "." +
                [guid]::NewGuid().ToString("N") + ".old"
            )
            [System.IO.File]::Replace(
                $TemporaryOutput,
                $Item.Output,
                $BackupOutput,
                $true
            )
            Remove-Item -LiteralPath $BackupOutput -Force -ErrorAction SilentlyContinue
        } else {
            [System.IO.File]::Move($TemporaryOutput, $Item.Output)
        }
    } finally {
        Remove-Item -Force -ErrorAction SilentlyContinue $TemporaryOutput
    }
    Write-Host "已生成：$($Item.Output)" -ForegroundColor Green
}
