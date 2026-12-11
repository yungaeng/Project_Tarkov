# 캐릭터 제작 도구

`Validation/validate_farming_contacts.cmd .build/farming-contacts-20261212/verified51`은 현재 Debug 게임 객체와 새로 컴파일한 애니메이션 구현을 연결해 실제 OpenGL·손 IK·지지면을 실행 검사한다. 세 캐릭터의 무릎/휴식, 9개 수행자·대상 조합×시체/침대 4종의 51조건을 검사하고 153장을 저장한다. 게임을 먼저 빌드한 뒤 실행한다. `Validation/pack_farming_contact_evidence.ps1`은 성공 수치·캡처·소스/실행 파일 해시를 현행 제작본의 `RuntimeContactReview/`에 보관한다. 격리 저장 경로를 사용하며 메인 UI/전체 레이드 플레이를 대신하지 않는다.

`Characters/review_special_farming.py`는 현행 세 캐릭터의 설치된 게임 메시를 읽어 시체 수색·은신처 무릎·침대 2/3/4번의 수행자/대상·침대 휴식 9개 경로를 Blender에서 검사한다. 전체 키/중간점/24Hz 좌표와 주요 주기의 전체 부품 스키닝, 4방향 캡처를 저장한다. 실제 월드 배치·충돌·상대 손 접촉과 게임 실행은 수행하지 않는다. 결과는 [현행 제작 안내](../Assets/ArtSource/Characters/RemainingCharactersFinal20261211/README.md)의 특수 파밍 절을 따른다.

## 배포 준비 도구

사용자 제보 회귀: `Validation/validate_user_report_20261203.cmd`는 별도 Release 빌드의 `.build/user-report-fixes-20261203/obj/`를 연결한다. 재장전 16조합·탄약 보존, ImGui 부모→가방 드롭, 사망 결과/저장 재시도/귀환/재출격과 MIA를 숨긴 창에서 검사한다. 매번 새 격리 저장을 선택하고 사용자 프로필·화면을 조작하지 않는다. 전체화면 실제 표시와 시작 메뉴 커서 수락은 사용자 재검사다. `Distribution/prepare_validation_package.py`의 `--release-dir`로 이 별도 빌드를 선택하고 `--verification-evidence`에 EXE 해시·빌드 종료 코드가 일치하는 JSON을 지정하면 해당 근거도 ZIP에 포함한다.

`Distribution/prepare_validation_package.py`는 Python 3.9 이상에서 실행한다. 예: `python Tools/Distribution/prepare_validation_package.py --output .build/distribution-preflight-20261203-next`. 기존 package 폴더가 있으면 덮어쓰지 않는다. RuntimeAssets 매니페스트의 정확한 해시, 애니메이션 출처 52개, 설치 copyright 원문, PE 일반/지연 import와 Release DLL 해시를 대조하고 내부 검증 ZIP을 만든 뒤 ZIP 내부를 다시 확인한다. Windows/VC++ 시스템 DLL·Saves·제작 원본·PDB는 넣지 않는다. 설치/빌드/게임 실행/외부 게시를 수행하지 않는다. 실제 동적 DLL 로딩·독립 PC 수락·누락된 취득/제작 증빙은 별도다. [실행 안내](../docs/distribution/VALIDATION_README.txt)와 [플레이 확인 양식](../docs/distribution/PLAYTEST_CHECKLIST.md)을 동봉한다.

## UI 아이콘 적용

현재 속옷 아이콘은 `UI/render_underwear_icons.py`를 Blender 백그라운드에서 실행해 실제 TKCHAR08 의상 삼각형·UV·팔레트를 렌더링하고, Windows PowerShell 5.1의 `UI/PackMeshUnderwearIcons.ps1`로 5·6·15번 칸에 포장한다. 다른 칸의 픽셀은 보존하며 렌더 시점 메시 해시를 적용 전에 확인한다. 원본과 해시는 `Assets/ArtSource/UI/UnderwearMeshIcons20261203/`에 있다. `Characters/fit_thong_underwear.py`는 기존 여성 garment 4만 수정하고 별도 `thong-wardrobe.blend`를 저장하며, `underwear_shape.py`의 같은 규칙은 기본 의상 exporter에도 적용된다. `UI/render_thong_comparison.py`는 저장한 수정본의 세 여성 캐릭터를 전후·정면/후면/양 측면으로 확인한다.

이전 `UI/PackUnderpantsIcon.ps1`은 일반 생성 이미지 1칸 교체 당시 도구이며 현재 메시 직접 렌더 아이콘에는 사용하지 않는다. 당시 원본·해시는 `Assets/ArtSource/UI/UnderpantsIcon20261203/`, 이전 아틀라스는 `.build/ui-icon-20261203/`에 이력으로 보존한다. 현재 방식도 적용 후 `UpdateRuntimeAssetManifest.ps1`을 실행하고 필요한 빌드 자원 복사본을 동기화한다. 게임 빌드/실행 도구가 아니다.

## 다른 PC 준비

Git과 Visual Studio 2022 C++ 도구(MSVC v143·Windows SDK)가 설치된 Windows에서 저장소를 pull하고 다음 명령을 실행한다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Tools\SetupWorkspace.ps1 -Build -Run
```

필수 게임 자원은 비공개 저장소에 포함한다. 준비 스크립트가 `Assets/RuntimeAssets.json`의 파일·해시와 VS 설치를 확인하고, vcpkg가 없으면 저장소 baseline으로 준비한다. 의존성 복원·빌드·자원/DLL 복사를 연결하며 최초 복원에는 인터넷이 필요하다. `-CheckOnly`는 다운로드/빌드/실행 없이 현재 환경을 확인한다. `Tools/UpdateRuntimeAssetManifest.ps1`은 프로젝트의 실제 RuntimeAsset 복사 목록을 읽어 자원 목록을 갱신한다. 자원을 수정할 때 목록도 함께 갱신한다. Blender·Node·별도 Python은 게임 빌드에 필요하지 않다.

## 현재 캐릭터

엔지니어의 현행 긴 헤어는 `finish_engineer_wave_volumes.py`의 연속 곡선·닫힌 육각 단면 웨이브다. 임시 투영 조각 대신 앞머리·관자놀이·뒷머리 흐름과 단일 정수리 가닥을 만든다. 상인은 `complete_remaining_hair.py`, 생존자는 별도 재제작 헤어를 사용한다. 최종 내보내기에는 아래 [현행 제작본](../Assets/ArtSource/Characters/RemainingCharactersFinal20261211/README.md)의 순서를 따른다.

2026-12-11 세 역할 제작·설치: `complete_remaining_body.py`는 연속 단면과 독립 손 변형으로 몸·머리를 맞추고 남캐의 가슴/어깨/광배/상완을 정리한다. `complete_remaining_hair.py`는 엔지니어·상인의 원본 가닥을 닫힌 입체로 만들며 생존자는 별도로 다시 만든 헤어를 보존한다. `rig_remaining_characters.py`는 원본을 보존하며 리그·실제 피부 표면의 의상·게임 파일을 별도 준비한다. `review_remaining_rigs.py`는 엔지니어·생존자의 네 모션, 상인의 걷기·파밍만 검사한다. 상인은 `merchant_motion_samples.py`로 실제 Quaternius Walk_Loop 리타깃과 CorpseLoot/CorpseSearch의 다리 고정 허리 루프를 재현한다. 전체 부품 스키닝/의상 상태를 비교하고, `install_remaining_characters.py`는 세 역할만 검증 후 백업·설치·Debug/Release 동기화한다. `assemble_remaining_character_gallery.py`는 전체 Blender 파일과 미리보기를 만든다. [현행 제작본과 절차](../Assets/ArtSource/Characters/RemainingCharactersFinal20261211/README.md)를 따른다. 게임 빌드·실행 도구가 아니다.

생존자 헤어 재제작: `Characters/rebuild_survivor_hair_clean.py`는 기존 헤어 기하를 사용하지 않고 원본 큰 가닥 윤곽에서 능선과 닫힌 두께를 새로 만든다. 몸·머리·참조 틀의 해시를 보존하며 별도 [SurvivorHairRebuild20261211](../Assets/ArtSource/Characters/SurvivorHairRebuild20261211/README.md)에 저장한다.

2026-12-11 나머지 세 캐릭터 제작: `Characters/build_remaining_fourview.py`는 첨부 원본의 고정 평면 틀과 독립 몸·머리·헤어를 만든다. `finish_remaining_fourview.py`는 의무병에서 정리된 연결 구조를 각 원본의 체형에 맞추고 정면 헤어의 얼굴 공간을 정리한다. `review_remaining_fourview.py`는 저장본을 다시 읽어 몸/헤어 4방향과 사선을 렌더한다. 작업본·비교·남은 범위는 [제작 안내](../Assets/ArtSource/Characters/RemainingFourView20261211/README.md)에 있다. 런타임 설치·리깅·게임 빌드 도구가 아니다.

2026-12-11 트레이너 속옷: `Characters/repair_trainer_underwear.py`는 의무병과 공통 패널 설계를 사용하되 트레이너 몸에 맞춰 브라/팬티 태그만 교체하고 `trainer-underwear-fixed.blend`를 저장한다. `fit_projected_trainer_outfit.py`에서도 호출한다. `repair_medic_underwear.run()`의 기본 의무병 대상은 유지하며 트레이너는 명시적 역할 인자로 선택한다. `review_trainer_underwear.py`는 실제 런타임 메시로 의무병·수정 전·수정 후의 4방향 비교를 생성한다. 게임 빌드/실행을 수행하지 않는다.

2026-12-06 트레이너 예외: `Characters/rig_projected_trainer.py`는 현재 투영 기반 몸·헤어 원본을 보존하며 게임용 리그/가중치를 적용하고 FitnessTrainer만 내보낸다. `fit_projected_trainer_outfit.py`로 기존 착용 항목을 새 몸 표면에 맞춘다. `preview_projected_trainer_rig.py`는 실제 런타임 파일과 기존 모션 4개 표본을 오프라인으로 비교한다. [현행 트레이너 원본과 절차](../Assets/ArtSource/Characters/ProjectedFive/TrainerRigged/README.md)를 따르며, 아래 SixHead 일괄 exporter로 이 트레이너를 덮어쓰지 않는다. 게임 빌드/실행 도구가 아니다.

2026-12-01 확정한 6등신 마네킹 5종의 편집 원본은 [characters.blend](../Assets/ArtSource/Characters/SixHead/characters.blend)다. 역할·출처·검증 범위는 [원본 안내](../Assets/ArtSource/Characters/SixHead/README.md), 바이너리 형식은 [게임용 안내](../Assets/Models/Player/README.md)에 있다.

- `Characters/export_six_head_runtime.py`: 블렌더에서 확정 원본을 열고 실행한다. 저장소의 Assimp DLL과 사용 중인 Mixamo idle.fbx에서 메시 없는 공통 리그를 만들고 5종을 TKCHAR08과 sRGB 팔레트로 내보낸다. 팔의 T 포즈 베이크는 내보내기에만 적용하고 원본 A 포즈를 복원한다. 헤어 본과 안경 가중치를 포함한다.
- `Characters/audit_six_head_runtime.py`: 블렌더에서 실행한다. 실제 게임용 파일의 길이·관절·가중치·법선·인덱스를 읽고 기존 대기 모션의 바인드 보정을 적용해 오프라인 미리보기와 정적 검사 JSON을 생성한다. 게임 테스트가 아니다.
- `Characters/link_six_head_wardrobe.py`: 여성 가슴의 뾰족한 앞부분만 국소 조정하고 그 밖의 몸체·관절·가중치를 보존하며 4종 의상과 상인 평상복을 연결한다. 별도 `wardrobe.blend`·팔레트·피부 가림 자료와 전후 해시를 저장한다. 상인은 조끼·헬멧을 만들지 않는다. 기본 몸체 exporter 뒤에 실행한다.
- `Weapons/update_service_sights.py`: 현재 K2/K5 게임용 메시의 조준 장치·오른쪽 장전손잡이·분리 부품·바닥 표시·아이콘 4칸을 함께 수정한다. `Assets/ArtSource/Weapons/ServiceSights/`에 편집본과 미리보기를 저장한다.
- `Validation/audit_wardrobe_sights.py`: 의상 부위 누락·원래 몸체 보존·무기 부품/인덱스·조준 통로와 가늠쇠 끝 위치·장전손잡이 방향·복사 목록을 읽기 전용으로 검사한다.
- `Validation/validate_six_head_weapons.cmd -1 <출력폴더> wardrobe`는 숨긴 OpenGL 창으로 착용/해제·속옷 겹침·핫팬츠 전환과 4명 개인 의상 저장/재불러오기를 확인한다. `merchant`는 상인 파밍 자세만 검사한다. 기본/`extended`는 기존 파지·장전·포복·1인칭 조준 검사다. 격리 세이브를 쓰며 사용자 화면 자동 조작을 하지 않는다.
- `Validation/validate_six_head_weapons_release.cmd`는 같은 검사 소스를 최적화된 Release 게임 객체와 연결하고 Release에 복사된 Assets를 사용한다. 먼저 Release x64를 빌드한다. 출력 폴더와 모드 인자는 Debug 검사와 같다.
- `Characters/CleanupRetiredCharacters.ps1`: 확정 원본과 새 패키지를 확인한 뒤 이전 캐릭터 삭제 후보를 나열한다. `-Apply`로 삭제와 Debug 자원 동기화를 수행한다. 작업공간 경로·링크를 확인하고 세이브·사용 모션·설치 도구를 제외한다. 최초 실제 삭제 목록은 SixHead/cleanup-manifest.json에 보존했으므로 기록을 덮어쓸 목적으로 다시 실행하지 않는다.

이전 PMX/VRM 변환·엔지니어 시안·의상 제작·캐릭터 중간 버전 도구는 미사용 자료와 함께 삭제했다. 재제작은 확정 블렌더 원본을 수정하고 현재 exporter를 사용한다. 과거 외부 드라이브 추출 경로를 입력으로 사용하지 않는다.

## 애니메이션 도구

12/2 이월 작업 확장: `validate_six_head_weapons.cmd -1 <출력폴더>`는 포복 장전 3시점·동시 전환을 포함한 기본 192개, 세 번째 인자 `extended`를 붙이면 이동/웅크림·대표 체형·±89도 조준의 216개만 검사한다. 예: `Tools/Validation/validate_six_head_weapons.cmd -1 .build/character-backlog-20261202/final-extended extended`. 이동 조준은 월드 좌표로 오차를 비교한다. `Validation/validate_terrain_movement.cmd`는 현재 Debug 객체 응답 목록이 준비된 뒤 실제 경사 높이장 3곳의 이동·점프·착지·광선을 검사하며 시각 발 접촉은 검사하지 않는다.

`TARKOV_FRAME_METRICS`를 CSV 절대 경로로 지정하면 게임 메인 루프의 프레임 CPU 구간을 기록한다. 키 에지 비트는 W/A/S/D/V/Z/Tab/R/1/2/3/T/Enter/Esc 순서이며 GPU 대기 타임아웃 시간도 누적한다. 입력 상태 읽기→swap 반환은 실제 장치 입력→표시 지연과 다르다. 측정 장면·포커스·로딩/조작 조건을 함께 기록한다. 현재 초상화 진단 카메라 표본을 정상 레이드 성능으로 비교하지 않는다.

무장 실행 진단은 `Tools/Validation/validate_six_head_weapons.cmd -1 .build/character-compatibility-20261202/runtime`처럼 실행할 수 있다. 첫 인자 -1은 전체, 0~3은 단일 캐릭터이며 두 번째 인자는 출력 폴더다. 날짜별 폴더를 지정해 이전 결과를 보존한다. 인자를 생략하면 기존 12/1 경로를 사용하므로 기록 보존이 필요할 때 생략하지 않는다. 12/2에는 ±65도 ADS와 ±45도 3인칭 측면 캡처를 추가해 전체 144개로 확장했고 `graphics.txt`에 실제 OpenGL 장치 정보를 남긴다. [최신 실행 결과](../docs/IMPLEMENTED.md#six-head-runtime-validation-20261202)를 따른다.

`node Tools/Animations/audit_character_compatibility.mjs`는 외부 패키지 없이 현재 5종 TKCHAR08/공통 리그·내보내기 해시, Mixamo 51개 FBX의 몸체 관절/채널, Quaternius 사용 take·리타깃 관절, 카탈로그 보조 `.anim` 형식을 정적으로 읽는다. `.build/character-compatibility-20261201/static-assets.json`에 결과를 기록하며 모델·Blender 원본·세이브를 수정하지 않는다. Assimp 로더·C++ 빌드·게임·전체 자세/IK 품질 검증을 실행하지 않는다. 보고서 날짜는 현재 점검 기준일이며 나중에 재사용할 때 기준일과 출력 경로를 함께 갱신한다.

`Tools/Animations/`의 기존 모션 취득·목록·정적 경로 확인 도구는 유지한다. 게임 사용본은 [Imported 안내](../Assets/Animations/Characters/Imported/README.md), 출처와 조건은 `Assets/Licenses/ANIMATION_NOTICES.txt`에 있다. 이번 정리에서는 사용 모션과 취득 ZIP/FBX를 삭제하지 않았다.

`Tools/Validation/`의 기존 C++ 도구는 별도 빌드 대상이다. 초기 캐릭터 교체 단계에서는 프로젝트 방침에 따라 빌드·테스트·게임 실행 없이 에셋 정적 확인과 Blender 렌더만 수행했다. 이후 사용자가 요청한 실행 범위는 아래와 같다.

2026-12-01 후속 사용자 요청으로 `Validation/validate_six_head_weapons.cmd`를 추가·실행했다. 먼저 현재 Debug x64 게임을 빌드한 뒤 호출한다. 최신 게임 객체 파일에 진단 소스를 연결해 실제 OpenGL/캐릭터/무장 코드를 실행하고 `.build/character-compatibility-20261201/runtime/`에 CSV·PNG·결과 JSON을 기록한다. 선택 인자 0~3은 해당 캐릭터만 점검한다. 일반 파지/서서 장전·ADS는 손목 3cm, 조준선 2mm를 확인하며, 전체 장면은 지면 침범 2cm를 검사한다. 가져온 포복 장전·전환의 손 위치와 보조손을 떼는 포복 이동은 별도 시각 판단이 필요하다. 수치 실패가 있으면 종료 코드 1이다. 세이브를 로드/저장하지 않으며 메인 게임의 입력·AI·Release·전체 레이드 검증을 대신하지 않는다. 최종 실행의 판단·제약은 [실행 기록](../docs/IMPLEMENTED.md#six-head-runtime-validation)을 따른다.


### 리뷰 설계 정적 대조 · 2026-12-11

`Validation/audit_review_implementation.py`는 프로젝트 소스 등록·로컬 include·소스 구분자, 대화 이동 대상·관계 이벤트 노드, POI/구역·가구 프리팹 참조를 대조하고 `.build/review-checklist-20261211/static-audit.json`을 기록한다. C++ 타입·링크 검사, 테스트 또는 게임 실행 도구가 아니다. `Project_Tarkov/Tests/story_state_test.cpp`는 STORY 원자적 읽기·미지 방 소비·대화 재생 무효과 회귀 소스이며 이번 작업에서는 실행하지 않았다.

2026-12-11 설계 보완: `Project_Tarkov/Tests/scene_design_test.cpp`는 회전 충돌/게이트·POI 변환·엔딩 순차 도착·LOD 경계 회귀 소스다. dialogue/story_state 회귀 소스는 정상 종료 결과·취소·회상·중복 수령을 다룬다. 기존 숨김 창 검증 소스는 독립 HideoutScene/RaidScene 소유권에 맞췄다. 이번 작업에서는 이 회귀 소스의 빌드·실행을 하지 않았으며 정적 감사와 구분한다.

`Tools/Validation/draw_city_map.ps1`은 실제 locations.layout/city.layout/checkpoint.route에서 회전·스폰·탈출·검문소를 읽어 `docs/img/city-map-20261211.png`를 생성한다. 게임 실행 없이 System.Drawing으로 그리는 배치도이며 지형/식생 전체나 실제 가시성을 나타내지는 않는다.

### 효과음 제작

`node Tools/Audio/generate-audio.cjs`는 외부 샘플 없이 CC0 효과음 27개를 `Assets/Audio/`에 제작하고 SHA-256/파형 통계를 갱신한다. [적용 범위](../Assets/Audio/README.md). 파일을 변경하면 `Tools/UpdateRuntimeAssetManifest.ps1`로 배포 매니페스트를 갱신한다. 게임 빌드·실행은 하지 않는다.
