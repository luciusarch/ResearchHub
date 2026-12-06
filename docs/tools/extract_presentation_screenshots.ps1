#Requires -Version 5.1
[CmdletBinding()]
param(
  [Parameter(Mandatory = $true)]
  [string] $ArchiveZip,
  [Parameter(Mandatory = $true)]
  [string] $OutputDirectory
)

$ErrorActionPreference = 'Stop'
$expectedZipSha256 = '86ae35fd018071e3aae04902808490bf0f573aaf48d880c08fee281af520d532'
$approvedScreens = @(
  @{ Path = 'screenshots/desktop-login.png'; Bytes = 58338; Sha256 = 'd9e43ab4998e2092f314f184dc495b745aabd55c86fcf8e38e864bac35c63404' },
  @{ Path = 'screenshots/dashboard-desktop.png'; Bytes = 146487; Sha256 = '77d158ec8fc9ed886324adb0621dfbf2ab37dc5fe7a5b2deabb5276b17d2a926' },
  @{ Path = 'screenshots/rh016-list.png'; Bytes = 109285; Sha256 = '470deeaaa7e4e0125da4cc6618f74cccd7099279fd577cc9afc5936445000db5' },
  @{ Path = 'screenshots/rh017-projects.png'; Bytes = 69881; Sha256 = 'e74169954f48ebf513b141db8d7b344c01320229f2966c333a9aeb09a904b8f4' },
  @{ Path = 'screenshots/rh017-kanban.png'; Bytes = 146237; Sha256 = 'e865216da5b6db3e9bacb3ab0b1b514a988b538e6e12c09168463874dac20679' },
  @{ Path = 'screenshots/rh016-application-detail.png'; Bytes = 49514; Sha256 = 'f7532a81d4456a09a02d7b399b53c3516bdd5c67d4425b60d4b86bed75ea0e0e' },
  @{ Path = 'screenshots/rh025-finance-consistency-desktop.png'; Bytes = 70797; Sha256 = '4399f799bcc9a66b33c955e7bbb0be0936907f9843ab38290404b90f13145a9c' },
  @{ Path = 'screenshots/rh025-library-security-desktop.png'; Bytes = 70342; Sha256 = '093a52e3f827a0fd44bd33198db1b5b5b1a9b5bd0d9e5c07602eb9b6ea0716ae' },
  @{ Path = 'screenshots/rh020-mentor-desktop.png'; Bytes = 67296; Sha256 = 'b95a4c24dbc36c4adec6302874f3fd7bd92071f5d3206adb1ccc5656c857e479' },
  @{ Path = 'screenshots/rh019-ranking-desktop.png'; Bytes = 101400; Sha256 = '9f6cb8e579d31c1effbd3559ce18b09ad8cc1285ae0233ff6542abab4aef1661' },
  @{ Path = 'screenshots/rh021-analytics-overview-desktop.png'; Bytes = 66569; Sha256 = '37c8764f2fca7ca3b6d32d0baee70faa540f235828a43868e7689452a2eaf9d6' },
  @{ Path = 'screenshots/rh022-overview.png'; Bytes = 75357; Sha256 = 'c888d7830c38848531ae81d91158109d72b0a6d0fb82c278f18e006831ec4cb8' },
  @{ Path = 'screenshots/rh023-users-desktop.png'; Bytes = 73238; Sha256 = 'a15da93bfc7f1c0d95c2deca73763b0d887b2e3cf750d427a1d44fac497442ca' }
)

function Get-Digest([string] $filePath) {
  $sha = [Security.Cryptography.SHA256]::Create()
  $stream = [IO.File]::OpenRead($filePath)
  try {
    return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '').ToLowerInvariant()
  } finally {
    $stream.Dispose()
    $sha.Dispose()
  }
}

if (-not (Test-Path -LiteralPath $ArchiveZip -PathType Leaf)) {
  throw "Kaynak RH-025 ZIP arşivi bulunamadı: $ArchiveZip"
}
$zipPath = (Resolve-Path -LiteralPath $ArchiveZip).ProviderPath
$actualZipSha = Get-Digest $zipPath
if ($actualZipSha -ne $expectedZipSha256) {
  throw "Kaynak ZIP SHA-256 uyuşmazlığı: beklenen $expectedZipSha256, bulunan $actualZipSha"
}

[IO.Directory]::CreateDirectory($OutputDirectory) | Out-Null
$outRoot = (Resolve-Path -LiteralPath $OutputDirectory).ProviderPath

Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [IO.Compression.ZipFile]::OpenRead($zipPath)
try {
  $entryMap = @{}
  foreach ($entry in $zip.Entries) {
    $norm = $entry.FullName.Replace('\', '/')
    $entryMap[$norm] = $entry
  }
  foreach ($item in $approvedScreens) {
    if ($item.Path -eq 'screenshots/rh025-private-project-desktop.png') {
      throw 'Yükleme karesi sunum görsellerine dahil edilemez.'
    }
    if (-not $entryMap.ContainsKey($item.Path)) {
      throw "Onaylı görsel arşivde bulunamadı: $($item.Path)"
    }
    $entry = $entryMap[$item.Path]
    $leaf = [IO.Path]::GetFileName($item.Path)
    $dest = Join-Path $outRoot $leaf
    [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $dest, $true)
    $size = (Get-Item -LiteralPath $dest).Length
    $digest = Get-Digest $dest
    if ($size -ne $item.Bytes) {
      throw "Görsel boyutu eşleşmedi ($leaf): beklenen $($item.Bytes), bulunan $size"
    }
    if ($digest -ne $item.Sha256) {
      throw "Görsel SHA-256 eşleşmedi ($leaf): beklenen $($item.Sha256), bulunan $digest"
    }
  }
} finally {
  $zip.Dispose()
}

Write-Host "PRESENTATION_SCREENSHOTS_VERIFIED count=$($approvedScreens.Count) archive_sha256=$actualZipSha output=$outRoot"