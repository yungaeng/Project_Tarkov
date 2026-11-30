# 확정 6등신 캐릭터 원본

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

이전 캐릭터 자료는 사용자 요청으로 삭제했다. `cleanup-manifest.json`에 실제 삭제 파일·크기를 기록했다. 사용 중인 모션과 세이브는 삭제하지 않았다. 재내보내기 뒤에는 기존 출력의 오래된 appearance/wardrobe/equipment 사이드카를 되살리지 않는다.
