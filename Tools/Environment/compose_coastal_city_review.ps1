param([string]$Package = "$PSScriptRoot/../../Assets/ArtSource/Environment/CoastalCity20261211")
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$Package=[IO.Path]::GetFullPath($Package)
$font=New-Object Drawing.Font('Malgun Gothic',15)
$small=New-Object Drawing.Font('Malgun Gothic',11)
$ink=[Drawing.Brushes]::Black
$panels=@(
    @('facade_closed.png','1 외관형 · 진입 불가'),
    @('shop_lobby-interior.png','2 상점 · 방 없는 1층 로비'),
    @('house_explore.png','3 주택 · 2층 탐색형'),
    @('military_tent_24-interior.png','군용 텐트 · 숙영형 / 야전침대 24개'),
    @('military_tent_command-interior.png','군용 텐트 · 지휘소 / 작전·무전'),
    @('military_tent_storage-interior.png','군용 텐트 · 창고 / 선반·보급품'),
    @('barbed_wire.png','로우폴리 철조망'),
    @('jersey_barrier.png','콘크리트 차단막'),
    @('house_explore-interior.png','탐색형 내부 · 4개 방 / 층간 계단')
)
$sheet=New-Object Drawing.Bitmap(1440,1260)
$g=[Drawing.Graphics]::FromImage($sheet)
$g.Clear([Drawing.Color]::White)
$g.DrawString('도시 레이드 에셋 · Blender 원본 시안 / 인게임 적용 전',$font,$ink,18,12)
for($i=0;$i -lt $panels.Count;$i++) {
    $x=($i%3)*480; $y=48+[Math]::Floor($i/3)*400
    $im=[Drawing.Image]::FromFile((Join-Path "$Package/images" $panels[$i][0]))
    $g.DrawImage($im,[Drawing.Rectangle]::new($x+8,$y,464,348))
    $g.DrawString($panels[$i][1],$font,$ink,$x+12,$y+353)
    $im.Dispose()
}
$sheet.Save("$Package/images/asset-contact-sheet.png",[Drawing.Imaging.ImageFormat]::Png)
$g.Dispose();$sheet.Dispose()

# Add navigation markers to a separate view, never to the engineering projection.
$design=Get-Content "$Package/city-design.json" -Raw -Encoding UTF8 | ConvertFrom-Json
$overview=[Drawing.Bitmap]::new("$Package/plans/city-overview.png")
$overlay=New-Object Drawing.Bitmap(1280,1600)
$g=[Drawing.Graphics]::FromImage($overlay);$g.Clear([Drawing.Color]::White)
$g.DrawString("도시 배치 시안 · 건물 $($design.buildings.Count)동 / 500×720m 가정",$font,$ink,18,12)
$g.DrawImage($overview,20,64,1000,1440)
function MapPoint($p) {
    # Blender orthographic camera: 750m vertical, aspect 1000/1440.
    [Drawing.PointF]::new([single](520+$p[0]*1.92),[single](784+$p[2]*1.92))
}
foreach($b in $design.buildings) {
    $pt=MapPoint $b.position
    $brush=if($b.type -eq 1){[Drawing.Brushes]::DarkOliveGreen}elseif($b.type -eq 2){[Drawing.Brushes]::SteelBlue}else{[Drawing.Brushes]::Sienna}
    $g.FillRectangle($brush,$pt.X-3,$pt.Y-3,6,6)
}
foreach($cp in $design.checkpoints) {
    $pt=MapPoint $cp.position
    $g.FillEllipse([Drawing.Brushes]::Goldenrod,$pt.X-11,$pt.Y-11,22,22)
    $label=if($cp.main){'주'}else{$cp.id.Replace('CP','')}
    $g.DrawString($label,$small,$ink,$pt.X-7,$pt.Y-10)
}
foreach($s in $design.spawns) {
    $pt=MapPoint $s.position
    $g.FillEllipse([Drawing.Brushes]::Black,$pt.X-5,$pt.Y-5,10,10)
    $g.DrawString($s.id,$small,$ink,$pt.X+6,$pt.Y-10)
}
foreach($s in $design.scavs) {
    $pt=MapPoint $s.position
    $g.DrawLine([Drawing.Pens]::DarkRed,$pt.X-4,$pt.Y-4,$pt.X+4,$pt.Y+4)
    $g.DrawLine([Drawing.Pens]::DarkRed,$pt.X-4,$pt.Y+4,$pt.X+4,$pt.Y-4)
}
foreach($e in $design.exits) {
    $pt=MapPoint $e.position
    $g.DrawRectangle([Drawing.Pens]::DarkGreen,$pt.X-14,$pt.Y-14,28,28)
    $g.DrawString($e.id,$small,[Drawing.Brushes]::DarkGreen,$pt.X+15,$pt.Y+9)
}
$g.DrawString("지도 표식`n`n검은 점  스폰 S1~S5`n노란 원  검문소 1~8 / 주`n초록 틀  탈출구 X1~X4`n빨간 ×  스캐브 앵커`n`n건물 중심 색`n연녹색 계열  외관형`n파란색 계열  로비형`n갈색 계열  탐색형`n`n탈출 가능 구간`n레이드 경과 시간 기준`n`nX1  0~10분 / 15~25분`nX2  5~15분`nX3  0~5분 / 10~20분`nX4  15~25분`n`n항상 2곳 이상 개방`n닫히면 탈출 진행 초기화`n`n시안 / 인게임 미적용",$small,$ink,1030,85)
$overlay.Save("$Package/plans/city-review.png",[Drawing.Imaging.ImageFormat]::Png)
$g.Dispose();$overlay.Dispose();$overview.Dispose()

$openings=Get-Content "$Package/openings.json" -Raw -Encoding UTF8 | ConvertFrom-Json
$contact=New-Object Drawing.Bitmap(1024,680)
$g=[Drawing.Graphics]::FromImage($contact);$g.Clear([Drawing.Color]::White)
$g.DrawString('개구부 시안 · 흰색: 통과 영역 / 검정: 유지 벽체',$font,$ink,12,8)
$index=0
foreach($o in $openings.openings) {
    $w=[double]$o.widthMeters;$h=[double]$o.heightMeters
    $canvasW=$w+1;$canvasH=$h+.5
    $mask=New-Object Drawing.Bitmap(256,256)
    $mg=[Drawing.Graphics]::FromImage($mask);$mg.Clear([Drawing.Color]::Black)
    $left=[int][Math]::Round(.5/$canvasW*256)
    $top=if($o.kind -eq 'door'){[int][Math]::Round(.5/$canvasH*256)}else{[int][Math]::Round(.25/$canvasH*256)}
    $bottom=if($o.kind -eq 'door'){256}else{256-$top}
    $mg.FillRectangle([Drawing.Brushes]::White,$left,$top,256-2*$left,$bottom-$top)
    $maskPath=Join-Path $Package $o.mask
    $mask.Save($maskPath,[Drawing.Imaging.ImageFormat]::Png)
    $mg.Dispose()
    $x=($index%4)*256;$y=50+[Math]::Floor($index/4)*310
    $g.DrawImage($mask,$x+24,$y,208,208)
    $g.DrawString("$($o.id)`n$($w) × $($h)m",$small,$ink,$x+15,$y+214)
    $mask.Dispose()
    $cutter=@{schema='game-room.opening-cutter.v1';id=$o.id;kind=$o.kind;widthMeters=$canvasW;heightMeters=$canvasH;apertureWidthMeters=$w;apertureHeightMeters=$h;sillMeters=$o.sillMeters;depthMeters=$o.depthMeters;source=[IO.Path]::GetFileName($maskPath);sourceSha256=(Get-FileHash -LiteralPath $maskPath -Algorithm SHA256).Hash.ToLowerInvariant();imageSize=@(256,256);generator='deterministic rectangular mask; no third-party tracing dependencies';contours=@(@{role='outer';points=@(@(($left/256),0),@((1-$left/256),0),@((1-$left/256),(1-$top/256)),@(($left/256),(1-$top/256)))})}
    # Windows retain a lower wall band; door masks touch the threshold.
    if($o.kind -eq 'window') {
        $cutter.contours[0].points[0][1]=1-$bottom/256
        $cutter.contours[0].points[1][1]=1-$bottom/256
    }
    $cutter | ConvertTo-Json -Depth 10 | Set-Content (Join-Path $Package $o.cutter) -Encoding UTF8
    $index++
}
$contact.Save("$Package/masks/opening-contact-sheet.png",[Drawing.Imaging.ImageFormat]::Png)
$g.Dispose();$contact.Dispose();$font.Dispose();$small.Dispose()
Write-Output 'Composed asset sheet, annotated map, opening masks and cutter records.'
