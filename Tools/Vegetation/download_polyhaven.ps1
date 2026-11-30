$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$out = Join-Path $root 'Assets/ArtSource/Vegetation/PolyHaven'
foreach ($id in @('grass_medium_01','fern_02','tree_small_02','pine_tree_01')) {
    $dir = Join-Path $out $id
    New-Item -ItemType Directory -Force $dir | Out-Null
    $catalog = Invoke-RestMethod "https://api.polyhaven.com/files/$id"
    $catalog | ConvertTo-Json -Depth 20 | Set-Content "$dir/files.json" -Encoding utf8
    $info = Invoke-RestMethod "https://api.polyhaven.com/info/$id"
    $info | ConvertTo-Json -Depth 20 | Set-Content "$dir/info.json" -Encoding utf8
    $entry = $catalog.blend.'1k'.blend
    $files = @(@{path="${id}_1k.blend"; item=$entry})
    foreach ($p in $entry.include.PSObject.Properties) { $files += @{path=$p.Name;item=$p.Value} }
    $record = @()
    foreach ($f in $files) {
        $dest = Join-Path $dir $f.path
        New-Item -ItemType Directory -Force (Split-Path $dest -Parent) | Out-Null
        if (!(Test-Path -LiteralPath $dest) -or (Get-FileHash -LiteralPath $dest -Algorithm MD5).Hash.ToLower() -ne $f.item.md5) {
            Write-Output "Downloading $id / $($f.path) ($($f.item.size) bytes)"
            Invoke-WebRequest $f.item.url -OutFile "$dest.partial" -TimeoutSec 600
            if ((Get-FileHash -LiteralPath "$dest.partial" -Algorithm MD5).Hash.ToLower() -ne $f.item.md5) { throw "MD5 mismatch: $dest" }
            Move-Item -LiteralPath "$dest.partial" -Destination $dest -Force
        }
        $record += @{path=$f.path;url=$f.item.url;md5=$f.item.md5;sha256=(Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash.ToLower()}
    }
    @{asset=$id;source="https://polyhaven.com/a/$id";license='CC0-1.0';files=$record} | ConvertTo-Json -Depth 10 | Set-Content "$dir/acquisition.json" -Encoding utf8
    Write-Output "Verified $id"
}
Invoke-WebRequest 'https://polyhaven.com/license' -OutFile "$out/license.html"
Invoke-WebRequest 'https://creativecommons.org/publicdomain/zero/1.0/legalcode.txt' -OutFile "$out/CC0-1.0.txt"
