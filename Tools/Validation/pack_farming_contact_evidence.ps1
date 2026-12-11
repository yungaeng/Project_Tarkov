$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$taskBase = Join-Path $taskRoot 'Assets/ArtSource/Characters/RemainingCharactersFinal20261211'
$taskDest = Join-Path $taskBase 'RuntimeContactReview'
[IO.Directory]::CreateDirectory($taskDest) | Out-Null
$taskRows = @(); $taskFrames = 0; $taskCaptures = 0
foreach ($taskRun in @('verified51')) {
    $taskSource = Join-Path $taskRoot ".build/farming-contacts-20261212/$taskRun"
    $taskResult = Get-Content -LiteralPath (Join-Path $taskSource 'result.json') -Raw | ConvertFrom-Json
    if ($taskResult.failures -ne 0) { throw "Contact run failed: $taskRun" }
    $taskRows += @(Import-Csv -LiteralPath (Join-Path $taskSource 'metrics.csv'))
    $taskFrames += $taskResult.frames; $taskCaptures += $taskResult.captures
    $taskRunDest = Join-Path $taskDest $taskRun
    [IO.Directory]::CreateDirectory($taskRunDest) | Out-Null
    Get-ChildItem -LiteralPath $taskSource -File | Where-Object {$_.Extension -in @('.json','.csv','.png','.txt')} | Copy-Item -Destination $taskRunDest -Force
}
if ($taskRows.Count -ne 51 -or @($taskRows | Where-Object { $_.pass -ne '1' }).Count -ne 0) { throw 'Incomplete contact coverage' }
$taskHashes = [ordered]@{}
foreach ($taskRelative in @('Project_Tarkov/src/Animation/CharacterVisual.cpp','Project_Tarkov/src/Animation/CharacterVisual.h','Project_Tarkov/src/Animation/CharacterFarmingContact.cpp','Project_Tarkov/src/Animation/MotionClip.cpp','Project_Tarkov/src/Animation/MotionClip.h','Project_Tarkov/src/Animation/SkeletalAnimation.cpp','Project_Tarkov/src/Game/Raid/RaidScene.cpp','Tools/Validation/validate_farming_contacts.cpp','Tools/Validation/validate_farming_contacts.cmd','Project_Tarkov/x64/Debug/Project_Tarkov.exe','Project_Tarkov/x64/Release/Project_Tarkov.exe')) {
    $taskHashes[$taskRelative] = (Get-FileHash -LiteralPath (Join-Path $taskRoot $taskRelative) -Algorithm SHA256).Hash.ToLowerInvariant()
}
foreach ($taskLog in @('farming-debug-contact-final.log','farming-release-contact-final.log','farming-verified51-runtime.log')) {
    Copy-Item -LiteralPath (Join-Path $taskRoot ".build/remaining-final/$taskLog") -Destination $taskDest -Force
}
$taskSummary = [ordered]@{
    date='2026-12-12'; cases=51; failures=0; frames=$taskFrames; captures=$taskCaptures
    roles=@('GoldenMerchant','FacilitiesEngineer','KoreanSurvivor')
    scope='Three half-kneels, three bed rests, and all nine actor/target combinations across corpse search and four bed scenarios.'
    runtime='Production CharacterVisual, SkeletalAnimation, FarmingContact and OpenGL on NVIDIA GTX 1060; fixtures mirror HideoutScene bed dimensions and RaidScene approach retries.'
    debug_build_exit_code=0; release_build_exit_code=0; integration_exit_codes=@(0)
    thresholds=[ordered]@{hand_error_m=.035; support_drift_m=.002; surface_height_error_m=.025; half_kneel_support_difference_m=.01}
    maximum_hand_error_m=($taskRows | Measure-Object -Property hand_error_m -Maximum).Maximum
    maximum_support_drift_m=($taskRows | Measure-Object -Property support_drift_m -Maximum).Maximum
    source_and_executable_sha256=$taskHashes
    saves='Isolated TARKOV_SAVE_ROOT; user saves were not loaded or modified.'
    limitations='Production-engine integration fixtures, not manual main-game UI/whole-raid gameplay; fixed bed/floor supports do not cover every terrain or obstacle arrangement.'
}
[IO.File]::WriteAllText((Join-Path $taskDest 'summary.json'),($taskSummary | ConvertTo-Json -Depth 10),[Text.UTF8Encoding]::new($false))
foreach ($taskName in @('Merchant','Engineer','Survivor')) {
    $taskFolder=Join-Path $taskBase $taskName; $taskManifestPath=Join-Path $taskFolder 'runtime-manifest.json'
    $taskManifest=Get-Content -LiteralPath $taskManifestPath -Raw | ConvertFrom-Json
    foreach($taskTarget in @('Assets','Project_Tarkov/x64/Debug/Assets','Project_Tarkov/x64/Release/Assets')) {
        $taskMesh=Join-Path $taskRoot "$taskTarget/Models/Player/$($taskManifest.role)/character.mesh"
        if((Get-FileHash -LiteralPath $taskMesh -Algorithm SHA256).Hash.ToLowerInvariant() -ne $taskManifest.sha256) { throw "Changed model: $taskMesh" }
    }
    foreach($taskProperty in $taskManifest.protected_runtime_hashes.PSObject.Properties) {
        if((Get-FileHash -LiteralPath $taskProperty.Name -Algorithm SHA256).Hash.ToLowerInvariant() -ne $taskProperty.Value) {throw "Protected model changed: $($taskProperty.Name)"}
    }
    $taskManifest.game_build_run=$true
    $taskManifest.pending='Manual whole-raid gameplay and arbitrary terrain/obstacles are outside the completed fixed-support production contact fixtures.'
    $taskManifest | Add-Member -NotePropertyName runtime_contact_review -NotePropertyValue '../RuntimeContactReview/summary.json' -Force
    [IO.File]::WriteAllText($taskManifestPath,($taskManifest|ConvertTo-Json -Depth 25),[Text.UTF8Encoding]::new($false))
    Copy-Item -LiteralPath (Join-Path $taskDest "verified51/$($taskManifest.role)-half-kneel-local.txt") -Destination (Join-Path $taskFolder 'SpecialFarmingReview/production-half-kneel-local.txt') -Force
    $taskReviewPath=Join-Path $taskFolder 'SpecialFarmingReview/report.json';$taskReview=Get-Content -LiteralPath $taskReviewPath -Raw|ConvertFrom-Json
    $taskReview|Add-Member -NotePropertyName visual_acceptance -NotePropertyValue 'Corrected knee/foot pose and four-view review; see separate production contact validation.' -Force
    $taskReview|Add-Member -NotePropertyName production_contact_review -NotePropertyValue '../../RuntimeContactReview/summary.json' -Force
    [IO.File]::WriteAllText($taskReviewPath,($taskReview|ConvertTo-Json -Depth 15),[Text.UTF8Encoding]::new($false))
}
$taskInstallPath=Join-Path $taskBase 'installation-report.json';$taskInstall=Get-Content -LiteralPath $taskInstallPath -Raw|ConvertFrom-Json
$taskInstall.game_build_run=$true;$taskInstall|Add-Member -NotePropertyName runtime_contact_review -NotePropertyValue 'RuntimeContactReview/summary.json' -Force
[IO.File]::WriteAllText($taskInstallPath,($taskInstall|ConvertTo-Json -Depth 15),[Text.UTF8Encoding]::new($false))
$taskSummary | ConvertTo-Json -Depth 2
