# Coordinate-driven city map. Reads the same layouts as the game; does not launch it.
Add-Type -AssemblyName System.Drawing
$workspace=Split-Path (Split-Path $PSScriptRoot)
$mapRoot=Join-Path $workspace 'Assets/Maps/IndustrialZone'
$output=Join-Path $workspace 'docs/img/city-map-20261211.png'
$bmp=[Drawing.Bitmap]::new(2100,1510)
$g=[Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode='AntiAlias';$g.TextRenderingHint='AntiAliasGridFit'
$g.Clear([Drawing.ColorTranslator]::FromHtml('#10191d'))
function Brush($c){[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($c))}
function Txt($s,$x,$y,$size=18,$color='#dce7e4'){$font=[Drawing.Font]::new('Malgun Gothic',$size,[Drawing.FontStyle]::Regular,[Drawing.GraphicsUnit]::Pixel);$b=Brush $color;$g.DrawString($s,$font,$b,[single]$x,[single]$y);$b.Dispose();$font.Dispose()}
function Line($x1,$y1,$x2,$y2,$c,$w=1){$pen=[Drawing.Pen]::new([Drawing.ColorTranslator]::FromHtml($c),$w);$g.DrawLine($pen,[single]$x1,[single]$y1,[single]$x2,[single]$y2);$pen.Dispose()}
$script:ox=55;$script:oy=160;$script:scale=.86;$script:half=700
function Pt($x,$z){[Drawing.PointF]::new([single]($script:ox+($x+$script:half)*$script:scale),[single]($script:oy+($z+$script:half)*$script:scale))}
function RectWorld($x,$z,$w,$d,$yaw,$color,$outline=''){
 $a=$yaw*[Math]::PI/180;$points=[Drawing.PointF[]]@(@(-.5,-.5),@(.5,-.5),@(.5,.5),@(-.5,.5)|ForEach-Object{$u=$_[0]*$w;$v=$_[1]*$d;Pt ($x+[Math]::Cos($a)*$u+[Math]::Sin($a)*$v) ($z-[Math]::Sin($a)*$u+[Math]::Cos($a)*$v)})
 $b=Brush $color;$g.FillPolygon($b,$points);$b.Dispose()
 if($outline){$p=[Drawing.Pen]::new([Drawing.ColorTranslator]::FromHtml($outline),1);$g.DrawPolygon($p,$points);$p.Dispose()}
}
$pois=@();$regions=@();$city=@()
Get-Content (Join-Path $mapRoot 'locations.layout')|ForEach-Object{$r=$_.Split(' ',[StringSplitOptions]::RemoveEmptyEntries);if($r.Count -and $r[0]-eq'poi'){$pois+=,@($r)}elseif($r.Count -and $r[0]-eq'region'){$regions+=,@($r)}}
Get-Content (Join-Path $mapRoot 'city.layout')|ForEach-Object{$r=$_.Split(' ',[StringSplitOptions]::RemoveEmptyEntries);if($r.Count -and $r[0]-eq'block'){$city+=,@($r)}}
function DrawPlayable($labels){
 RectWorld 0 0 500 500 0 '#253b33' '#d9d9bd'
 foreach($r in $regions){if($r[2]-eq'forest'){continue};$c=switch($r[2]){'commercial'{'#494234'}'residential'{'#334951'}'military'{'#4b4b36'}default{'#49484a'}};RectWorld (([float]$r[3]+[float]$r[5])/2) (([float]$r[4]+[float]$r[6])/2) ([float]$r[5]-[float]$r[3]) ([float]$r[6]-[float]$r[4]) 0 $c}
 foreach($side in -1,1){RectWorld ($side*210) 0 12 480 0 '#626a65';RectWorld 0 ($side*210) 432 12 0 '#626a65'}
 RectWorld 0 70 420 12 0 '#626a65';RectWorld 70 0 12 420 0 '#626a65'
 for($row=0;$row-lt5;$row++){for($col=0;$col-lt8;$col++){RectWorld (78+$col*10) (-155+$row*18) 4 12 0 '#6a7e82'}}
 foreach($r in $pois){$x=[float]$r[3];$z=[float]$r[5];$yaw=[float]$r[6];$p=Pt $x $z
  switch($r[1]){
   'building'{$w=40;$d=30;$c=if($r[7]-eq'apartment'){'#829ba5'}else{'#b89b69'};RectWorld $x $z $w $d $yaw $c '#d7d4bd'}
   'power_plant'{RectWorld $x $z 64 54 $yaw '#989298' '#ddd6cf'}
   'military_tent'{RectWorld $x $z 2.1 3.6 $yaw '#d1c67b'}
   'spawn'{$b=Brush '#7ad1ad';$g.FillEllipse($b,$p.X-5,$p.Y-5,10,10);$b.Dispose();if($labels){Txt 'S' ($p.X+7) ($p.Y-11) 17 '#9de8c9'}}
   'exit'{$b=Brush '#e8c56d';$g.FillRectangle($b,$p.X-6,$p.Y-6,12,12);$b.Dispose();if($labels){$s=if($z-lt0){'X1 화물통로'}else{'X2 폐도로'};Txt $s ($p.X-128) ($p.Y-24) 15 '#f5dca0'}}
   'checkpoint_main'{RectWorld $x $z 12 7 $yaw '#d87264';if($labels){Txt '정문 · 엔딩 경로 →' ($p.X-166) ($p.Y-30) 16 '#f1a297'}}
   'checkpoint_minor'{RectWorld $x $z 6 2 $yaw '#d87264';if($labels){Txt '보조 검문소' ($p.X-38) ($p.Y+12) 14 '#f1a297'}}
  }
 }
 $checkpoint=$pois|Where-Object {$_[1]-eq'checkpoint_main'}|Select-Object -First 1
 # Read the authored route and apply the same Y rotation as the runtime.
 $angle=[float]$checkpoint[6]*[Math]::PI/180;$last=$null
 foreach($line in Get-Content (Join-Path $mapRoot 'checkpoint.route')) {
  $v=$line.Split(' ',[StringSplitOptions]::RemoveEmptyEntries)
  if($v.Count-ne4 -or $v[0]-ne'point'){continue}
  $lx=[float]$v[1];$lz=[float]$v[3]
  $current=Pt ([float]$checkpoint[3]+[Math]::Cos($angle)*$lx+[Math]::Sin($angle)*$lz) ([float]$checkpoint[5]-[Math]::Sin($angle)*$lx+[Math]::Cos($angle)*$lz)
  if($last){Line $last.X $last.Y $current.X $current.Y '#e8c56d' 3}
  $last=$current
 }
 if($labels){foreach($l in @(@(-148,-92,'상업 구역'),@(-20,-12,'발전소'),@(-70,125,'주거 구역'),@(91,-108,'군사 구역'))){$p=Pt $l[0] $l[1];Txt $l[2] $p.X $p.Y 18}}
}
Txt 'PROJECT TARKOV  /  도시 배치 지도' 55 35 34
Txt '실제 layout 좌표 기준 · 북쪽 = -Z · 단위 m · 2026-12-11' 58 87 19 '#92aaa6'
foreach($v in -600,-400,-200,0,200,400,600){$a=Pt $v -700;$b=Pt $v 700;Line $a.X $a.Y $b.X $b.Y '#253337';$a=Pt -700 $v;$b=Pt 700 $v;Line $a.X $a.Y $b.X $b.Y '#253337';Txt "$v" 16 ($a.Y-9) 13 '#718985'}
foreach($r in $city){$kind=$r[2];$x=[float]$r[3];$z=[float]$r[4];$yaw=[float]$r[5];$seed=[int]$r[6];$p=Pt $x $z
 if($kind-eq'mountain'){$b=Brush '#34493e';$points=[Drawing.PointF[]]@((Pt ($x-65) ($z+40)),(Pt $x ($z-60)),(Pt ($x+65) ($z+40)));$g.FillPolygon($b,$points);$b.Dispose();continue}
 if($kind-ne'skyline'){RectWorld $x $z 112 94 $yaw '#303b3c'}
 for($i=0;$i-lt8;$i++){$lx=-33+($i%4)*22;$lz=if($kind-eq'skyline'){if($i-lt4){-14}else{14}}else{if($i-lt4){-23}else{23}};$a=$yaw*[Math]::PI/180;$wx=$x+[Math]::Cos($a)*$lx+[Math]::Sin($a)*$lz;$wz=$z-[Math]::Sin($a)*$lx+[Math]::Cos($a)*$lz;$c=switch($kind){'commercial'{'#b89b69'}'residential'{'#829ba5'}default{'#596e75'}};RectWorld $wx $wz 18 21 $yaw $c}
}
DrawPlayable $false
$p=Pt -430 -30;Txt '外 상업 블록' $p.X $p.Y 18 '#d6b77c';$p=Pt -150 400;Txt '外 주거 블록' $p.X $p.Y 18 '#a2bfca';$p=Pt -200 -480;Txt '스카이라인 · 80동' $p.X $p.Y 19 '#99b0b7'
Txt 'N' 1208 180 25;Line 1220 245 1220 215 '#dce7e4' 3;Line 1220 215 1213 226 '#dce7e4' 3;Line 1220 215 1227 226 '#dce7e4' 3
Line 1295 160 1295 1380 '#3b5051' 2
Txt '플레이 구역 확대' 1350 158 26
$script:ox=1350;$script:oy=225;$script:scale=1.32;$script:half=250
DrawPlayable $true
Txt '500 × 500 m' 1350 903 17 '#92aaa6'
Txt '범례' 1350 962 22
$items=@(@('#b89b69','상업 건물 / 외곽 3블록'),@('#829ba5','주거 건물 / 외곽 3블록'),@('#989298','발전소 / 산업 시설'),@('#596e75','원경 스카이라인 10그룹'),@('#34493e','외곽 산 8그룹'),@('#7ad1ad','S  플레이어 스폰'),@('#e8c56d','X  탈출 지점'),@('#d87264','검문소 / 통행증 확인'))
$y=1005;foreach($item in $items){$b=Brush $item[0];$g.FillRectangle($b,1354,$y+4,15,15);$b.Dispose();Txt $item[1] 1385 $y 18;$y+=34}
Txt '표현 범위' 1350 1310 20
Txt "외곽 도시는 비상호작용 배경입니다.`n주요 도로·건물·좌표를 표시한 평면도이며`n실행 화면·시야·동선 검증 결과는 아닙니다." 1350 1348 17 '#92aaa6'
# Metric scale, overall view.
Line 75 1420 247 1420 '#dce7e4' 3;Line 75 1413 75 1427 '#dce7e4' 2;Line 247 1413 247 1427 '#dce7e4' 2;Txt '200 m' 130 1431 16
Txt '출처: locations.layout · city.layout · checkpoint.route / 건물 yaw 반영' 350 1434 17 '#92aaa6'
$bmp.Save($output,[Drawing.Imaging.ImageFormat]::Png)
$g.Dispose();$bmp.Dispose();Write-Output $output
