# Requires Windows x64 and the .NET 10 SDK. Example:
# ./packaging/build-native.ps1 -Year 2026 -OutputDirectory ./build/palette-2026
# Pass -AutoCADDirectory to use local managed API assemblies instead of NuGet.
# -UseUpdatedApi is for checking the .NET 10 updates of AutoCAD 2025 and 2026.
[CmdletBinding()]
param(
    [ValidateSet('2015','2016','2017','2018','2019','2020','2021','2022','2023','2024','2025','2026','2027')]
    [string]$Year = '2027',
    [Parameter(Mandatory)][string]$OutputDirectory,
    [string]$AutoCADDirectory,
    [string]$DotNet = 'dotnet.exe',
    [string]$PackageSource = 'https://api.nuget.org/v3/index.json',
    [switch]$UseUpdatedApi
)

$ErrorActionPreference = 'Stop'
if ($UseUpdatedApi -and $Year -notin '2025','2026') {
    throw '-UseUpdatedApi applies only to AutoCAD 2025 or 2026.'
}
$project = Join-Path $PSScriptRoot '../sheet-studio/native/CadStudio.Palette.csproj'
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
$artifacts = Join-Path ([System.IO.Path]::GetTempPath()) ('CadStudio-' + [guid]::NewGuid().ToString('N'))
$buildArgs = @(
    'build', $project, '--configuration', 'Release', '--nologo',
    '--disable-build-servers', '--artifacts-path', $artifacts,
    '--source', $PackageSource,
    "-p:AutoCADYear=$Year", "-p:UseUpdatedApi=$($UseUpdatedApi.IsPresent)"
)
if ($AutoCADDirectory) {
    $resolved = (Resolve-Path -LiteralPath $AutoCADDirectory).ProviderPath
    foreach ($assembly in 'accoremgd.dll','acdbmgd.dll','acmgd.dll') {
        if (!(Test-Path -LiteralPath (Join-Path $resolved $assembly) -PathType Leaf)) {
            throw "AutoCAD API assembly missing: $assembly"
        }
    }
    $buildArgs += "-p:AutoCADDirectory=$resolved"
}
& $DotNet @buildArgs
if ($LASTEXITCODE -ne 0) { throw "Native build failed for AutoCAD $Year." }

$source = Join-Path $artifacts 'bin/CadStudio.Palette/release'
$deliverables = @(
    'CadStudio.Palette.dll',
    'Microsoft.Web.WebView2.Wpf.dll',
    'Microsoft.Web.WebView2.Core.dll',
    'runtimes/win-x64/native/WebView2Loader.dll'
)
foreach ($file in $deliverables) {
    $path = Join-Path $source $file
    if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing $file" }
    if ($file -ne 'CadStudio.Palette.dll') {
        $signature = Get-AuthenticodeSignature -LiteralPath $path
        if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation,') {
            throw "Unexpected WebView2 signature on $file"
        }
    }
}
# The Autodesk API belongs to the host. Never ship its DLLs with the plugin.
[void][System.IO.Directory]::CreateDirectory($out)
foreach ($file in $deliverables) {
    Copy-Item -LiteralPath (Join-Path $source $file) -Destination $out
}
Write-Host "AutoCAD $Year palette ready in $out"
