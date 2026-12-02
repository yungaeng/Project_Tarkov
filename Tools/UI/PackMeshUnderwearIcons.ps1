#requires -PSEdition Desktop
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
public static class MeshIconPacker {
    public static int Pack(string atlas, string folder, string output) {
        int[] cells={5,6,15}; string[] names={"undershirt","underpants","trunks"};
        using(var original=new Bitmap(atlas))
        using(var result=original.Clone(new Rectangle(0,0,original.Width,original.Height),PixelFormat.Format32bppArgb)) {
            Rectangle[] regions=new Rectangle[3];
            using(var g=Graphics.FromImage(result)) {
                g.CompositingMode=CompositingMode.SourceCopy;
                g.InterpolationMode=InterpolationMode.HighQualityBicubic;
                g.PixelOffsetMode=PixelOffsetMode.HighQuality;
                for(int i=0;i<3;i++) {
                    int col=cells[i]%4,row=cells[i]/4;
                    regions[i]=Rectangle.FromLTRB(original.Width*col/4,original.Height*row/4,original.Width*(col+1)/4,original.Height*(row+1)/4);
                    using(var tile=new Bitmap(System.IO.Path.Combine(folder,names[i]+".png")))
                        g.DrawImage(tile,regions[i],new Rectangle(0,0,tile.Width,tile.Height),GraphicsUnit.Pixel);
                }
            }
            int changed=0;
            for(int y=0;y<original.Height;y++)for(int x=0;x<original.Width;x++) {
                if(original.GetPixel(x,y).ToArgb()==result.GetPixel(x,y).ToArgb())continue;
                bool allowed=false;foreach(var region in regions)if(region.Contains(x,y))allowed=true;
                if(!allowed)throw new Exception("Non-underwear tile changed");
                changed++;
            }
            result.Save(output,ImageFormat.Png);return changed;
        }
    }
}
'@
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$source=Join-Path $root 'Assets/ArtSource/UI/UnderwearMeshIcons20261203'
$audit=Join-Path $root '.build/underwear-mesh-icons-20261203'
New-Item -ItemType Directory -Force -Path $audit|Out-Null
$atlas=Join-Path $root 'Assets/UI/items.png'
$backup=Join-Path $audit 'items-before.png'
if(Test-Path -LiteralPath $backup){throw 'Audit backup already exists; preserve the previous application.'}
$render=Get-Content (Join-Path $source 'render-manifest.json') -Raw|ConvertFrom-Json
foreach($entry in $render.records){
    if((Get-FileHash (Join-Path $root $entry.source_mesh)).Hash -ne $entry.mesh_sha256){throw 'Rendered mesh is stale'}
    if((Get-FileHash (Join-Path $root $entry.image)).Hash -ne $entry.image_sha256){throw 'Rendered image differs'}
}
Copy-Item -LiteralPath $atlas -Destination $backup
$packed=Join-Path $audit 'items-packed.png'
$changed=[MeshIconPacker]::Pack($atlas,$source,$packed)
Copy-Item -LiteralPath $packed -Destination $atlas
$record=[ordered]@{date='2026-12-03';method='Direct runtime mesh/palette render; no generated redesign';cells=@(5,6,15);changed_pixels=$changed;outside_target_changed_pixels=0;before_sha256=(Get-FileHash $backup).Hash.ToLowerInvariant();after_sha256=(Get-FileHash $atlas).Hash.ToLowerInvariant();render_manifest='Assets/ArtSource/UI/UnderwearMeshIcons20261203/render-manifest.json';uv_and_item_order='unchanged';game_execution='not performed'}
$record|ConvertTo-Json -Depth 4|Set-Content (Join-Path $source 'atlas-manifest.json') -Encoding utf8
$record|ConvertTo-Json -Depth 4
