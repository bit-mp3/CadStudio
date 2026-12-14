# Windows publisher tool. The private key never goes into the application bundle.
[CmdletBinding(DefaultParameterSetName='Sign')]
param(
    [Parameter(Mandatory, ParameterSetName='Init')][switch]$Initialize,
    [Parameter(Mandatory, ParameterSetName='Sign')][string]$ReleaseDirectory
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Security
$public = Join-Path $PSScriptRoot 'tray/PublisherKey.xml'
$homePath = Join-Path $env:LOCALAPPDATA 'CadStudioPublisher'
$file = Join-Path $homePath 'feed-key.dpapi'
$purpose = [Text.Encoding]::UTF8.GetBytes('bit-mp3/CadStudio/updates/v1')
$scope = [Security.Cryptography.DataProtectionScope]::CurrentUser

function Write-NewArtifact([string]$FileName, [byte[]]$Bytes) {
    $stream = [IO.File]::Open($FileName, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
    try { $stream.Write($Bytes, 0, $Bytes.Length); $stream.Flush($true) }
    finally { $stream.Dispose() }
}

$csp = [Security.Cryptography.CspParameters]::new(24)
$csp.Flags = [Security.Cryptography.CspProviderFlags]::CreateEphemeralKey
$rsa = [Security.Cryptography.RSACryptoServiceProvider]::new(3072,$csp)
$rsa.PersistKeyInCsp = $false
try {
    if ($Initialize) {
        if ((Test-Path -LiteralPath $file) -or (Test-Path -LiteralPath $public)) {
            throw 'A signing identity already exists. Initialization is for a new distribution only.'
        }
        [void][IO.Directory]::CreateDirectory($homePath)
        $secret = $rsa.ExportCspBlob($true)
        try {
            $encrypted = [Security.Cryptography.ProtectedData]::Protect($secret,$purpose,$scope)
            Write-NewArtifact $file $encrypted
        } finally { [Array]::Clear($secret,0,$secret.Length) }
        Write-NewArtifact $public ([Text.Encoding]::ASCII.GetBytes($rsa.ToXmlString($false)))
        Write-Output 'Created the public verification key and the local protected signing key.'
        return
    }
    $dir = (Resolve-Path -LiteralPath $ReleaseDirectory).ProviderPath
    $manifest = [IO.File]::ReadAllBytes((Join-Path $dir 'CadStudio-updates.json'))
    $info = [Text.Encoding]::UTF8.GetString($manifest) | ConvertFrom-Json
    $ids = @('core','sheets','ventilation','areas','languages')
    if ($info.schema -ne 1 -or $info.packages.Count -ne $ids.Count) { throw 'Invalid release manifest.' }
    foreach ($id in $ids) {
        $p = @($info.packages | Where-Object { $_.id -ceq $id })
        if ($p.Count -ne 1) { throw 'Missing or duplicate package.' }
        $name = if ($id -eq 'core') { 'CadStudio-Setup-x64.exe' } else { "CadStudio-Update-$id-x64.exe" }
        $item = Get-Item -LiteralPath (Join-Path $dir $name)
        if ($p[0].bytes -ne $item.Length -or $p[0].sha256 -ne (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash) {
            throw "Package mismatch: $name"
        }
    }
    $secret = [Security.Cryptography.ProtectedData]::Unprotect([IO.File]::ReadAllBytes($file),$purpose,$scope)
    try { $rsa.ImportCspBlob($secret) }
    finally { [Array]::Clear($secret,0,$secret.Length) }
    if ($rsa.KeySize -ne 3072 -or $rsa.ToXmlString($false) -cne [IO.File]::ReadAllText($public).Trim()) {
        throw 'Publisher does not match the pinned public key.'
    }
    $signature = $rsa.SignData($manifest,'SHA256')
    if (!$rsa.VerifyData($manifest,'SHA256',$signature)) { throw 'Failed signature verification.' }
    Write-NewArtifact (Join-Path $dir 'CadStudio-updates.sig') $signature
    Write-Output 'Manifest signed and verified.'
} finally { $rsa.Dispose() }
