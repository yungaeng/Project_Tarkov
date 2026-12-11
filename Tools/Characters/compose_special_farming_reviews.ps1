Add-Type -AssemblyName System.Drawing
$taskRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$taskBase = Join-Path $taskRoot 'Assets/ArtSource/Characters/RemainingCharactersFinal20261211'
foreach ($taskName in @('Merchant','Engineer','Survivor')) {
    $taskFolder = Join-Path $taskBase $taskName
    $taskReport = Get-Content -LiteralPath (Join-Path $taskFolder 'SpecialFarmingReview/report.json') -Raw | ConvertFrom-Json
    $taskSheet = [Drawing.Bitmap]::new(2080,2970)
    $taskGraphics = [Drawing.Graphics]::FromImage($taskSheet)
    $taskFont = [Drawing.Font]::new('Arial',10)
    try {
        $taskGraphics.Clear([Drawing.Color]::FromArgb(35,35,35))
        for ($taskRow=0; $taskRow -lt $taskReport.cases.Count; $taskRow++) {
            $taskCase=$taskReport.cases[$taskRow]
            for ($taskColumn=0; $taskColumn -lt $taskCase.captures.Count; $taskColumn++) {
                $taskPath = Join-Path $taskFolder $taskCase.captures[$taskColumn]
                $taskImage=[Drawing.Image]::FromFile($taskPath)
                try {
                    $taskGraphics.DrawImage($taskImage,[Drawing.Rectangle]::new($taskColumn*260,$taskRow*330+20,260,310))
                    $taskGraphics.DrawString([IO.Path]::GetFileNameWithoutExtension($taskPath),$taskFont,[Drawing.Brushes]::White,$taskColumn*260+2,$taskRow*330)
                } finally {$taskImage.Dispose()}
            }
        }
        $taskSheet.Save((Join-Path $taskFolder 'SpecialFarmingReview/contact-sheet.png'),[Drawing.Imaging.ImageFormat]::Png)
    } finally {$taskGraphics.Dispose();$taskFont.Dispose();$taskSheet.Dispose()}
}
