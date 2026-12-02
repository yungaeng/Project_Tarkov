# 확정 6등신 캐릭터 원본

2026-12-03 후속 수정: 여성 3종 하의의 현재 편집본은 `thong-wardrobe.blend`다. `wardrobe.blend`와 `characters.blend`는 보존했다. 앞 삼각 패널·얇은 허리끈·뒤 좁은 끈을 실제 기하로 만들었으며 `thong-manifest.json`에 다른 정점 바이트/관절 보존과 전후 해시를 기록한다. `thong-comparison-front/rear/left/right.png`는 같은 자세의 전후 비교다. 앞쪽 화면의 각 쌍은 이전/수정본, 뒤쪽에서는 시선 방향 때문에 좌우가 반대다. 아이콘은 `Assets/ArtSource/UI/UnderwearMeshIcons20261203/`의 실제 런타임 메시 렌더를 사용한다. 변경 후 게임 실행·연속 모션 검증은 별도다.

2026-12-01 사용자 확정 외형. 블렌더에서 직접 만든 각진 로우폴리 마네킹이며 의상 없는 기본 몸체, 점·선 얼굴을 사용한다. 얼굴·몸체·머리·안경에 이전 PMX/VRM/Meshy 모델이나 참고 시트 텍스처를 사용하지 않는다.

- 한국 생존자: `Male.Rig`, 짙은 크롭컷 남성.
- 보급 상인: `Male_Blond.Rig`, 금발 크롭컷 남성.
- 의무병: `Female_Bob.Rig`, 갈색 단발 여성, 헤어 본 4개.
- 설비 엔지니어: `Female_Long.Rig`, 긴 흑발 여성, 둥근테 안경, 헤어 본 19개.
- 트레이너: `Female_Pony.Rig`, 적갈색 포니테일 여성, 헤어 본 8개.

`characters.blend`가 유지·편집할 원본이다. 몸체 키 1.8m와 머리 높이 0.3m로 6등신이며 머리카락을 포함한 최대 높이는 약 1.82m다. 각 캐릭터는 독립된 몸체 리그를 사용한다. 여성 헤어는 FK 본 체인이며 물리 시뮬레이션은 구현하지 않았다. 남성 헤어와 엔지니어 안경은 머리 본을 따른다.

`characters-preview.png`는 확정 외형, `glasses-preview.png`는 안경 확대, `runtime-idle-preview.png`는 **실제 게임용 메시·팔레트 파일을 다시 읽고 기존 대기 모션을 오프라인으로 적용한 이미지**다. 게임 실행 화면이 아니다.

## 게임용 변환

블렌더에서 `Tools/Characters/export_six_head_runtime.py`를 실행한다. 저장소의 Assimp DLL과 사용 중인 `Imported/Mixamo/idle.fbx`를 사용한다. 외부 패키지 설치나 네트워크 호출이 필요 없다. 기존 A 포즈 원본을 보존하고 게임용 팔만 T 포즈로 베이크한다. 루트 이동을 제거하고 센티미터·Y-up·+Z 전방 좌표로 변환한다. 각진 면 법선과 곡선 얼굴을 실제 삼각형으로 내보내며, 색은 sRGB 팔레트 PNG에 기록한다. 헤어 본과 안경의 가중치도 내보낸다.

출력은 `Assets/Models/Player/<역할>/character.mesh`, `character.png`와 공통 `humanoid.rig`다. 공통 리그에는 현재 Mixamo 모션에서 읽은 노드 이름·부모·로컬 행렬만 포함하며 기존 캐릭터 메시·텍스처는 포함하지 않는다. 모션/뼈대 취득 조건은 기존 `Assets/Licenses/ANIMATION_NOTICES.txt` 및 Mixamo 약관 원문을 따른다. 변환 입력 해시는 `runtime-manifest.json`에 있다.

`Tools/Characters/audit_six_head_runtime.py`는 바이너리 길이·관절·가중치·인덱스·법선을 정적으로 확인하고 대기 모션 변형을 렌더한다. `static-audit.json`은 그 결과다. C++ 컴파일·게임 실행·모든 동작의 품질 검증을 대신하지 않는다.

이전 캐릭터 자료는 사용자 요청으로 삭제했다. `cleanup-manifest.json`에 실제 삭제 파일·크기를 기록했다. 사용 중인 모션과 세이브는 삭제하지 않았다. 재내보내기 뒤에는 구형 캐릭터의 appearance/wardrobe/equipment 자료를 되살리지 않는다.

## 현재 의상 연결 · 2026-12-02

`Tools/Characters/link_six_head_wardrobe.py`를 Blender 백그라운드에서 실행하면 기존 인벤토리 의상을 몸체에 맞춰 붙인다. 추가 요청한 여성 가슴의 뾰족한 끝은 3명 각각 앞쪽 몸통 정점 162개의 Z 깊이만 부드럽게 줄여 수정한다. 연결 면 법선을 다시 구하고 얼굴·헤어·나머지 위치·관절·가중치는 보존한다. `characters.blend`는 승인 원본으로 보존하며 덮어쓰지 않는다. 현재 가슴 수정과 의상은 별도 `wardrobe.blend`에 실제 출력 표면·관절별 가중치로 저장한다. `wardrobe-front/rear/left/right.png`는 그 표면의 오프라인 검토 이미지다. 상인은 군복·조끼·헬멧 대신 남색 평상복·갈색 바지·검은 신발을 사용한다.

플레이어블 4종은 상의·긴바지·속옷 상하의·조끼·헬멧·군화·핫팬츠를 착용 비트에 연결한다. 남성 하의 속옷과 여성 하의 속옷은 기존 성별 착용 규칙을 따른다. 배낭은 기존 코드 메시를 유지한다. `wardrobe-manifest.json`은 부위 수량과 전후 해시, `surface.coverage`는 의상 아래 피부의 가림 범위와 보호할 머리·헤어 관절을 기록한다. 가슴 아래까지 덮는 속옷 상의와 피부 가림을 함께 적용해 가슴 윤곽이 이중으로 보이는 겹침을 막는다.

원본 몸체를 다시 내보냈다면 의상 연결 스크립트를 이어서 실행한다. 중복 의상을 덧붙이지 않도록 승인 몸체 해시와 대조한 입력만 사용한다. 최초 입력 백업은 `.build/wardrobe-sights-20261202/before-wardrobe/`다. 여성 가슴 수정 후 이 백업이 없으면 승인 원본을 다시 내보내야 하며, 수정된 몸체를 원본으로 오인해 반복 축소하지 않는다. `wardrobe-manifest.json`에 수정 정점 번호를 기록하며 정적 감사는 그 범위 밖의 위치·관절·가중치·UV가 보존되었는지 검사한다. GPU 착용/해제·프로필 저장 확인과 모션 검증은 [현재 검증 기록](../../../../docs/IMPLEMENTED.md#wardrobe-service-sights-20261202)을 따른다.
