param([switch]$Apply)
$ErrorActionPreference = 'Stop'
$workspace = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$workspacePrefix = $workspace.TrimEnd('\') + '\'
$sourceRoot = Join-Path $workspace 'Assets\ArtSource\Characters\SixHead'
$runtimeRoot = Join-Path $workspace 'Assets\Models\Player'
$roles = @('KoreanSurvivor','GoldenMerchant','CombatMedic','FacilitiesEngineer','FitnessTrainer')
foreach ($relative in @('characters.blend','runtime-manifest.json','static-audit.json')) {
    if (!(Test-Path -LiteralPath (Join-Path $sourceRoot $relative))) { throw "Required approved source missing: $relative" }
}
foreach ($role in $roles) {
    foreach ($file in @('character.mesh','character.png')) {
        if (!(Test-Path -LiteralPath (Join-Path $runtimeRoot "$role\$file"))) { throw "Replacement missing: $role/$file" }
    }
}
if (!(Test-Path -LiteralPath (Join-Path $runtimeRoot 'humanoid.rig'))) { throw 'Replacement skeleton missing' }
$candidates = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
$treeRoots = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
function Assert-WorkspacePath([string]$path) {
    $absolute = [IO.Path]::GetFullPath($path)
    if (!$absolute.StartsWith($workspacePrefix,[StringComparison]::OrdinalIgnoreCase)) { throw "Outside workspace: $absolute" }
    if ($absolute -match '\\(?:\.git|Saves)(?:\\|$)' -or [IO.Path]::GetFileName($absolute) -match '^hideout.*\.txt$') { throw "Protected path: $absolute" }
    $current = Get-Item -LiteralPath $absolute -Force -ErrorAction SilentlyContinue
    while ($null -ne $current -and $current.FullName -ne $workspace) {
        if (($current.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw "Linked path excluded: $absolute" }
        $current = if ($current.PSIsContainer) { $current.Parent } else { $current.Directory }
        if ($null -eq $current) { break }
    }
    return $absolute
}
function Add-File([string]$path) {
    if (Test-Path -LiteralPath $path -PathType Leaf) { [void]$candidates.Add((Assert-WorkspacePath $path)) }
}
function Add-Tree([string]$relative) {
    $path = if ([IO.Path]::IsPathRooted($relative)) { [IO.Path]::GetFullPath($relative) } else { [IO.Path]::GetFullPath((Join-Path $workspace $relative)) }
    if (!(Test-Path -LiteralPath $path)) { return }
    $path = Assert-WorkspacePath $path
    [void]$treeRoots.Add($path)
    foreach ($file in Get-ChildItem -LiteralPath $path -Recurse -File -Force) { Add-File $file.FullName }
}
foreach ($directory in Get-ChildItem -LiteralPath (Join-Path $workspace 'Assets\ArtSource\Characters') -Directory) {
    if ($directory.Name -ne 'SixHead') { Add-Tree $directory.FullName }
}
foreach ($relative in @('Assets\_Archive\Characters','Assets\_Archive\BeforeTurnaroundHeads',
    'Assets\_Archive\BuildCopies\Debug\Models\Player',
    'output\character-blueprints','output\character-previews','output\six-head-base-pair','output\six-head-integration',
    '.build\character-mesh-cleanup','.build\mpfb-modular-session','.build\vroid-head','.build\vroid-head-backup',
    '.build\archive\original-source-outfits-cancelled-2026-11-22','.build\archive\reference-uniform-cancelled-2026-11-22',
    'docs\img\head_turnarounds')) { Add-Tree $relative }
foreach ($file in Get-ChildItem -LiteralPath $runtimeRoot -Recurse -File) {
    $relative = $file.FullName.Substring($runtimeRoot.Length+1)
    if ($relative -eq 'humanoid.rig' -or $relative -eq 'README.md') { continue }
    if ($relative -match '^([^\\]+)\\(character\.mesh|character\.png)$' -and $roles -contains $Matches[1]) { continue }
    Add-File $file.FullName
}
$keepTools = @('export_six_head_runtime.py','audit_six_head_runtime.py','CleanupRetiredCharacters.ps1')
foreach ($file in Get-ChildItem -LiteralPath $PSScriptRoot -Recurse -File -Force) {
    if ($file.DirectoryName -eq $PSScriptRoot -and $keepTools -contains $file.Name) { continue }
    Add-File $file.FullName
}
foreach ($name in @('도시 생존 헬스 트레이너 콘셉트 시트.png','둥근 안경의 설비 공대생.png',
    '설비_엔지니어_3D_카툰_v1.png','설비_엔지니어_3D_카툰_v1.prompt.txt',
    '전투 의무병 게임 캐릭터 시트.png','한국 생존자 주인공 레퍼런스 시트.png','황금빛 보급상의 거래 장비 시트.png')) {
    Add-File (Join-Path $workspace "docs\img\$name")
}
foreach ($file in Get-ChildItem -LiteralPath (Join-Path $workspace 'docs\licenses') -File) {
    if ($file.Name -match '_(MESHY|HIGGSFIELD)\.md$') { Add-File $file.FullName }
}
Add-File (Join-Path $workspace 'Assets\Licenses\MESHY_CHARACTER_NOTICES.txt')
foreach ($file in Get-ChildItem -LiteralPath $sourceRoot -File -Filter '*.blend1') { Add-File $file.FullName }
# Only actual character-model copies are retired in generated folders. Saves,
# animation libraries, installed Blender/tool binaries and other build data stay.
foreach ($base in @((Join-Path $workspace '.build'),(Join-Path $workspace 'Project_Tarkov'))) {
    foreach ($directory in Get-ChildItem -LiteralPath $base -Recurse -Directory -Filter Player -ErrorAction Stop) {
        if ($directory.FullName -match '\\Assets\\Models\\Player$') {
            $currentCopy = $directory.FullName -eq (Join-Path $workspace 'Project_Tarkov\x64\Debug\Assets\Models\Player')
            if ($currentCopy) {
                $copyFiles = @(Get-ChildItem -LiteralPath $directory.FullName -Recurse -File)
                $currentCopy = $copyFiles.Count -eq 11
                foreach ($copy in $copyFiles) {
                    $source = Join-Path $runtimeRoot $copy.FullName.Substring($directory.FullName.Length+1)
                    if (!(Test-Path -LiteralPath $source) -or (Get-FileHash -LiteralPath $copy.FullName).Hash -ne (Get-FileHash -LiteralPath $source).Hash) { $currentCopy=$false;break }
                }
            }
            if (!$currentCopy) { Add-Tree $directory.FullName }
        }
    }
}
$entries = @($candidates | Sort-Object | ForEach-Object {
    $item=Get-Item -LiteralPath $_
    [pscustomobject]@{path=$item.FullName.Substring($workspacePrefix.Length).Replace('\','/');bytes=$item.Length}
})
$totalBytes=($entries | Measure-Object -Property bytes -Sum).Sum
$manifestPath=Join-Path $sourceRoot 'cleanup-manifest.json'
if (Test-Path -LiteralPath $manifestPath) {
    $previous = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    if ($previous.applied) {
        $allEntries = @($previous.files) + $entries
        $entries = @($allEntries | Group-Object path | ForEach-Object { $_.Group[0] } | Sort-Object path)
        $totalBytes=($entries | Measure-Object -Property bytes -Sum).Sum
    }
}
$manifest=[ordered]@{date='2026-12-01';scope='Retired character assets and references, authorized by user';applied=$false;
    deletedFiles=$entries.Count;deletedBytes=$totalBytes;files=$entries;
    preserved=@('Five approved characters and current source','All Saves directories','Current Mixamo/Quaternius motions and source notices','Maps, weapons, UI and environment resources','Unrelated build outputs and installed tools')}
$manifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $manifestPath -Encoding utf8
Write-Output "Planned character files: $($entries.Count), $([math]::Round($totalBytes/1GB,3)) GiB"
if (!$Apply) { return }
foreach ($path in $candidates) { $verified=Assert-WorkspacePath $path;Remove-Item -LiteralPath $verified -Force }
# Remove only empty directories; never recursively delete a computed root.
foreach ($path in $treeRoots) {
    if (Test-Path -LiteralPath $path -PathType Container) {
        $directories=@(Get-ChildItem -LiteralPath $path -Recurse -Directory -Force) | Sort-Object {$_.FullName.Length} -Descending
        foreach ($directory in $directories) {
            $verified=Assert-WorkspacePath $directory.FullName
            if (@(Get-ChildItem -LiteralPath $verified -Force).Count -eq 0) { Remove-Item -LiteralPath $verified -Force }
        }
        if (@(Get-ChildItem -LiteralPath $path -Force).Count -eq 0) { Remove-Item -LiteralPath (Assert-WorkspacePath $path) -Force }
    }
}
$debugRoot=Join-Path $workspace 'Project_Tarkov\x64\Debug\Assets\Models\Player'
[void](Assert-WorkspacePath $debugRoot)
New-Item -ItemType Directory -Path $debugRoot -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $runtimeRoot 'humanoid.rig') -Destination $debugRoot
foreach ($role in $roles) {
    $destination=Join-Path $debugRoot $role
    New-Item -ItemType Directory -Path $destination -Force | Out-Null
    foreach ($file in @('character.mesh','character.png')) { Copy-Item -LiteralPath (Join-Path $runtimeRoot "$role\$file") -Destination $destination }
}
$manifest.applied=$true
$manifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $manifestPath -Encoding utf8
Write-Output 'Retired character files removed; five replacement packages synchronized to Debug Assets. No build/run.'
