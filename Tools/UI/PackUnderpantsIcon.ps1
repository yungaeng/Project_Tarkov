#requires -PSEdition Desktop
param([Parameter(Mandatory=$true)][string]$GeneratedImage)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
public static class InventoryTilePacker {
    public static int Replace(string atlas, string tile, string output) {
        using (var original = new Bitmap(atlas))
        using (var result = original.Clone(new Rectangle(0,0,original.Width,original.Height),PixelFormat.Format32bppArgb))
        using (var source = new Bitmap(tile)) {
            int x=original.Width*2/4, y=original.Height/4;
            var region=new Rectangle(x,y,original.Width*3/4-x,original.Height*2/4-y);
            using(var g=Graphics.FromImage(result)) {
                g.CompositingMode=CompositingMode.SourceCopy;
                g.InterpolationMode=InterpolationMode.HighQualityBicubic;
                g.PixelOffsetMode=PixelOffsetMode.HighQuality;
                g.DrawImage(source,region,new Rectangle(0,0,source.Width,source.Height),GraphicsUnit.Pixel);
            }
            int changed=0;
            for(int row=0;row<original.Height;row++)
                for(int col=0;col<original.Width;col++) {
                    bool different=original.GetPixel(col,row).ToArgb()!=result.GetPixel(col,row).ToArgb();
                    if(different && !region.Contains(col,row)) throw new Exception("Pixels outside row 2 column 3 changed");
                    if(different) changed++;
                }
            if(changed==0) throw new Exception("Replacement did not change the target tile");
            result.Save(output,ImageFormat.Png);
            return changed;
        }
    }
}
'@
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$sourceDir=Join-Path $root 'Assets/ArtSource/UI/UnderpantsIcon20261203'
$recordDir=Join-Path $root '.build/ui-icon-20261203'
New-Item -ItemType Directory -Force -Path $sourceDir,$recordDir | Out-Null
$atlas=Join-Path $root 'Assets/UI/items.png'
$backup=Join-Path $recordDir 'items-before.png'
if(Test-Path -LiteralPath $backup){throw 'Existing replacement record found; preserve it and review before repacking.'}
Copy-Item -LiteralPath $atlas -Destination $backup
$source=Join-Path $sourceDir 'generated.png'
Copy-Item -LiteralPath $GeneratedImage -Destination $source
$packed=Join-Path $recordDir 'items-packed.png'
$changed=[InventoryTilePacker]::Replace($atlas,$source,$packed)
Copy-Item -LiteralPath $packed -Destination $atlas
$record=[ordered]@{
    date='2026-12-03';tool='built-in image_gen';references=@();
    prompt='Single original generic charcoal-black full-coverage athletic briefs; broad plain waistband, smooth cotton fabric, no logo, text, lace, strings, thong, person or mannequin. Centered product-only studio rendering on opaque dark charcoal background. Independently designed from text only; no photographs or prior icons as references.';
    source='Assets/ArtSource/UI/UnderpantsIcon20261203/generated.png';
    source_sha256=(Get-FileHash -LiteralPath $source).Hash.ToLowerInvariant();
    atlas='Assets/UI/items.png';row=2;column=3;grid='4x4';
    before_sha256=(Get-FileHash -LiteralPath $backup).Hash.ToLowerInvariant();
    after_sha256=(Get-FileHash -LiteralPath $atlas).Hash.ToLowerInvariant();
    changed_pixels=$changed;outside_target_changed_pixels=0;
    uv_and_item_order='unchanged';game_execution='not performed';
    prior_runtime_validation='488 captures precede this icon-only change; no claim of rerun';
    final_package='pending rebuild; previous validation ZIP remains historical'
}
$record|ConvertTo-Json -Depth 4|Set-Content -LiteralPath (Join-Path $sourceDir 'manifest.json') -Encoding utf8
$record|ConvertTo-Json -Depth 4
