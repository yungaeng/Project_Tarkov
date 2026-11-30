# 게임 캐릭터 5종

확정 외형과 제작 원본은 [SixHead 안내](../../ArtSource/Characters/SixHead/README.md)에 있다.

- `KoreanSurvivor/`: 짙은 크롭컷 남성, PMC/생존자.
- `GoldenMerchant/`: 금발 크롭컷 남성, 상인.
- `CombatMedic/`: 갈색 단발 여성, 의무병.
- `FacilitiesEngineer/`: 긴 흑발·둥근테 안경 여성, 엔지니어.
- `FitnessTrainer/`: 적갈색 포니테일 여성, 트레이너.

각 폴더는 `character.mesh`와 `character.png`만 사용한다. 공통 `humanoid.rig`는 `TKRIG01` 형식으로 현재 Mixamo 대기 모션의 뼈대 행렬만 보존한다. 기존 캐릭터 외형이 포함된 공통 FBX는 삭제했다.

`TKCHAR08`은 little endian이다. 헤더 8바이트와 관절·정점·인덱스 수(`3 × uint32`) 뒤에 관절마다 이름 길이·ASCII 이름·바인드 위치(`3 × float32`, cm)·부모 관절 인덱스(`int32`, 루트 -1)를 기록한다. 부모는 앞서 기록한 관절이어야 한다. 정점은 `<8f4I4fI` 68바이트(위치, 법선, UV, 관절 4개, 정규화 가중치 4개, garment), 끝에는 `uint32` 삼각형 인덱스를 기록한다. 기존 모션 뼈대에 없는 `Hair.*` 관절은 Head 또는 앞선 Hair 관절 아래에만 추가한다.

현재 모델은 모두 영구 표시되는 기본 표면(garment 0)이다. 이전 전술복·속옷·군화와 appearance 셰이더 사이드카는 사용하지 않는다. 인벤토리와 장비의 수치·착용 상태는 유지하며, 새 몸체에 의류 메시를 별도로 제작한 것은 아니다. 기존 절차적 배낭과 무기는 기존 코드로 표시한다.

게임용 메시 재읽기와 오프라인 대기 모션 스키닝까지 확인했다. 빌드·게임 실행·실제 화면의 무장 IK/모든 동작 검증은 별도다.
