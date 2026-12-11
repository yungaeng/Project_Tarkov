param(
    [ValidateSet('Debug','Release')][string]$Configuration = 'Release',
    [switch]$Build,
    [switch]$Run,
    [switch]$CheckOnly,
    [string]$VcpkgPath
)
$ErrorActionPreference = 'Stop'
$workspace = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
if ($CheckOnly -and ($Build -or $Run)) { throw '-CheckOnly cannot be combined with -Build or -Run.' }
function Invoke-Checked([string]$program,[string[]]$arguments) {
    & $program @arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE): $program" }
}
function Assert-RuntimeAssets {
    $assetRoot=Join-Path $workspace 'Assets'
    $manifestPath=Join-Path $assetRoot 'RuntimeAssets.json'
    if (!(Test-Path -LiteralPath $manifestPath)) { throw 'Missing Assets/RuntimeAssets.json; pull the complete repository.' }
    $manifest=Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    if ($manifest.format -ne 1 -or @($manifest.files).Count -eq 0) { throw 'Invalid runtime asset manifest.' }
    foreach ($entry in $manifest.files) {
        $path=[IO.Path]::GetFullPath((Join-Path $assetRoot $entry.path))
        if (!$path.StartsWith($assetRoot+'\',[StringComparison]::OrdinalIgnoreCase)) { throw "Invalid asset path: $($entry.path)" }
        if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing runtime asset: $($entry.path). Pull the complete repository; no manual asset download is required." }
        if ((Get-Item -LiteralPath $path).Length -ne $entry.bytes -or
            (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $entry.sha256) { throw "Runtime asset differs from manifest: $($entry.path)" }
    }
    Write-Output "Verified $(@($manifest.files).Count) runtime assets, including all 51 Mixamo motions and five character packages."
}
Assert-RuntimeAssets
$vswhereCandidates=@(
    (Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'),
    (Join-Path $env:ProgramFiles 'Microsoft Visual Studio\Installer\vswhere.exe')
)
$vswhere=$vswhereCandidates | Where-Object {Test-Path -LiteralPath $_} | Select-Object -First 1
if (!$vswhere) { throw 'Install Visual Studio 2022 or Build Tools with Desktop development with C++, MSVC v143 and a Windows SDK.' }
$vsPath=& $vswhere -latest -version '[17.0,18.0)' -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vsPath) { throw 'Visual Studio 2022 C++ tools were not found. Install MSVC v143 and a Windows SDK.' }
$msbuild=Join-Path $vsPath 'MSBuild\Current\Bin\MSBuild.exe'
if (!(Test-Path -LiteralPath $msbuild)) { throw 'MSBuild.exe was not found in the detected Visual Studio installation.' }
$git=(Get-Command git -ErrorAction Stop).Source
if ($VcpkgPath) { $selectedVcpkg=[IO.Path]::GetFullPath($VcpkgPath) }
elseif ($env:VCPKG_ROOT) { $selectedVcpkg=[IO.Path]::GetFullPath($env:VCPKG_ROOT) }
elseif (Test-Path -LiteralPath (Join-Path $env:USERPROFILE 'vcpkg\scripts\buildsystems\msbuild\vcpkg.props')) { $selectedVcpkg=Join-Path $env:USERPROFILE 'vcpkg' }
else { $selectedVcpkg=Join-Path $workspace '.build\vcpkg' }
$props=Join-Path $selectedVcpkg 'scripts\buildsystems\msbuild\vcpkg.props'
if ($CheckOnly) {
    Write-Output "Visual Studio: $vsPath"
    Write-Output "vcpkg: $selectedVcpkg"
    Write-Output "vcpkg present: $(Test-Path -LiteralPath $props)"
    Write-Output 'Check only: no download, dependency restore, build or game execution.'
    return
}
if (!(Test-Path -LiteralPath $props)) {
    $managedVcpkg=Join-Path $workspace '.build\vcpkg'
    if ($selectedVcpkg -ne $managedVcpkg) { throw "Specified vcpkg is missing or incomplete: $selectedVcpkg" }
    if (Test-Path -LiteralPath $selectedVcpkg) { throw "Incomplete managed vcpkg directory: $selectedVcpkg. Inspect it before retrying; it will not be deleted automatically." }
    New-Item -ItemType Directory -Path (Split-Path $managedVcpkg) -Force | Out-Null
    Invoke-Checked $git @('clone','--filter=blob:none','--no-checkout','https://github.com/microsoft/vcpkg.git',$managedVcpkg)
    $baseline=(Get-Content -LiteralPath (Join-Path $workspace 'vcpkg.json') -Raw | ConvertFrom-Json).'builtin-baseline'
    if ($baseline -notmatch '^[0-9a-f]{40}$') { throw 'Invalid vcpkg baseline.' }
    Invoke-Checked $git @('-C',$managedVcpkg,'checkout','--detach',$baseline)
}
$vcpkg=Join-Path $selectedVcpkg 'vcpkg.exe'
if (!(Test-Path -LiteralPath $vcpkg)) {
    Invoke-Checked (Join-Path $selectedVcpkg 'bootstrap-vcpkg.bat') @('-disableMetrics')
}
$env:VCPKG_ROOT=$selectedVcpkg
if ($Build -or $Run) {
    # Manifest restoration, DLL copies and game assets are part of MSBuild.
    Invoke-Checked $msbuild @((Join-Path $workspace 'Project_Tarkov.sln'),'/m',"/p:Configuration=$Configuration",'/p:Platform=x64',"/p:VcpkgRoot=$selectedVcpkg",'/p:VcpkgEnableManifest=true','/v:minimal')
    $exe=Join-Path $workspace "Project_Tarkov\x64\$Configuration\Project_Tarkov.exe"
    if (!(Test-Path -LiteralPath $exe)) { throw "Build did not produce the expected executable: $exe" }
    if ($Run) {
        Start-Process -FilePath $exe -WorkingDirectory (Split-Path $exe) -WindowStyle Normal
        Write-Output "Started $exe"
    } else { Write-Output "Build ready: $exe" }
} else {
    Invoke-Checked $vcpkg @('install','--triplet','x64-windows',"--x-manifest-root=$workspace",("--x-install-root="+(Join-Path $workspace 'vcpkg_installed')))
    Write-Output 'Dependencies ready. Open Project_Tarkov.sln, or run this script with -Build -Run.'
}
