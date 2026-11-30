$ErrorActionPreference='Stop'
$root=Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$source=Join-Path $root 'Assets/ArtSource/Environment/PolyHaven'
$output=Join-Path $root 'Assets/Textures/Environment'
foreach($id in @('brick_wall_10','concrete_wall_006','rusty_metal_04','wood_planks_dirt','asphalt_02','forest_ground_04')) {
    $dir=Join-Path $source $id
    New-Item -ItemType Directory -Force $dir,"$output/$id" | Out-Null
    $catalog=Invoke-RestMethod "https://api.polyhaven.com/files/$id"
    $catalog | ConvertTo-Json -Depth 20 | Set-Content "$dir/files.json" -Encoding utf8
    Invoke-RestMethod "https://api.polyhaven.com/info/$id" | ConvertTo-Json -Depth 20 | Set-Content "$dir/info.json" -Encoding utf8
    $records=@()
    foreach($map in @('Diffuse','nor_gl','arm')) {
        $file=$catalog.$map.'1k'.jpg
        $dest="$output/$id/$map.jpg"
        if(!(Test-Path -LiteralPath $dest) -or (Get-FileHash -LiteralPath $dest -Algorithm MD5).Hash.ToLower() -ne $file.md5) {
            Invoke-WebRequest $file.url -OutFile "$dest.partial" -TimeoutSec 180
            if((Get-FileHash -LiteralPath "$dest.partial" -Algorithm MD5).Hash.ToLower() -ne $file.md5) {throw "MD5 mismatch: $id/$map"}
            Move-Item -LiteralPath "$dest.partial" -Destination $dest -Force
        }
        $records+=@{map=$map;url=$file.url;md5=$file.md5;sha256=(Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash.ToLower()}
    }
    @{asset=$id;license='CC0-1.0';source="https://polyhaven.com/a/$id";files=$records} | ConvertTo-Json -Depth 10 | Set-Content "$dir/acquisition.json" -Encoding utf8
    Write-Output "Verified $id"
}
