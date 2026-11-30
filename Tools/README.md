# 캐릭터 제작 도구

## 다른 PC 준비

Git과 Visual Studio 2022 C++ 도구(MSVC v143·Windows SDK)가 설치된 Windows에서 저장소를 pull하고 다음 명령을 실행한다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Tools\SetupWorkspace.ps1 -Build -Run
```

필수 게임 자원은 비공개 저장소에 포함한다. 준비 스크립트가 `Assets/RuntimeAssets.json`의 파일·해시와 VS 설치를 확인하고, vcpkg가 없으면 저장소 baseline으로 준비한다. 의존성 복원·빌드·자원/DLL 복사를 연결하며 최초 복원에는 인터넷이 필요하다. `-CheckOnly`는 다운로드/빌드/실행 없이 현재 환경을 확인한다. `Tools/UpdateRuntimeAssetManifest.ps1`은 프로젝트의 실제 RuntimeAsset 복사 목록을 읽어 자원 목록을 갱신한다. 자원을 수정할 때 목록도 함께 갱신한다. Blender·Node·별도 Python은 게임 빌드에 필요하지 않다.

## 현재 캐릭터

2026-12-01 확정한 6등신 마네킹 5종의 편집 원본은 [characters.blend](../Assets/ArtSource/Characters/SixHead/characters.blend)다. 역할·출처·검증 범위는 [원본 안내](../Assets/ArtSource/Characters/SixHead/README.md), 바이너리 형식은 [게임용 안내](../Assets/Models/Player/README.md)에 있다.

- `Characters/export_six_head_runtime.py`: 블렌더에서 확정 원본을 열고 실행한다. 저장소의 Assimp DLL과 사용 중인 Mixamo idle.fbx에서 메시 없는 공통 리그를 만들고 5종을 TKCHAR08과 sRGB 팔레트로 내보낸다. 팔의 T 포즈 베이크는 내보내기에만 적용하고 원본 A 포즈를 복원한다. 헤어 본과 안경 가중치를 포함한다.
- `Characters/audit_six_head_runtime.py`: 블렌더에서 실행한다. 실제 게임용 파일의 길이·관절·가중치·법선·인덱스를 읽고 기존 대기 모션의 바인드 보정을 적용해 오프라인 미리보기와 정적 검사 JSON을 생성한다. 게임 테스트가 아니다.
- `Characters/CleanupRetiredCharacters.ps1`: 확정 원본과 새 패키지를 확인한 뒤 이전 캐릭터 삭제 후보를 나열한다. `-Apply`로 삭제와 Debug 자원 동기화를 수행한다. 작업공간 경로·링크를 확인하고 세이브·사용 모션·설치 도구를 제외한다. 최초 실제 삭제 목록은 SixHead/cleanup-manifest.json에 보존했으므로 기록을 덮어쓸 목적으로 다시 실행하지 않는다.

이전 PMX/VRM 변환·엔지니어 시안·의상 제작·캐릭터 중간 버전 도구는 미사용 자료와 함께 삭제했다. 재제작은 확정 블렌더 원본을 수정하고 현재 exporter를 사용한다. 과거 외부 드라이브 추출 경로를 입력으로 사용하지 않는다.

## 애니메이션 도구

`node Tools/Animations/audit_character_compatibility.mjs`는 외부 패키지 없이 현재 5종 TKCHAR08/공통 리그·내보내기 해시, Mixamo 51개 FBX의 몸체 관절/채널, Quaternius 사용 take·리타깃 관절, 카탈로그 보조 `.anim` 형식을 정적으로 읽는다. `.build/character-compatibility-20261201/static-assets.json`에 결과를 기록하며 모델·Blender 원본·세이브를 수정하지 않는다. Assimp 로더·C++ 빌드·게임·전체 자세/IK 품질 검증을 실행하지 않는다. 보고서 날짜는 현재 점검 기준일이며 나중에 재사용할 때 기준일과 출력 경로를 함께 갱신한다.

`Tools/Animations/`의 기존 모션 취득·목록·정적 경로 확인 도구는 유지한다. 게임 사용본은 [Imported 안내](../Assets/Animations/Characters/Imported/README.md), 출처와 조건은 `Assets/Licenses/ANIMATION_NOTICES.txt`에 있다. 이번 정리에서는 사용 모션과 취득 ZIP/FBX를 삭제하지 않았다.

`Tools/Validation/`의 기존 C++ 도구는 별도 빌드 대상이다. 초기 캐릭터 교체 단계에서는 프로젝트 방침에 따라 빌드·테스트·게임 실행 없이 에셋 정적 확인과 Blender 렌더만 수행했다. 이후 사용자가 요청한 실행 범위는 아래와 같다.

2026-12-01 후속 사용자 요청으로 `Validation/validate_six_head_weapons.cmd`를 추가·실행했다. 먼저 현재 Debug x64 게임을 빌드한 뒤 호출한다. 최신 게임 객체 파일에 진단 소스를 연결해 실제 OpenGL/캐릭터/무장 코드를 실행하고 `.build/character-compatibility-20261201/runtime/`에 CSV·PNG·결과 JSON을 기록한다. 선택 인자 0~3은 해당 캐릭터만 점검한다. 일반 파지/서서 장전·ADS는 손목 3cm, 조준선 2mm를 확인하며, 전체 장면은 지면 침범 2cm를 검사한다. 가져온 포복 장전·전환의 손 위치와 보조손을 떼는 포복 이동은 별도 시각 판단이 필요하다. 수치 실패가 있으면 종료 코드 1이다. 세이브를 로드/저장하지 않으며 메인 게임의 입력·AI·Release·전체 레이드 검증을 대신하지 않는다. 최종 실행의 판단·제약은 [실행 기록](../docs/IMPLEMENTED.md#six-head-runtime-validation)을 따른다.
