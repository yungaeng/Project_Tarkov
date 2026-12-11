Add-Type -AssemblyName System.Drawing
$taskRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$taskFolder = Join-Path $taskRoot 'Assets/ArtSource/Characters/RemainingCharactersFinal20261211/RuntimeContactReview'
$taskRows = Import-Csv -LiteralPath (Join-Path $taskFolder 'verified51/metrics.csv')
foreach ($taskRole in @('GoldenMerchant','FacilitiesEngineer','KoreanSurvivor')) {
    $taskCases = @($taskRows | Where-Object { $_.actor -eq $taskRole })
    $taskSheet=[Drawing.Bitmap]::new(900,$taskCases.Count*260)
    $taskGraphics=[Drawing.Graphics]::FromImage($taskSheet)
    $taskFont=[Drawing.Font]::new('Arial',9)
    try {
        $taskGraphics.Clear([Drawing.Color]::FromArgb(30,30,30))
        for($taskRow=0;$taskRow -lt $taskCases.Count;$taskRow++) {
            $taskCase=$taskCases[$taskRow]
            $taskLabel=if($taskCase.target -eq 'none') {"$taskRole-$($taskCase.scenario)"} else {"$taskRole-$($taskCase.target)-$($taskCase.scenario)"}
            for($taskView=0;$taskView -lt 3;$taskView++) {
                $taskImage=[Drawing.Image]::FromFile((Join-Path $taskFolder "verified51/$taskLabel-$taskView.png"))
                try {
                    $taskGraphics.DrawImage($taskImage,[Drawing.Rectangle]::new($taskView*300,$taskRow*260+20,300,240))
                    $taskGraphics.DrawString("$($taskCase.target) / $($taskCase.scenario) / $taskView",$taskFont,[Drawing.Brushes]::White,$taskView*300+2,$taskRow*260)
                } finally {$taskImage.Dispose()}
            }
        }
        $taskSheet.Save((Join-Path $taskFolder "$taskRole-contact-sheet.png"),[Drawing.Imaging.ImageFormat]::Png)
    } finally {$taskFont.Dispose();$taskGraphics.Dispose();$taskSheet.Dispose()}
}
