# Windows x64, .NET Framework 4.8 and the verified WebView2 NuGet package.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$OutputDirectory,
    [Parameter(Mandatory)][string]$WebView
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $WebView).ProviderPath
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
$csc = Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
$files = @(
    'lib/net462/Microsoft.Web.WebView2.Core.dll',
    'lib/net462/Microsoft.Web.WebView2.WinForms.dll',
    'runtimes/win-x64/native/WebView2Loader.dll'
)
foreach ($file in $files) {
    $sign = Get-AuthenticodeSignature -LiteralPath (Join-Path $root $file)
    if ($sign.Status -ne 'Valid' -or $sign.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation,') {
        throw "Unverified WebView2 component: $file"
    }
}
[void][System.IO.Directory]::CreateDirectory($out)
foreach ($file in $files) {
    Copy-Item -LiteralPath (Join-Path $root $file) -Destination $out
}
$arguments = @(
    '/nologo', '/target:winexe', '/platform:x64', '/codepage:65001', '/optimize+',
    '/r:System.Web.Extensions.dll', '/r:System.Drawing.dll', '/r:System.Windows.Forms.dll',
    "/r:$out/Microsoft.Web.WebView2.Core.dll", "/r:$out/Microsoft.Web.WebView2.WinForms.dll",
    "/out:$out/CadStudio.Window.exe", (Join-Path $PSScriptRoot 'compat/CadWindow.cs'),
    (Join-Path $PSScriptRoot '../sheet-studio/native/NativeLanguage.cs')
)
& $csc @arguments
if ($LASTEXITCODE -ne 0) { throw "Window build failed, exit code $LASTEXITCODE" }
