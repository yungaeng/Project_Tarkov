Add-Type -AssemblyName System.Drawing
$rows = @(
@('새 캐릭터 적용','캐릭터 모델과 움직임을 위한 뼈대를 게임에 넣음','수정 완료'),
@('의상·총기 수정 반영','의상·K2/K5 반영, Release 488개 수치 실패 0건','검사 기록 확인'),
@('속옷 메시·그림 맞춤','티팬티 메시 수정·속옷 3칸 직접 렌더·다른 칸 변경 0개','수정·정적 확인'),
@('배포 자료 선행 준비','고지·DLL 대조와 ZIP/플레이 양식 완료. 누락 취득·원본 증빙 보완','12/3 준비·증빙 잔여'),
@('출격부터 귀환까지','출격 → 전투 → 탈출 또는 사망 → 은신처 복귀 확인','직접 플레이 필요'),
@('조작이 늦는지 확인','이동·마우스 반응과 화면이 끊기는 정도 측정','직접 플레이 필요'),
@('동료 구조 확인','동료 3종을 구하고 각자의 방이 제대로 배정되는지 확인','직접 플레이 필요'),
@('캐릭터 바꿔 보기','캐릭터를 바꿔도 각자의 장비·체력이 유지되는지 확인','직접 플레이 필요'),
@('저장 실패 확인','저장을 다시 해도 보상이 중복되거나 아이템이 사라지지 않는지 확인','직접 플레이 필요'),
@('사고팔기 확인','상인 3명과 거래하고 가방이 꽉 찼을 때도 물건이 보존되는지 확인','직접 플레이 필요'),
@('임무 7개 확인','임무 진행·물품 납품·보상과 캐릭터별 진행 조건 확인','직접 플레이 필요'),
@('4명 모두 움직여 보기','캐릭터 4명의 이동·전투·피격·사망 동작 확인','직접 플레이 필요'),
@('총 잡는 자세 다듬기','손·총·발·머리카락이 어긋나거나 몸을 뚫는지 확인','직접 플레이 필요'),
@('맵에서 걸어 보기','계단·문·지형에서 끼이거나 화면이 벽을 뚫는지 확인','직접 플레이 필요'),
@('적과 구조 동료 확인','적의 발견·추격·전투와 구조한 동료의 따라오기·탈출 확인','직접 플레이 필요'),
@('발견한 오류 고치기','앞에서 찾은 문제를 고치고 관련 기능을 다시 확인','오류 수정'),
@('넣을 내용 확정','새 콘텐츠 추가를 멈추고 남은 오류 수정에 집중','중요 날짜'),
@('최종판 처음부터 확인','배포할 게임으로 실행부터 출격·귀환까지 이어서 확인','중요 날짜'),
@('저장·보상 다시 확인','장비·아이템·보상이 저장되고 재실행해도 유지되는지 확인','직접 플레이 필요'),
@('핵심 기능 다시 확인','동료 구조·캐릭터 교체·거래·임무를 최종판에서 다시 확인','직접 플레이 필요'),
@('외형·동작 최종 확인','직접 보고 캐릭터 4명의 얼굴·체형·옷·동작이 만족스러운지 판단','사용자 확인'),
@('남은 큰 오류 해결','맵·적 행동·탈출에서 배포를 막는 문제가 없는지 확인','직접 플레이 필요'),
@('최종 후보 다시 묶기','12/3 준비 ZIP은 완료. 최종 수정·수락 후보로 다시 구성','최종 배포 준비'),
@('다른 PC에서 실행','다른 Windows PC에서 실행·저장·재시작·출격·귀환 확인','다른 PC 필요'),
@('공개할 수 있는지 결정','필수 기준을 통과하면 배포. 부족하면 남은 일과 새 일정 공개','목표 날짜')
)
$bmp=[Drawing.Bitmap]::new(2800,2400)
$g=[Drawing.Graphics]::FromImage($bmp)
$g.Clear([Drawing.Color]::White)
$g.TextRenderingHint=[Drawing.Text.TextRenderingHint]::AntiAliasGridFit
function B($s){[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($s))}
$ink=B '#202C38';$muted=B '#5F6C79';$line=[Drawing.Pen]::new([Drawing.ColorTranslator]::FromHtml('#D4DDE4'),1)
$pale=B '#F4F6F8';$done=B '#E6F2EE';$gold=B '#FFF1D2';$teal=B '#236B64'
$fHead=[Drawing.Font]::new('맑은 고딕',72,[Drawing.FontStyle]::Bold,[Drawing.GraphicsUnit]::Pixel)
$fTitle=[Drawing.Font]::new('맑은 고딕',31,[Drawing.FontStyle]::Bold,[Drawing.GraphicsUnit]::Pixel)
$fBody=[Drawing.Font]::new('맑은 고딕',25,[Drawing.FontStyle]::Regular,[Drawing.GraphicsUnit]::Pixel)
$fDate=[Drawing.Font]::new('맑은 고딕',34,[Drawing.FontStyle]::Bold,[Drawing.GraphicsUnit]::Pixel)
$fmt=[Drawing.StringFormat]::new()
$fmt.Trimming=[Drawing.StringTrimming]::EllipsisWord
function T($s,$f,$b,$x,$y,$w,$h){$g.DrawString([string]$s,$f,$b,[Drawing.RectangleF]::new([single]$x,[single]$y,[single]$w,[single]$h),$fmt)}
T '2026년 12월 · 게임 완성 일정' $fHead $ink 85 55 2620 110
T '12월 3일 작업 반영  |  하루 4~6시간 작업  |  12월 4일부터는 미완료 작업의 배정안입니다.' $fBody $muted 90 183 2620 50
T '현재 게임 화면 자동 조작은 보류 중입니다. 직접 플레이 확인은 재개 후 진행합니다.' $fBody $teal 90 240 2620 50
$left=84;$top=325;$cw=376;$ch=350;$hh=62
$week=@('일','월','화','수','목','금','토')
for($c=0;$c -lt 7;$c++){$g.FillRectangle($pale,$left+$c*$cw,$top,$cw,$hh);T $week[$c] $fBody $muted ($left+$c*$cw+22) ($top+12) 100 43}
for($i=0;$i -lt 35;$i++){
 $c=$i%7;$r=[int][Math]::Floor($i/7);$x=$left+$c*$cw;$y=$top+$hh+$r*$ch;$d=$i-1
 $bg=$null
 if($d -lt 1 -or $d -gt 25){$bg=$pale}elseif($d -le 3){$bg=$done}elseif($d -in @(17,18,25)){$bg=$gold}
 if($bg){$g.FillRectangle($bg,$x,$y,$cw,$ch)}
 $g.DrawRectangle($line,$x,$y,$cw,$ch)
 if($d -lt 1){$label='11/'+(29+$i)}elseif($d -gt 31){$label='1/'+($d-31)}else{$label=[string]$d}
 T $label $fDate $ink ($x+22) ($y+15) 180 50
 if($d -eq 3){T '오늘' $fBody $teal ($x+280) ($y+22) 80 45}
 if($d -ge 1 -and $d -le 25){
  $item=$rows[$d-1]
  T $item[2] $fBody $muted ($x+22) ($y+80) 332 42
  T $item[0] $fTitle $ink ($x+22) ($y+132) 332 86
  T $item[1] $fBody $muted ($x+22) ($y+222) 332 113
 }elseif($d -ge 26 -and $d -le 31){T '아직 작업을 배정하지 않음' $fBody $muted ($x+22) ($y+95) 325 90}
}
T '12/17 추가 내용 확정  →  12/18~24 최종 확인  →  12/25 공개 여부 결정' $fTitle $ink 90 2190 2620 55
T '수정 완료는 해당 수정·자동 검사가 끝났다는 뜻입니다. 실제 플레이와 외형 확인은 남아 있습니다.' $fBody $muted 90 2260 2620 45
T '확인이 늦어지거나 필수 품질에 못 미치면 공개 날짜를 늦춥니다. 필요한 검사를 생략하지 않습니다.' $fBody $muted 90 2310 2620 45
$out=Join-Path $PSScriptRoot 'demo-calendar-2026-12-simple.png'
$bmp.Save($out,[Drawing.Imaging.ImageFormat]::Png)
$g.Dispose();$bmp.Dispose()
Write-Output $out
