# Mechanical atlas packing only: keep generated alpha and source pixels intact.
param([switch]$Portraits)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$source=Join-Path $root 'Assets/ArtSource/UI/RuntimeStyle20261211'
if($Portraits) {
    $output=Join-Path $root 'Assets/Dialogue/Portraits'
    New-Item -ItemType Directory -Force -Path $output|Out-Null
    $faces=@('neutral','smile','worry','angry','sad','shy')
    foreach($person in @('seoyun','jia','narin','survivor','merchant')) {
        $sheet=[Drawing.Bitmap]::new((Join-Path $source ($person+'-expressions.png')))
        try {
            if($sheet.Width%3 -ne 0 -or $sheet.Height%2 -ne 0){throw "Unequal atlas cells: $person"}
            $w=[int]($sheet.Width/3);$h=[int]($sheet.Height/2)
            for($i=0;$i -lt 6;$i++) {
                $rect=[Drawing.Rectangle]::new(($i%3)*$w,[int][math]::Floor($i/3)*$h,$w,$h)
                $tile=$sheet.Clone($rect,[Drawing.Imaging.PixelFormat]::Format32bppArgb)
                try {$tile.Save((Join-Path $output ($person+'_'+$faces[$i]+'.png')),[Drawing.Imaging.ImageFormat]::Png)}finally{$tile.Dispose()}
            }
        } finally {$sheet.Dispose()}
    }
    Write-Output 'Packed 30 dialogue portraits (5 identities x 6 expressions).'
} else {
    $manifest=Get-Content (Join-Path $source 'icons-manifest.json') -Raw|ConvertFrom-Json
    $atlas=[Drawing.Bitmap]::new(1024,1280,[Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g=[Drawing.Graphics]::FromImage($atlas)
    try {
        $g.Clear([Drawing.Color]::Transparent)
        $g.CompositingMode=[Drawing.Drawing2D.CompositingMode]::SourceCopy
        foreach($entry in $manifest.tiles) {
            $tile=[Drawing.Bitmap]::new((Join-Path $source ($entry.name+'.png')))
            try {
                $target=[Drawing.Rectangle]::new(([int]$entry.cell%4)*256,[int][math]::Floor([int]$entry.cell/4)*256,256,256)
                $g.DrawImage($tile,$target,0,0,$tile.Width,$tile.Height,[Drawing.GraphicsUnit]::Pixel)
            }finally{$tile.Dispose()}
        }
        $atlas.Save((Join-Path $root 'Assets/UI/items.png'),[Drawing.Imaging.ImageFormat]::Png)
    }finally{$g.Dispose();$atlas.Dispose()}
    Write-Output 'Packed 18 runtime inventory icons, 4 columns x 5 rows.'
}
