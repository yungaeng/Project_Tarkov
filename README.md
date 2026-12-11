# Project_Tarkov

2026-12-07 캐릭터 교체: 의무병은 머리카락·손가락 포함 리깅본, 트레이너는 투영 기반 제작본, 한국 생존자·상인·엔지니어는 지정한 의상 원본을 사용합니다. 최신 게임 실행은 루트 `Play.cmd`를 사용하세요. [의무병 및 검증 범위](Assets/ArtSource/Characters/ProjectedFive/MedicRigged/README.md)에 기록했습니다.

Windows / C++17 / OpenGL 3.3 기반의 싱글플레이 타르코프형 게임 프로젝트입니다.

**은신처 장비 준비 → 레이드 → 탐색·루팅·AI 전투 → 탈출 또는 사망/MIA → 결과·저장 → 재출격** 흐름을 구현하고 있습니다.

데모는 **2026년 12월 25일 조건부 배포 판정**을 목표로 합니다. [합의된 범위와 진행 방식](docs/PLANNED.md#demo-scope)을 기준으로 개발하며, 필수 품질·검증이 미달하면 배포일을 조정합니다.

## 개발 문서

현재 사양과 계획은 다음 두 문서를 기준으로 관리합니다. 문서·폴더 정리일은 2026-11-12이며, 기능과 검증 날짜는 각 문서에 구분해 기록합니다.

- [개발된 내용](docs/IMPLEMENTED.md): 현재 코드 기준 전체 기능, 조작, 수치, 구조, 에셋·도구, 빌드·저장 방법과 검증 이력.
- [개발할 내용](docs/PLANNED.md): 실제 Escape from Tarkov 자료와의 비교, 현재 한계, 상세 요구사항, 우선순위·의존성·완료 기준과 조사 출처.

구조와 편집 방법은 [프로젝트 구조](docs/ARCHITECTURE.md), [맵 데이터](Assets/Maps/README.md), [제작 도구](Tools/README.md)에 정리했습니다. [과거 변경 이력](docs/IMPLEMENTED.md#change-history)은 현재 사양과 구분해 보존합니다. 구현 여부와 실행 검증 여부도 구분합니다.

판매 준비는 [수익화 비교 및 실행 계획](docs/monetization-plan-2026-12-02.md)에 정리했습니다. DLsite 유사 작품의 공개 판매 자료, Patreon 월 후원과 단품 판매의 수익 비교, 상품·후원 혜택 제안과 단계별 검증 계획을 포함합니다. 가격·혜택은 검토안입니다.

## 라이선스

- [라이선스 및 상업 배포 준비](docs/licenses/README.md): 캐릭터·모션 교체 계획과 UI 아이콘 수정 대상, 미완료 항목.
- [내부 검증 준비본 안내](docs/distribution/VALIDATION_README.txt)와 [플레이 확인 순서](docs/distribution/PLAYTEST_CHECKLIST.md): 실행·저장·런타임 및 아직 실행하지 않은 통합 수락 절차.
- [제3자 라이선스 원문](Open_Source_Licenses.txt): 사용 라이브러리의 고지와 배포 조건.

## 빠른 시작

1. Windows에 Git과 Visual Studio 2022 C++ 데스크톱 개발 도구(MSVC v143·Windows SDK)를 설치합니다.
2. 이 비공개 개발 저장소를 clone/pull합니다. 실행용 모션 51개, 캐릭터 5종과 나머지 게임 자원이 포함되므로 별도 모델·모션 다운로드는 필요 없습니다.
3. 저장소 루트에서 아래 명령을 실행합니다. vcpkg가 없으면 고정 baseline으로 준비하고 의존성 복원·Release x64 빌드·자원/DLL 복사 후 게임을 시작합니다. 최초 의존성 복원에는 인터넷이 필요합니다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Tools\SetupWorkspace.ps1 -Build -Run
```

실행 파일은 기본적으로 `Project_Tarkov/x64/Release/Project_Tarkov.exe` 하나를 사용하며 루트 `Play.cmd`로 실행합니다. 다운로드·빌드 없이 자원 해시와 개발 도구만 확인하려면 `-CheckOnly`, 별도 디버깅이 필요하면 `-Configuration Debug`를 사용합니다. Blender와 Python/Node는 게임 빌드·실행에 필요하지 않습니다. 완전한 오프라인 최초 빌드를 의미하지 않습니다.

자세한 환경·실행·저장 경로·문제 해결은 [개발된 내용의 빌드와 실행](docs/IMPLEMENTED.md#2-빌드와-실행)을 참고하세요. 캐릭터 제작 도구는 [Tools 사용 안내](Tools/README.md)에 정리했습니다.

## 현재 범위

- 500×720m 해안 도시, 격자 블록과 주 검문소→항만 대로 1개, 건물 113동, 스캐브 10명.
- 25분 레이드, 스폰 5곳, 시간에 따라 개방·폐쇄되는 탈출구 4곳.
- 이동·점프·웅크리기·포복, 1/3인칭, 소총 전투, 시체 수색.
- 부위 체력·수분·스태미나, 장비 착탈, 펠리컨 케이스 창고와 방별 보관함, 바닥 아이템 및 개인 장비·HP·구조 외형을 보존하는 v27 프로필 저장(이전 v24/v25/v26 호환, 가방 내부 아이템 보존).

원작의 탄도·방탄·의료·경제·퀘스트·은신처 제작 및 온라인 시스템과는 구현 범위가 다릅니다. 상세 차이와 후속 작업은 [개발할 내용](docs/PLANNED.md)에 정리했습니다.

현재 소스는 `Project_Tarkov/src/`, 런타임 자원은 `Assets/`, 제작 도구는 `Tools/`에 있습니다. 현행 모션 취득 원본과 기타 보관 자원은 Assets/_Archive/에 두며 게임 복사 대상에서 제외합니다. 이전 캐릭터 자료는 사용자 요청으로 삭제했고 확정 원본은 [SixHead](Assets/ArtSource/Characters/SixHead/README.md)에 통합했습니다. 외부 모션의 사용 목록은 [게임용 모션 안내](Assets/Animations/Characters/Imported/README.md), 게임에 동봉하는 출처·이용 조건은 [애니메이션 고지](Assets/Licenses/ANIMATION_NOTICES.txt)에 있습니다. [폴더 관계도](docs/ARCHITECTURE.md#파일폴더-관계도)와 [정리 기록](docs/IMPLEMENTED.md#cleanup-history)을 참고하세요.

현재 캐릭터는 확정한 6등신 로우폴리 마네킹 5종입니다. 편집 원본은 Assets/ArtSource/Characters/SixHead/characters.blend, 의상 연결본은 같은 폴더의 wardrobe.blend, 게임용 파일은 역할별 Assets/Models/Player/ 폴더에 있습니다. 4종 의상·상인 평상복과 K2/K5 수정, Debug/Release 빌드 및 488개 캡처의 수치 검사가 반영됐습니다. 정상 레이드·입력 반응·전체 외형 수락은 남아 있으며 [현재 확인 결과](docs/IMPLEMENTED.md#plan-game-review-20261203)와 [남은 작업](docs/spec-demo-2026-12-25.md#remaining-work-20261202)을 기준으로 진행합니다.

2026-12-06 트레이너는 현재 제작 중인 투영 기반 캐릭터에 리깅을 적용해 교체했습니다. 이 캐릭터의 현행 원본은 [TrainerRigged](Assets/ArtSource/Characters/ProjectedFive/TrainerRigged/README.md)에 있으며 기존 모션 4개 표본을 오프라인 확인했습니다. 머리 제작과 인게임 실행 검증은 완료 범위에 포함하지 않습니다.


[![Architecture diagram of yungaeng/project_tarkov](https://gitdiagram.com/yungaeng/project_tarkov/diagram.png)](https://gitdiagram.com/yungaeng/project_tarkov?utm_source=readme&utm_medium=picture)