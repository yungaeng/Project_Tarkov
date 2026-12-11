# 트레이너 리깅 및 런타임 교체 · 2026-12-06

2026-12-11 속옷 수정: 현행 편집본은 `trainer-underwear-fixed.blend`다. 의무병의 실제 브라·팬티와 수정 전 트레이너를 정면·후면·양 측면에서 나란히 비교했다. 몸통을 수평으로 잘랐던 브라를 곡선 목선·어깨끈·암홀·레이서백 구조로 바꾸고, 위로 올라가고 일부가 끊겼던 팬티를 몸에 맞는 높이의 허리끈·앞 패널·좁은 뒤 끈으로 연결했다. 의무병과 같은 패널 설계를 트레이너의 흉곽·골반에 맞추되 실제 설치된 몸 삼각형에서 재단하며, 2mm 두께와 테두리를 넣었다. 몸·헤어·관절 및 다른 의상 런타임 기록은 바이트 단위로 보존했다.

`repair_trainer_underwear.py`는 공통 재단 함수 `repair_medic_underwear.run('FitnessTrainer')`를 사용한다. `fit_projected_trainer_outfit.py`에도 연결했으므로 재내보내기 시 수평 몸통 형태로 돌아가지 않는다. 브라는 1,148개, 팬티는 1,132개 삼각형이며 두 의상의 열린 경계는 0이다. `surface.coverage`를 의무병과 같은 `TKSHELL2 ... 0`으로 설정해 브라의 열린 어깨·암홀 아래 피부가 사각형으로 삭제되지 않게 했다. 다른 캐릭터 파일과 공통 리그는 변경하지 않았다.

비교 렌더는 `.build/trainer-underwear-20261211/comparison-{front,back,left,right}.png`이며 왼쪽부터 의무병·수정 전·수정 후다. `review_trainer_underwear.py`가 실제 런타임 바이트로 생성한다. 교체 전 패키지와 보존 해시는 같은 폴더의 `before-package/`, `geometry-audit.json`에 있다. 현재 편집본의 `underwear-pose-*.png`에서는 대기·걷기·달리기·웅크리기 표본을 오프라인 확인했다. 이번 속옷 수정 후 게임 빌드·실행은 하지 않았으며 12/7 검사 결과를 이번 변경의 통과 근거로 재사용하지 않는다.

2026-12-07 후속: 현재 게임용 리그 복사본은 `trainer-runtime-20261207.blend`다. 원래 몸·헤어·가중치는 유지하고 헬멧(tag 7)만 닫힌 셸로 다시 맞췄다. 기존 `trainer-rigged.blend`와 수작업 입력은 보존했다. Debug/Release를 갱신했고 생산 게임 렌더러의 트레이너 4방향 표시·이동·헬멧, 무기/자세 48개 표본, 4종 의상 전환/격리 프로필 검사가 통과했다. `Play.cmd`는 최신 Release와 저장소 Assets 경로를 지정한다. 과거 미반영 보고의 실행 경로는 확인되지 않아 원인을 단정하지 않는다. 전체 레이드 플레이는 미실시다. 이후 문단의 미실행 표기는 12월 6일 당시 기록이다.

현재 제작 중인 몸과 머리카락에 리깅을 적용해 `Assets/Models/Player/FitnessTrainer/character.mesh`와 `character.png`를 교체했다. 캐릭터 ID, 방 배정, 세이브, 공통 `humanoid.rig`, 기존 모션과 다른 네 캐릭터는 변경하지 않았다. 머리카락 제작은 사용자 요청으로 중단했으며 현재 형상에 Head 가중치만 적용한다.

- 편집본: [trainer-rigged.blend](trainer-rigged.blend). `FitnessTrainer.Rig`와 별도 몸·헤어·착용 항목별 메시가 있다.
- 입력 원본: [trainer-design-alignment.blend](../02_Trainer_Hair/trainer-design-alignment.blend). 원본 A 포즈와 네 방향 틀의 기하는 보존했다. 게임용 복사본만 T 포즈로 베이크한다.
- 출력: TKCHAR08, 기존 80개 관절 ID 유지, 정점당 최대 4개 정규화 가중치. 몸통·어깨·팔꿈치·손목·골반·무릎·발목을 연결하며 손가락은 각각의 관절 체인을 사용한다.
- 의상: 기존 equipment 팔레트와 상의/바지/속옷/조끼/헬멧/군화/핫팬츠 태그를 유지한다. 상의·바지 등 표면은 새 몸의 삼각형과 가중치로 맞췄다. 기존 하의 속옷과 헬멧도 새 몸에 맞춰 옮겼다. 착용 전환 코드는 그대로다.
- 복구 자료: `PreviousRuntime/`의 교체 전 메시·팔레트·설정. 기존 SixHead 원본은 덮어쓰지 않았다.
- 수량·파일 해시·보존 확인: [runtime-manifest.json](runtime-manifest.json).

## 재내보내기

Blender에서 입력 원본을 열고 `Tools/Characters/rig_projected_trainer.py`를 실행한다. 이 도구는 트레이너만 내보내고 `fit_projected_trainer_outfit.py`로 의상을 맞춘다. 리깅 완료본을 입력으로 재실행하지 않는다. 기존의 5종 일괄 SixHead exporter를 실행하면 이 트레이너를 이전 외형으로 덮어쓰므로 이 모델에는 사용하지 않는다.

`preview_projected_trainer_rig.py`는 실제 설치한 TKCHAR08과 기존 FBX의 대기·걷기·달리기·웅크리기 각 한 시점을 읽고, 런타임과 같은 바인드 위치 보정으로 Blender 리그와 비교한다. 해당 도구는 현재 Assimp의 보간 필드가 포함된 키 구조를 읽는다. 네 표본의 Blender/런타임 몸 정점 최대 오차는 0.003mm 미만이다. `pose-*.png`는 이 오프라인 렌더이며 게임 캡처가 아니다.

Blender 타임라인의 1/16/31/46 프레임은 네 표본 자세다. 그 사이의 보간은 검토용이며 네 개의 완전한 모션 클립을 의미하지 않는다. 게임은 기존 모션 클립을 계속 사용한다.

게임 빌드·실행은 하지 않았다. 실제 이동/지형 접촉/무기 파지/의상 착탈과 전체 연속 모션의 인게임 수락은 남아 있다. 머리카락의 설계도 일치는 이번 리깅 작업의 완료 범위에 포함하지 않는다.
