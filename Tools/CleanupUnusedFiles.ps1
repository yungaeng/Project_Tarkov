param([switch]$Apply)
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..')).TrimEnd('\')
$prefix = $root.TrimEnd('\') + '\'
$targets = [Collections.Generic.Dictionary[string,string]]::new([StringComparer]::OrdinalIgnoreCase)
function Add-Candidate($file, [string]$reason) {
    $path = [IO.Path]::GetFullPath($file.FullName)
    if (!$path.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)) { throw "Outside workspace: $path" }
    if ($path -match '\\(Saves|\.git)\\' -or $file.Name -match '^hideout.*\.txt$') { return }
    $cursor = $file
    while ($cursor.FullName -ne $root) {
        if ($null -eq $cursor) { throw "Cannot resolve workspace ancestor: $path" }
        if ($cursor.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Linked path: $path" }
        $cursor = if ($cursor -is [IO.DirectoryInfo]) { $cursor.Parent } else { $cursor.Directory }
    }
    $targets[$path] = $reason
}
foreach ($relative in @('Assets/_Archive/BuildCopies','Assets/_Archive/Characters')) {
    $path = Join-Path $root $relative
    if (Test-Path -LiteralPath $path) {
        Get-ChildItem -LiteralPath $path -Recurse -File | Where-Object Extension -in '.fbx','.mesh','.png','.anim','.zip' | ForEach-Object { Add-Candidate $_ 'Retired runtime copy or retired character archive' }
    }
}
foreach ($pack in @('KayKit_CharacterAnimations','Quaternius_UniversalAnimationLibrary2')) {
    $path = Join-Path $root "Assets/_Archive/Animations/ThirdParty/$pack"
    if (Test-Path -LiteralPath $path) {
        Get-ChildItem -LiteralPath $path -Recurse -File | Where-Object Extension -in '.glb','.gltf','.bin','.blend','.png','.fbx','.zip' | ForEach-Object { Add-Candidate $_ 'Unselected animation pack/model/image; provenance and licenses retained' }
    }
}
Get-ChildItem -LiteralPath (Join-Path $root 'Assets/ArtSource') -Recurse -File -Filter '*.blend1' | ForEach-Object {
    if (Test-Path -LiteralPath ($_.FullName -replace '\.blend1$','.blend')) { Add-Candidate $_ 'Blender automatic backup with current editable source present' }
}
foreach ($relative in @('.build/backpack-check','.build/pelican-check','.build/pelican-ui-check','Project_Tarkov/Project_Tarkov/x64','Tools/Characters/__pycache__')) {
    $path = Join-Path $root $relative
    if (Test-Path -LiteralPath $path) {
        Get-ChildItem -LiteralPath $path -Recurse -File | Where-Object { $_.LastWriteTime -lt [datetime]'2026-11-19' } | ForEach-Object { Add-Candidate $_ 'Old generated check/compiler/cache output' }
    }
}
$records = @(foreach ($path in ($targets.Keys | Sort-Object)) {
    $file = Get-Item -LiteralPath $path
    [pscustomobject][ordered]@{path=$path.Substring($prefix.Length).Replace('\','/');bytes=$file.Length;lastWriteTime=$file.LastWriteTime.ToString('o');sha256=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash;reason=$targets[$path]}
})
$total = ($records | Measure-Object bytes -Sum).Sum
if ($Apply -and $records.Count) {
    $manifest = Join-Path $root 'Assets/_Archive/cleanup-2026-12-03.json'
    if (Test-Path -LiteralPath $manifest) { throw 'Cleanup manifest already exists; refusing overwrite' }
    [ordered]@{date='2026-12-03';basis='Explicit user request; selected obsolete files, not age alone';files=$records;totalBytes=$total} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $manifest -Encoding utf8
    foreach ($path in $targets.Keys) { Remove-Item -LiteralPath $path -Force }
}
[pscustomobject]@{Applied=[bool]$Apply;Files=$records.Count;MiB=[math]::Round($total/1MB,2)} | Format-List
