param([ValidatePattern('^[A-Za-z0-9._-]+\.exe$')][string]$OutputName = '3PdF-Server.exe')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path -LiteralPath $compiler)) {
    throw 'Der C#-Compiler von .NET Framework 4 fehlt auf diesem PC.'
}
& $compiler /nologo /target:winexe /optimize+ /reference:System.Windows.Forms.dll /reference:System.Drawing.dll "/out:$projectRoot\$OutputName" "$PSScriptRoot\ServerLauncher.cs"
if ($LASTEXITCODE -ne 0) { throw 'Die Start-EXE konnte nicht erstellt werden.' }
Write-Output "Erstellt: $projectRoot\$OutputName"
