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

`Tools/Animations/`의 기존 모션 취득·목록·정적 경로 확인 도구는 유지한다. 게임 사용본은 [Imported 안내](../Assets/Animations/Characters/Imported/README.md), 출처와 조건은 `Assets/Licenses/ANIMATION_NOTICES.txt`에 있다. 이번 정리에서는 사용 모션과 취득 ZIP/FBX를 삭제하지 않았다.

`Tools/Validation/`의 기존 C++ 도구는 별도 빌드 대상이다. 프로젝트 방침에 따라 이번에는 빌드·테스트·게임 실행 없이 에셋 정적 확인과 Blender 렌더만 수행했다.
