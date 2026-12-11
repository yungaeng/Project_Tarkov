# 게임 캐릭터 5종

2026-12-12 파밍 후속 수정·실행 확인: 한쪽 무릎의 오른발 지지, 새 몸의 침대 높이, 침대 휴식 루트 단위, Euler 분기 전환 중 팔 튐, 대상에 맞춘 상체/손 접촉을 게임 코드에서 수정했다. 세 캐릭터의 모든 수행자/대상 조합을 포함한 고정 지지면 51조건을 실제 게임 렌더링·IK로 검사했고 Debug/Release 빌드에 반영했다. [실행 결과와 제한](../../ArtSource/Characters/RemainingCharactersFinal20261211/README.md#파밍-자세접촉-실행-검사--2026-12-12)을 따른다. 아래 외형 교체 기록의 미실행 표시는 당시 검사 단계다.

2026-12-12 남캐 후속 수정: 가슴·어깨·상완의 연결과 과한 광배 깊이를 정리하고, 실제 메시 단면을 사용해 복부·다리 비례를 다시 맞췄다. 팔이 붙어 한 실루엣이 되는 높이의 전체 폭을 가슴 폭으로 쓰지 않는다. 수정한 상인·생존자에 리그·의상을 다시 피팅했다. 상인은 최종 요청대로 비무장 걷기·파밍만, 엔지니어·생존자는 기존 네 모션과 착용 상태를 오프라인 확인했다. 최신 세 역할 원본과 검증/설치 기록은 [최종 제작 안내](../../ArtSource/Characters/RemainingCharactersFinal20261211/README.md)에 있다. 게임 빌드·실행은 수행하지 않았다.

2026-12-11 나머지 세 역할 교체: 엔지니어·상인·한국 생존자의 새 몸·머리·헤어에 리그와 의상을 적용해 `FacilitiesEngineer`, `GoldenMerchant`, `KoreanSurvivor` 패키지를 교체했다. 남캐의 가슴·어깨·광배·상완 연결과 생존자의 헤어/두개골 관통을 정리했다. 현행 편집본·리깅본·원본 4면도·교체 전 복구본과 확인 범위는 [RemainingCharactersFinal20261211 안내](../../ArtSource/Characters/RemainingCharactersFinal20261211/README.md)를 따른다. 저장소와 Debug/Release 자원을 동기화했으며 의무병·트레이너·공통 리그는 보존했다. 대기/걷기/달리기/웅크리기 12개 표본과 32개 착용 상태를 오프라인 확인했다. 게임 빌드·실행은 수행하지 않았다. 아래 2026-12-07의 나머지 세 역할 복원 설명은 교체 전 이력이다.

2026-12-11 트레이너의 브라·팬티를 의무병과 같은 패널 구조로 체형에 맞춰 수정했다. 현재 편집본은 `ProjectedFive/TrainerRigged/trainer-underwear-fixed.blend`이며 [제작 안내](../../ArtSource/Characters/ProjectedFive/TrainerRigged/README.md)에 비교와 재내보내기 절차가 있다. `FitnessTrainer/surface.coverage`는 의무병과 같은 `TKSHELL2` 마지막 필드 0을 사용해 열린 브라 부위의 피부를 보존한다. 몸·헤어·다른 의상 및 다른 캐릭터는 보존한다.

의무병 속옷/어깨 후속 수정: `CombatMedic/surface.coverage`의 `TKSHELL2`는 `TKSHELL1` 필드 뒤 브라 피부 가림 여부(0/1)를 추가한다. 0이면 어깨·상완·목선·암홀의 원래 피부를 유지한다. 다른 역할의 기존 형식은 그대로 읽는다. `repair_medic_underwear.py`가 새 스포츠 브라와 연속된 티팬티 메시를 생성하며 다른 부위 정점 기록은 보존한다.

2026-12-07 현재: 의무병은 [MedicRigged](../../ArtSource/Characters/ProjectedFive/MedicRigged/README.md)의 별도 몸·머리·헤어 리깅본, 트레이너는 투영 기반 포니테일 제작본을 사용한다. 한국 생존자·상인·엔지니어는 사용자가 지정한 `SixHead/wardrobe-front.png`의 실제 원본 `wardrobe.blend`에서 메시와 승인 팔레트를 복원했다. 나머지 세 역할의 재내보내기는 `restore_wardrobe_remaining.py`를 사용한다. 이전 일괄 exporter는 새 의무병/트레이너 덮어쓰기를 차단한다.

루트의 `Play.cmd`는 최신 Release 실행 파일과 저장소 `Assets` 경로를 명시한다. 2026-12-07 검사는 생산 렌더러의 5종·40개 시점, 의무병/트레이너 무기·자세 각 48개 표본, 4종 의상 전환·레이어 억제·격리 프로필 저장/복원을 포함한다. 실제 레이드 전체 플레이를 완료했다는 뜻은 아니다. 이후 내용은 이전 제작 이력이다.

확정 외형과 제작 원본은 [SixHead 안내](../../ArtSource/Characters/SixHead/README.md)에 있다.

2026-12-06 트레이너는 현재 제작 중인 투영 기반 캐릭터의 리깅본으로 교체했다. 이 캐릭터의 현행 원본·재내보내기·오프라인 모션 확인·남은 인게임 확인은 [TrainerRigged 안내](../../ArtSource/Characters/ProjectedFive/TrainerRigged/README.md)를 따른다. 다른 네 캐릭터는 기존 제작본을 유지한다. SixHead 5종 일괄 exporter로 새 트레이너를 덮어쓰지 않는다.

- `KoreanSurvivor/`: 짙은 크롭컷 남성, PMC/생존자.
- `GoldenMerchant/`: 금발 크롭컷 남성, 상인.
- `CombatMedic/`: 갈색 단발 여성, 의무병.
- `FacilitiesEngineer/`: 긴 흑발·둥근테 안경 여성, 엔지니어.
- `FitnessTrainer/`: 적갈색 포니테일 여성, 트레이너.

각 폴더는 `character.mesh`, 몸체 팔레트 `character.png`, 의상 팔레트 `equipment.png`, 가림 설정 `surface.coverage`를 사용한다. 네 파일 모두 MSBuild 런타임 복사 목록에 포함한다. 공통 `humanoid.rig`는 `TKRIG01` 형식으로 현재 Mixamo 대기 모션의 뼈대 행렬만 보존한다. 기존 캐릭터 외형이 포함된 공통 FBX는 삭제했다.

`TKCHAR08`은 little endian이다. 헤더 8바이트와 관절·정점·인덱스 수(`3 × uint32`) 뒤에 관절마다 이름 길이·ASCII 이름·바인드 위치(`3 × float32`, cm)·부모 관절 인덱스(`int32`, 루트 -1)를 기록한다. 부모는 앞서 기록한 관절이어야 한다. 정점은 `<8f4I4fI` 68바이트(위치, 법선, UV, 관절 4개, 정규화 가중치 4개, garment), 끝에는 `uint32` 삼각형 인덱스를 기록한다. 기존 모션 뼈대에 없는 `Hair.*` 관절은 Head 또는 앞선 Hair 관절 아래에만 추가한다.

2026-12-02 의상 연결: 착용 마스크에 따라 표시하는 상의(1)·긴바지(2)·속옷 상의(3)·속옷 하의/트렁크(4)·조끼(6)·헬멧(7)·군화(8)·핫팬츠(10)를 플레이어블 4종에 추가했다. 추가 요청에 따라 여성 3명의 가슴 앞부분 정점 깊이만 부드럽게 눌러 뾰족한 끝을 줄이고 같은 표면에 의상을 맞췄다. 각 162개 정점의 앞뒤 위치와 연결 면의 법선만 수정하며 얼굴·머리·나머지 위치·관절·가중치·기존 팔레트는 보존한다. 배낭은 기존 뼈대 추종 절차적 메시를 사용하며 중복 삽입하지 않는다. 상인은 남색 평상복 상의·갈색 바지·검은 신발만 제작하며 조끼·헬멧 메시를 넣지 않는다.

`surface.coverage`의 `TKSHELL1`은 남성 속옷 여부, 신발 윗선·긴바지 밑단 높이(cm), Head/Neck/LeftUpLeg/RightUpLeg 관절 번호와 첫 헤어 관절 번호를 기록한다. 몸체를 변형하는 설정이 아니라 의상 아래의 피부를 가리는 설정이다. 여성 속옷 상의는 가슴 전체를 덮고 가려진 피부를 숨겨 윤곽이 이중으로 나타나지 않도록 한다. 머리·목·헤어에는 이 피부 가림을 적용하지 않는다. 셔츠 아래 속옷 상의, 바지 아래 속옷 하의도 중복 표시하지 않는다.

몸체 원본은 `characters.blend`, 별도 의상 편집본은 `wardrobe.blend`다. `runtime-manifest.json`은 의상 추가 전 승인 몸체, `wardrobe-manifest.json`은 현재 몸체+의상 파일 해시와 부위별 수량을 기록한다. 기존 exporter를 다시 실행한 뒤에는 `Tools/Characters/link_six_head_wardrobe.py`로 의상 연결을 다시 적용한다.

2026-12-03: 여성 garment 4를 앞 삼각 패널·얇은 허리끈·뒤쪽 좁은 끈의 티팬티로 수정했다. 별도 `thong-wardrobe.blend`와 `thong-manifest.json`을 SixHead 폴더에 보존한다. 다른 부위의 정점 바이트와 관절은 유지하며 남성 트렁크는 변경하지 않았다. 여성 하의의 열린 부분은 피부를 가리지 않는다. 현행 인벤토리 속옷 이미지는 실제 메시·팔레트 직접 렌더다. [구현 및 남은 확인](../../../docs/IMPLEMENTED.md#thong-mesh-icons-20261203)을 따른다.

게임용 메시 재읽기와 오프라인 대기 모션 스키닝, Debug/Release 빌드와 숨긴 OpenGL 진단을 수행했다. 최신 검사 범위는 [검증 기록](../../../docs/IMPLEMENTED.md#wardrobe-service-sights-20261202)을 따른다. 실제 레이드 전체 플레이·모든 지형 접촉·사용자 외형 승인은 별도다.
