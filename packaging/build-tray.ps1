param(
    [Parameter(Mandatory=$true)][string]$Native,
    [string]$TestDirectory
)
$ErrorActionPreference = 'Stop'
$csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$output = [IO.Path]::GetFullPath((Join-Path $Native 'tray'))
if ($TestDirectory) { $TestDirectory = [IO.Path]::GetFullPath($TestDirectory) }
[void][IO.Directory]::CreateDirectory($output)
Push-Location (Join-Path $PSScriptRoot 'tray')
try {
    $options = @('/nologo','/platform:x64','/optimize+','/codepage:65001','/r:System.Drawing.dll',
        '/r:System.Web.Extensions.dll','/r:System.Windows.Forms.dll','/r:System.Net.Http.dll',
        '/r:System.Runtime.Serialization.dll','/r:System.Security.dll')
    $sources = @('Art.cs','TrayApp.cs','TrayStrings.cs','UpdateCenter.cs','UpdatePlan.cs',
        'UpdateFeed.cs','ManifestTrust.cs','/resource:PublisherKey.xml,PublisherKey.xml')
    & $csc @options /target:exe /define:BUILD_ICON "/out:$output\BuildIcon.exe" Art.cs
    if ($LASTEXITCODE) { throw 'Icon compilation failed' }
    & "$output\BuildIcon.exe" "$output\CadStudio.ico"
    if ($LASTEXITCODE) { throw 'Icon generation failed' }
    & $csc @options /target:winexe "/out:$output\CadStudio.Tray.exe" "/win32icon:$output\CadStudio.ico" /win32manifest:app.manifest @sources
    if ($LASTEXITCODE) { throw 'Tray compilation failed' }
    if ($TestDirectory) {
        [void][IO.Directory]::CreateDirectory($TestDirectory)
        & $csc @options /target:exe /main:CadStudio.TrayTests "/out:$output\TrayTests.exe" @sources TrayTests.cs
        if ($LASTEXITCODE) { throw 'Tray test compilation failed' }
        & "$output\TrayTests.exe" $TestDirectory
        if ($LASTEXITCODE) { throw 'Tray tests failed' }
        & $csc @options /target:exe /define:FEED_TESTS "/out:$output\FeedTests.exe" UpdateFeed.cs FeedTests.cs
        if ($LASTEXITCODE) { throw 'Feed test compilation failed' }
        & "$output\FeedTests.exe" (Join-Path $TestDirectory 'feed')
        if ($LASTEXITCODE) { throw 'Feed tests failed' }
        & $csc @options /target:exe /define:RELEASE_TESTS /resource:PublisherKey.xml,PublisherKey.xml "/out:$output\ReleaseTests.exe" UpdateFeed.cs ManifestTrust.cs ReleaseTests.cs
        if ($LASTEXITCODE) { throw 'Release test compilation failed' }
    }
} finally { Pop-Location }
