# 프로젝트 구조와 작업 경계

폴더·경로 갱신일: 2026-12-12. 현재 소스와 프로젝트 설정을 설명한다. 기본 실행 빌드는 `Project_Tarkov/x64/Release/Project_Tarkov.exe`로 통일하며 `Play.cmd`로 연다. Debug 구성은 별도 개발용이다.

2026-12-03 정리: 과거 에셋 복사본·미채택 팩·자동 백업·오래된 검증 산출물 127개(515.91 MiB), 빈 폴더 31개를 삭제했다. `.build/` 전체·설치 의존성·세이브·참고 자료는 유지했다. `Project_Tarkov/Project_Tarkov/`는 과거 세이브와 사용자 설정이 남아 있으므로 유지한다. 파일별 사유·SHA-256과 삭제한 폴더는 [정리 목록](../Assets/_Archive/cleanup-2026-12-03.json)에 있다. `Tools/CleanupUnusedFiles.ps1`은 삭제 전 미리보기, `-Apply`는 기록 후 삭제를 수행하며 기존 기록을 덮어쓰지 않는다.

## 파일·폴더 관계도

저장소 루트 기준이다. 주요 관리 파일을 표시하며, 생성 폴더의 내용은 빌드·실행 여부에 따라 달라진다.

```text
Project_Tarkov/                     저장소 루트
├─ Project_Tarkov.sln               Visual Studio 진입점
├─ vcpkg.json                       의존성 선언
├─ README.md                        시작 안내와 문서 링크
├─ SKILL.md                         개발·문서 관리 규칙
├─ Open_Source_Licenses.txt         제3자 라이선스 원문
├─ Project_Tarkov/                  내부 프로젝트 폴더
│  ├─ src/                         관리하는 소스 코드
│  │  ├─ Project_Tarkov.vcxproj     빌드 대상·경로 설정
│  │  ├─ Project_Tarkov.vcxproj.filters
│  │  ├─ main.cpp
│  │  ├─ Core/                     실행·입력·경로
│  │  ├─ Game/                     게임 규칙과 UI
│  │  │  ├─ Character/  Combat/  Config/
│  │  │  ├─ Hideout/                은신처/회상 라우트·UI 명령·StoryState
│  │  │  ├─ Inventory/  Raid/       레이드/초병/엔딩 라우트
│  │  │  ├─ Dialogue/   Relationship/ Trading/
│  │  │  ├─ UI/         World/     HUD 명령 큐·공유 GameplayScene·POI/구역
│  │  ├─ Animation/  Graphics/
│  │  └─ Physics/    Scene/
│  ├─ x64/Release/                 최신 실행·빌드 결과 (Play.cmd 대상)
│  │  ├─ Project_Tarkov.exe, DLL
│  │  ├─ Assets/                   배포용 복사 자원
│  │  ├─ obj/                      컴파일 중간 파일
│  │  └─ Saves/                    사용자 저장 데이터
│  └─ Project_Tarkov/Saves/        과거 저장 경로, 보존 대상
├─ Assets/                         관리하는 런타임 자원
│  ├─ Animations/  Dialogue/  Maps/  Models/
│  ├─ Audio/                       직접 합성 CC0 WAV 27개·제작 해시·동작 안내
│  ├─ ArtSource/Characters/         확정 몸체·별도 의상 편집본·미리보기, 배포 제외
│  │  ├─ ProjectedFive/TrainerRigged/ 현행 트레이너 리깅본·교체 전 복구본·오프라인 자세 검토
│  │  ├─ RemainingFourView20261211/ 나머지 3종 제작본·원본 평면 틀·저장본 비교 렌더, 런타임 미적용
│  │  ├─ SurvivorHairRebuild20261211/ 생존자 헤어 재제작·실제 두개골 덮개 수정·몸/머리 보존 해시
│  │  └─ RemainingCharactersFinal20261211/ 현행 나머지 3종·전체 Blender·리깅/의상·파밍 9경로·RuntimeContactReview 실행 근거·교체 전 복구본
│  ├─ ArtSource/Weapons/ServiceSights/ K2/K5 편집본·사용자 참고·검토 렌더, 배포 제외
│  ├─ ArtSource/UI/UnderpantsIcon20261203/ 독립 생성 아이콘 원본·제작 해시, 배포 제외
│  ├─ ArtSource/UI/UnderwearMeshIcons20261203/ 현행 속옷 메시 직접 렌더·장면·적용 해시, 배포 제외
│  ├─ Shaders/     UI/
│  ├─ Licenses/                    게임에 동봉하는 모션·오디오 고지/원문
│  └─ _Archive/                    취득 원본·미사용/이전 에셋, 배포 제외
├─ Tools/                          제작·검증 도구
│  ├─ Audio/                       외부 샘플 없는 효과음 합성 스크립트
│  ├─ Distribution/                매니페스트·PE import·고지 대조 및 내부 검증 ZIP 도구
│  ├─ Characters/                 확정 5종 exporter·정적 확인·자료 정리
│  ├─ Animations/                 취득·정적 검사·에셋 이동 도구
│  └─ Validation/                 별도 C++ 검증 소스
├─ docs/
│  ├─ IMPLEMENTED.md              구현 사양·검증·과거 이력
│  ├─ PLANNED.md                  미완료 작업·완료 기준
│  ├─ ARCHITECTURE.md             이 관계도·경로·책임
│  ├─ licenses/README.md          라이선스 확인·교체 계획
│  └─ img/                        남겨둔 맵·게임 흐름 참고 이미지
├─ .build/                        재생성 캐시와 남겨둔 작업 자료
├─ vcpkg_installed/               복원된 의존성
└─ .vs/                           로컬 IDE 상태
```

`Project_Tarkov.sln` → `Project_Tarkov/src/Project_Tarkov.vcxproj` → `Project_Tarkov/<Platform>/<Configuration>/`이 빌드 연결이다. 기본 x64 Release 출력은 `Project_Tarkov/x64/Release/`다. 과거 Debug 출력의 세이브·중간 자료는 보존한다. 개발 실행은 루트 `Assets/`를 우선 사용하고, 배포 시 실행 파일 옆 `Assets/`를 사용한다. 세이브 선택 규칙은 아래 절을 따른다.

기존 캐릭터 편집 원본·미리보기·변환/삭제 인벤토리는 Assets/ArtSource/Characters/SixHead/에 보존한다. 몸체는 characters.blend, 추가 의상 표면/가중치는 별도 wardrobe.blend에 있다. 2026-12-06 교체한 트레이너의 현행 편집본은 ProjectedFive/TrainerRigged/trainer-underwear-fixed.blend이며, 같은 폴더에 runtime-manifest.json과 PreviousRuntime 복구본·자세 렌더를 둔다. 게임은 Models/Player/의 역할별 character.mesh/png, equipment.png, surface.coverage와 공통 humanoid.rig를 사용한다. SixHead의 runtime-manifest.json은 기존 승인 몸체, wardrobe-manifest.json은 당시 의상 추가 전후 해시와 부위 수량이다. 구형 원본·시안·복구용 외형·제작 도구·캐릭터 빌드 복사본은 2026-12-01 사용자 요청으로 삭제했다. 현행 모션·세이브·그 외 빌드 자료는 보존하며 .build/ 전체를 일괄 삭제하지 않는다.

`docs/distribution/`에는 준비본 실행 안내와 R2~R9 플레이 확인 양식을 둔다. `Tools/Distribution/prepare_validation_package.py`의 생성물은 `.build/distribution-preflight-*/`이며, ZIP/패키지/해시 보고서는 생성물이다. 버전 관리용 요약 근거는 `docs/reviews/distribution-preflight-2026-12-03.json`에 보존한다. `Assets/Licenses/UI_SOURCES.txt`는 런타임에 포함하는 UI 출처 기록이다.

12/3 제보 수정 이후 성공 탈출은 `RaidResultScene`, 사망/MIA는 `RaidScene`의 종료 상태에서 공통 `ResultHud`를 사용한다. 실패 정산의 소유권과 기존 HUD를 유지해 새 캐릭터/미리보기 없이 결과를 표시하며 저장 재시도·종료 차단·귀환을 처리한다. 수정 빌드/격리 저장/회귀 산출물은 `.build/user-report-fixes-20261203/`, 근거는 `docs/reviews/user-playtest-fixes-2026-12-03.json`에 둔다.

## 폴더 역할

- `Project_Tarkov.sln`: 저장소 루트의 Visual Studio 진입점.
- `Project_Tarkov/src/Project_Tarkov.vcxproj`, `.filters`: 컴파일 대상과 솔루션 탐색기 표시 목록.
- `Project_Tarkov/src/Core/`: 실행 루프·입력·로그·경로 탐색·에셋 카탈로그.
- `Project_Tarkov/src/Game/Character/`, `Combat/`: 캐릭터와 생존 상태, 전투·AI·루팅.
- `Project_Tarkov/src/Game/Raid/`: 레이드 진행, 결과 장면, 상태와 결과 데이터.
- `Project_Tarkov/src/Game/Hideout/`: 저장 프로필, 은신처 상호작용, 가구 명령의 저장·실패 롤백.
- `Project_Tarkov/src/Game/Trading/`: 상인 재고, 단계형 거래, 공용·개인 임무 상태와 HIDEOUT 저장 직렬화.
- `Project_Tarkov/src/Game/Inventory/`: 아이템 데이터와 UI에 의존하지 않는 인벤토리 명령.
- `Project_Tarkov/src/Game/UI/`: RaidHud·HideoutHud·InventoryHud·ResultHud와 공통 HudWidgets·InventoryUi.
- `Project_Tarkov/src/Game/World/`: 맵 로딩과 절차적 배치 구현. `RaidMapResources`는 레이드 충돌·배칭·수목을 공유하며 `Core/AssetLifetime.h`의 세션 캐시는 장면 해제 후 OpenGL 창 파괴 전에 비운다. 기본 도형과 배칭은 `Project_Tarkov/src/Graphics/WorldGeometry.*`를 사용한다.
- `Project_Tarkov/src/Animation/`, `Graphics/`, `Physics/`, `Scene/`: 애니메이션·표현·충돌·장면 기반 코드.
- `Assets/`: 런타임에 읽는 메시·텍스처·모션·셰이더·맵 데이터. [맵 데이터 형식](../Assets/Maps/README.md).
- Assets/ArtSource/Characters/SixHead/: 현행 캐릭터 원본·미리보기·출처/변환/삭제 기록. 이전 캐릭터 보관본은 삭제했고 현재 모션 취득 원본은 Assets/_Archive/Animations/ 등에 유지한다.
- `Tools/`: 캐릭터 제작 및 별도 검증 소스. [사용 안내](../Tools/README.md).
- `docs/IMPLEMENTED.md`: 현재 사양. `docs/PLANNED.md`: 후속 계획과 완료 상태. `docs/IMPLEMENTED.md`의 [과거 변경 이력 부록](IMPLEMENTED.md#change-history): 당시 변경 기록.
- `Project_Tarkov/x64/Debug/`: EXE·DLL·복사된 Assets, 중간 파일 `obj/Project_Tarkov/`, 기본 `Saves/`, 별도 검증 결과 `qa/`.
- `.build/`, `vcpkg_installed/`: 의존성 캐시 및 기존 작업 자료. 게임 빌드·테스트 출력 위치를 이쪽으로 옮기지 않는다.

이전 프로젝트 위치의 세이브·IDE 개인 설정·생성물은 호환과 데이터 보존을 위해 남아 있을 수 있다. 이 폴더들을 새 소스의 중복 사본으로 보고 일괄 삭제하지 않는다. `vc140.pdb`는 Git 추적에서 제외되었고 `.pdb`는 ignore한다. Wavefront 모델인 `Assets/Models/Weapons/*.obj`는 컴파일 중간 파일과 다르게 관리한다.

## 책임과 데이터 흐름

장면 수명과 플레이어·충돌 월드·렌더 자원은 공통 `GameplayScene`이 관리한다. `HideoutScene`과 `RaidScene`은 독립 상태와 메서드를 소유하는 Scene이며, 은신처의 실제 Update/Render와 레이드/결과의 경로를 분리한다. `GalleryScene`과 `EndingScene`도 `RequestLoad`로 전환한다. `Hideout`은 장면과 구분되는 저장 프로필이다.

화면은 `InventoryCommands::Command`를 생성하고 일반 조작은 `InventoryCommands::Execute`, 레이드 조작은 `ApplyRaid`, 은신처 조작은 `Hideout::ApplyInventoryCommand`로 전달한다. 은신처 HUD는 의도를 큐에 기록하고 Update가 가구 종류·수납을 검증한다. 아이템 연산은 영향받는 인벤토리에서 원자적으로 반영하고 디스크 실패 시 dirty 상태를 유지해 재시도한다. UI의 포커스·생존 여부 같은 입력 조건은 화면/장면에서 검사한다.

`HudWidgets`의 장비 카드 테두리·인체 표시·캐릭터 미리보기를 여러 화면에서 재사용한다. ImGui 렌더 콜백에 넘기는 미리보기 객체는 프레임 렌더 종료까지 살아 있어야 한다. 화면을 더 분리할 때 함수 내부 임시 객체의 주소를 콜백에 넘겨 수명을 단축하지 않는다.

### 2026-12-11 장면·UI·영속성 경계

`Game/World/GameplayScene.h/.cpp`는 공통 표현 자원 수명과 전달받은 저장 프로필만 관리한다. 은신처 전용 상태/메서드는 `HideoutScene`, 레이드 전용 전투·루팅·정산·검문소 상태/메서드는 `RaidScene`이 소유하며 공통 클래스에서 분기하지 않는다. `Game/Hideout/HideoutScene.h`와 `GalleryScene.h`가 은신처/회상 라우트를, `Game/Raid/RaidScene.h`와 `EndingScene.h`가 레이드/엔딩 라우트를 선언한다. 은신처 구현은 `HideoutScene.cpp`, 상태 전이/현황판/회상은 `HideoutUi.cpp`, 실제 라우트는 `HideoutSceneRoutes.cpp`, 검문소 연출은 `Raid/Checkpoint.cpp`에 둔다. 전환은 `RequestLoad`를 사용하며 후보 초기화와 첫 Render 성공 후 CommitLoad에서 출격 보호 스냅샷을 저장한 다음 기존 장면을 파괴한다. 이 준비/저장에 실패하면 후보를 해제하고 기존 장면에 오류를 전달한다.

`HideoutUi`는 배타적 모달 상태다. HUD는 명령 큐를 반환하고 Update가 적용한다. 이때 일반 행동은 dirty/revision을 갱신하고 0.5초 이상의 안전한 시점에 한 번 저장한다. 출격·회상 장면 이동·종료는 Flush 성공을 요구한다. 레이드 정산은 기존의 동기 저장·재시도 경계를 유지한다. `.build/`의 적용 스크립트와 정적 확인 보고서는 생성/작업 자료이며 런타임 배포 대상이 아니다.

`HIDEOUT 29`는 기존 개인 장비 절에 `RELATIONS 1`, `STORY 1`을 더한다. `StoryState.h`의 RoomState는 잠금/방문자를 저장하고, 문 충돌은 Scene의 런타임 게이트 ID로 관리한다. `Relationship` 모듈은 엔진 전역에 직접 의존하지 않고 호스트가 이벤트 파일 경로와 로그 함수를 전달한다. 대화 세션의 replayMode는 효과·특수 후속 동작을 차단한다.

대화 데이터는 `Assets/Dialogue/*.dlg`, 이벤트 조건은 `events.layout`, 초상화는 `Portraits/*.png`다. 방 상호작용은 `HideoutLayout::Interaction {kind,index,room}`, 맵은 `LAYOUT 2`의 POI/region 벡터다. `Tools/Validation/audit_review_implementation.py`는 프로젝트 등록·include·구분자·데이터 참조만 대조하며 컴파일·테스트·게임 실행을 하지 않는다.


## 에셋 경로와 배포

비공개 개발 저장소의 clone/pull에 실행용 Mixamo FBX 51개와 캐릭터/맵/환경/UI를 포함한다. `Tools/SetupWorkspace.ps1`이 `Assets/RuntimeAssets.json`의 자원 해시를 확인하고 vcpkg 준비·의존성 복원·빌드를 연결한다. `Tools/UpdateRuntimeAssetManifest.ps1`은 MSBuild의 RuntimeAsset 목록을 읽어 인벤토리를 생성한다. Git LFS와 수동 모션 다운로드는 필요 없고 취득 ZIP·원본 보관 폴더는 선택 자료다. Windows Git·Visual Studio 2022 C++ 도구/SDK는 사전 설치하며 최초 vcpkg 복원에 인터넷이 필요하다.

`AssetCatalog.h`는 논리 파일 이름, `RuntimePaths`는 파일 시스템 경로를 담당한다. 로더는 UTF-8 경로를 처리하고 현재 작업 디렉터리를 바꾸지 않는다.

에셋은 `TARKOV_ASSET_ROOT` 절대 경로가 최우선이다. 미지정 시 실행 파일의 상위에서 `vcpkg.json`과 `Project_Tarkov/src/`가 있는 저장소를 찾으면 그 루트의 Assets를 사용하고, 저장소 밖 패키지는 EXE 옆 Assets를 사용한다. 개발 중 출력 폴더의 에셋을 직접 확인하려면 `TARKOV_ASSET_ROOT`를 그 폴더로 지정한다.

`CopyRuntimeAssets`는 아파트 런타임 메시/매니페스트/재질(.bin/.txt/.png), 캐릭터 메시·팔레트(.mesh/.png)·메시 없는 공통 리그(.rig), 수목 런타임 메시/LOD(.bin/.txt)·수목 PNG와 환경 재질 JPG, 시작/로딩 UI PNG, 셰이더 확장자(.vs/.fs), 애니메이션(.anim/.fbx/.glb), 맵(.layout/.parts), 대화(.dlg/.layout/PNG), UI PNG, 무기 OBJ, 공통 humanoid.rig, 캐릭터 character.mesh/png·equipment.png·surface.coverage 및 `Assets/Licenses/`를 명시적으로 복사한다. 취득 ZIP·HTML·편집 원본·`Assets/_Archive/`는 포함하지 않는다. 기존 출력 폴더의 오래된 파일을 자동 삭제하는 타깃은 없다. 이번 정리에서 현재 원본에 없거나 배포 형식이 아닌 이전 출력 에셋은 `Assets/_Archive/BuildCopies/`로 이동했고, 앞으로도 배포본은 새 패키지 폴더에 필요한 결과만 구성한다. 사용자 세이브는 포함하지 않는다.

2026-11-20: 현재 소스에 없는 과거 모션·개별 의상 메시·제작 메타데이터 등 출력 파일 36개를 `Assets/_Archive/BuildCopies/Debug/Cleanup-2026-11-20/`로 이동했다. [파일별 이동 기록과 보존 범위](../Assets/_Archive/BuildCopies/Debug/Cleanup-2026-11-20/README.md)를 참고한다. 당시 유지한 Ch22_nonPBR.fbx는 2026-12-01 메시 없는 공통 리그로 대체하고 삭제했다. 빈 모션·모델 하위 폴더만 정리했고, 필요한 자산의 원본/출력 해시를 대조했다.

실제 외부 모션은 `Assets/Animations/Characters/Imported/`의 Mixamo FBX 51개와 Quaternius GLB 1개다. 카탈로그와 상태 선택 코드가 이 경로를 사용한다. 기존 `Locomotion/` FBX 4종과 대체된 보조 `.anim` 9종은 `Assets/_Archive/LegacyAssets/`로 이동했다. 취득 팩·미사용 모션과 출처 기록은 `Assets/_Archive/Animations/ThirdParty/`에 보관한다. [사용/취득 구분](../Assets/Animations/Characters/Imported/README.md)을 참고한다.

`Tools/Animations/audit_character_compatibility.mjs`는 현행 메시·리그·모션의 정적 파일/관절/채널 대조 도구다. 외부 패키지 없이 Node로 실행하며 `.build/character-compatibility-20261201/`에 생성 보고서를 둔다. 런타임 배포 파일이나 C++ 게임 실행 경로에는 포함하지 않는다.

`Tools/Validation/validate_six_head_weapons.cpp/.cmd`는 Debug 게임 객체 파일과 연결되는 별도 OpenGL 진단 실행 파일이다. 테스트 소스에서만 CharacterVisual의 내부 포즈/총기 행렬을 읽어 파지·조준·지면 오차와 캡처를 기록한다. 게임 프로젝트의 컴파일 목록과 런타임 배포에는 추가하지 않는다. 출력과 격리 세이브 경로는 `.build/character-compatibility-20261201/runtime/` 아래다.

## 세이브 선택

`HIDEOUT 24`는 캐릭터별 개인 인벤토리·HP·수분·스태미나와 활성 체형을 추가한다. 활성 소지품은 본문에 한 번만 기록하고 `CHARACTERS 1`에는 비활성 캐릭터 상태를 기록한다. 구조 대상의 고유 ID·외형·소지품은 CombatSystem → Hideout::Recover → 프로필 → 선택 플레이어/주민/결과 화면으로 전달한다. 신규 게임의 SCAV 모집 3명과 추가 방 개방 2개를 구분한다. v23 이하 이관은 원본의 버전별 백업을 만든 뒤 게임 로딩·저장 경로에서 수행하며 개발 도구로 직접 수정하지 않는다. 이관·재시도·4종 전환은 실행 확인 전이다.

1. `TARKOV_SAVE_ROOT`가 지정되면 그 절대 경로를 사용한다.
2. 미지정 시 EXE 옆 `Saves/hideout.txt`가 있으면 우선 사용한다. 과거 폴더에 다른 프로필이 있어도 이 우선순위는 유지된다.
3. EXE 옆에 프로필이 없으면 저장소 루트 `Saves`, 예전 `Project_Tarkov/Project_Tarkov/Saves`, `Project_Tarkov/Saves`를 탐색한다. 하나면 그대로 사용하고, 둘 이상이면 경로 지정이 필요하다.
4. 기존 파일이 없으면 EXE 옆 Saves를 사용한다.

탐색 과정은 프로필을 이동·병합·변환하지 않는다. 게임이 프로필을 로드하고 저장할 때 기존 버전 변환과 저장 동작이 수행된다. 현재 저장 헤더는 `HIDEOUT 29`다. `RELATIONS 1`과 `STORY 1`에 관계·이야기·방 상태를 기록한다. 인벤토리·바닥 아이템·상점의 가방/조끼 내용물을 재귀적으로 저장하고 관계 데이터를 별도 섹션에 보존한다. 이전 v1~v28 저장은 원본을 버전별 백업한 뒤 현재 형식으로 원자적 저장한다. `TRADING 4`는 상인·임무·시세·거래 이력 행 개수를 저장해 미래 항목을 건너뛰고 새 항목은 기본값으로 초기화한다. 잘못된 슬롯·겹침·과도한 중첩이나 미래 버전은 원본을 변경하지 않고 호환 오류를 표시한다. 이전 프로필을 수동으로 옮기려면 게임을 종료하고 파일을 백업한 뒤 경로를 지정한다. 두 프로필을 자동 병합하는 기능은 없다.

## 추가 파일을 넣을 때

`Tools/Validation/validate_terrain_movement.cpp/.cmd`는 현재 Debug 게임 객체에 연결하는 별도 CPU 지형 물리 검사다. 애니메이션 진단의 세 번째 `extended` 인자는 대표 체형/이동/웅크림/극단 시점만 실행한다. 최신 이월 결과와 로컬 검증 패키지는 `.build/character-backlog-20261202/`의 생성물이며 배포 원본/사용자 세이브와 구분한다. `Core/Application.cpp`의 선택적 TARKOV_FRAME_METRICS는 호출자가 지정한 CSV에만 프레임 CPU 구간을 기록하며 게임 저장 형식과 무관하다.

새 cpp/h는 `.vcxproj`와 `.filters` 양쪽에 등록한다. 새 런타임 자원 종류는 `CopyRuntimeAssets`의 선택 범위와 카탈로그를 확인한다. 제작 스크립트의 상대 인자는 저장소 루트 기준이다. 에셋 이동과 게임 규칙 변경은 분리해 기록한다.

`.gitattributes`는 텍스트·바이너리 분류만 설정한다. Git LFS 필터와 기존 이력 변환은 적용하지 않았다. LFS는 원격 저장소 지원과 저장 용량 정책을 확인한 뒤 별도 도입할 항목이다.

## 확인 범위

이전 구조 정리 커밋 `27ad256`의 문서에는 Debug/x64 빌드·시작 스모크 테스트·Python 구문 검사 결과가 기록되어 있다. 이번 후속 작업에서는 소스 include 경로, 프로젝트/필터 목록을 대조했고 연결 누락은 발견하지 못했다. 이 대조는 컴파일이나 플레이 검증이 아니다. 이번에는 빌드·테스트·게임 실행을 하지 않았다.

## 2026-11-12 소스 위치 변경

루트의 `src/`를 `Project_Tarkov/src/`로 이동했다. 솔루션은 새 프로젝트 위치를 참조하며, 프로젝트 기준 저장소 루트는 두 단계 상위다. vcpkg 매니페스트·설치·캐시와 런타임 에셋 경로를 이에 맞췄다. RuntimePaths의 저장소 판별도 새 소스 경로를 사용한다. 출력 및 세이브 경로는 유지하며 빌드·테스트·게임 실행은 수행하지 않았다.

2026-12-01 캐릭터 정리: 새 5종 파일을 Debug 자원에 동기화하고 구형 캐릭터 사이드카/공통 FBX/시안/복사본을 삭제했다. [실제 삭제 목록](../Assets/ArtSource/Characters/SixHead/cleanup-manifest.json)을 보존했다. 세이브·사용 모션은 유지했고 빌드·테스트·게임 실행은 하지 않았다.

`World/UrbanScenery.*`는 city.layout의 구역별 3단계 메시와 시야 컬링을 관리하고 `SceneryLod.h`가 거리/히스테리시스 정책을 제공한다. `Physics/OrientedBox.h`는 yaw OBB와 이동/레이 판정을, `Raid/EndingPath.h`는 checkpoint.route 읽기와 순차 도착 판정을 담당한다. 대화 세션은 종료 결과만 반환하며 저장 프로필 반영은 각 장면의 종료 처리 책임이다.
