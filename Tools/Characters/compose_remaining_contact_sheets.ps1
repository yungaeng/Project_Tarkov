Add-Type -AssemblyName System.Drawing
$repositoryRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$reviewRoot = Join-Path $repositoryRoot 'Assets\ArtSource\Characters\RemainingCharactersFinal20261211'
foreach ($characterName in @('Engineer','Merchant','Survivor')) {
    foreach ($reviewKind in @('authoring','wardrobe','pose')) {
        $fileNames = @()
        $columns = 4
        if ($reviewKind -eq 'authoring') {
            foreach ($prefix in @('','hair-')) {
                foreach ($side in @('front','left','back','right')) {
                    $fileNames += "Review\$prefix$side-reference-vs-mesh.png"
                }
            }
            $tileWidth = 360; $tileHeight = 420; $rowCount = 2
        } elseif ($reviewKind -eq 'wardrobe') {
            $outfits = @('clothed','underwear')
            if ($characterName -ne 'Merchant') { $outfits += 'armored' }
            foreach ($outfit in $outfits) {
                foreach ($side in @('front','left','back','right')) {
                    $fileNames += "WardrobeReview\$outfit-$side.png"
                }
            }
            $tileWidth = 250; $tileHeight = 350; $rowCount = $outfits.Count
        } else {
            $fileNames = @('pose-idle.png','pose-walk-forward.png','pose-run-forward.png','pose-idle-crouching.png')
            $columns = 2; $tileWidth = 400; $tileHeight = 500; $rowCount = 2
            if ($characterName -eq 'Merchant') {
                $fileNames = @('pose-unarmed-walk-1.png','pose-unarmed-walk-16.png','pose-unarmed-walk-31.png','pose-farming-61.png','pose-farming-76.png','pose-farming-91.png','pose-farming-106.png','pose-farming-121.png')
                $columns = 4; $rowCount = 2
            }
        }
        $sheet = [System.Drawing.Bitmap]::new($columns*$tileWidth,$rowCount*$tileHeight)
        $graphics = [System.Drawing.Graphics]::FromImage($sheet)
        $font = [System.Drawing.Font]::new('Arial',10)
        try {
            $graphics.Clear([System.Drawing.Color]::FromArgb(28,28,28))
            for ($index=0; $index -lt $fileNames.Count; $index++) {
                $imagePath = Join-Path (Join-Path $reviewRoot $characterName) $fileNames[$index]
                if (-not (Test-Path -LiteralPath $imagePath)) { throw "Missing capture: $imagePath" }
                $bitmap = [System.Drawing.Image]::FromFile($imagePath)
                try {
                    $column=$index%$columns; $row=[math]::Floor($index/$columns)
                    $factor=[math]::Min($tileWidth/$bitmap.Width,($tileHeight-22)/$bitmap.Height)
                    $imageWidth=[int]($bitmap.Width*$factor); $imageHeight=[int]($bitmap.Height*$factor)
                    $rectangle=[System.Drawing.Rectangle]::new($column*$tileWidth+[int](($tileWidth-$imageWidth)/2),$row*$tileHeight+22,$imageWidth,$imageHeight)
                    $graphics.DrawImage($bitmap,$rectangle)
                    $graphics.DrawString([System.IO.Path]::GetFileName($fileNames[$index]),$font,[System.Drawing.Brushes]::White,$column*$tileWidth+3,$row*$tileHeight+3)
                } finally { $bitmap.Dispose() }
            }
            $sheet.Save((Join-Path (Join-Path $reviewRoot $characterName) "$reviewKind-contact-sheet.png"),[System.Drawing.Imaging.ImageFormat]::Png)
        } finally {
            $graphics.Dispose(); $font.Dispose(); $sheet.Dispose()
        }
    }
}
