# Windows x64, .NET 10 SDK, .NET Framework 4.8 and .NET Desktop runtimes 8 and 10.
# Run only on a trusted local build. Loads each palette in a separate test process.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Bundle,
    [string]$DotNet = 'dotnet.exe',
    [string]$PackageSource = 'https://api.nuget.org/v3/index.json',
    [string]$RuntimeHost = 'dotnet.exe'
)
$ErrorActionPreference = 'Stop'
$folder = (Resolve-Path -LiteralPath $Bundle).ProviderPath
$project = Join-Path $PSScriptRoot 'check-native.csproj'
$out = Join-Path ([System.IO.Path]::GetTempPath()) ('CadStudio-host-' + [guid]::NewGuid().ToString('N'))
& $DotNet build $project --configuration Release --nologo --disable-build-servers -m:1 --artifacts-path $out --source $PackageSource
if ($LASTEXITCODE -ne 0) { throw 'Failed to build the host checks.' }
$bin = Join-Path $out 'bin/check-native'
foreach ($year in 2015..2024) {
    & "$bin/release_net48/check-native.exe" $folder $year
    if ($LASTEXITCODE -ne 0) { throw "Host checks failed for $year." }
}
foreach ($runtime in 8,10) {
    $years = if ($runtime -eq 8) { 2025,2026 } else { 2025,2026,2027 }
    foreach ($year in $years) {
        & $RuntimeHost "$bin/release_net$runtime.0-windows/check-native.dll" $folder $year
        if ($LASTEXITCODE -ne 0) { throw "Host checks failed for $year on .NET $runtime." }
    }
}
