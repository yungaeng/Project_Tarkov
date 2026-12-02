Project_Tarkov — 2026-12-03 검증 준비본

현재 Release 실행 파일과 최신 자원을 묶은 내부 검증용 패키지입니다.
최종 배포 승인본이 아닙니다. 이번 후보의 빌드/자동 검사 근거가 있으면
validation-evidence.json에 동봉하며 사용자 화면의 수락과 구분합니다.
외부 업로드/공개 배포 승인을 뜻하지 않습니다.

실행 준비
1. 쓰기 가능한 사용자 폴더에 ZIP 전체를 풉니다. EXE만 옮기지 않습니다.
2. Windows x64와 그래픽 드라이버, 필요한 Microsoft Visual C++ x64 런타임을
   준비합니다. 요구 DLL 이름은 package-manifest.json 및 검증 보고서에 기록합니다.
   Windows/VC++ 시스템 DLL이나 Debug 런타임을 임의 복사하지 않습니다.
3. Project_Tarkov.exe를 실행합니다. 해당 후보의 직접 플레이 수락을 기록합니다.
4. README와 PLAYTEST_CHECKLIST의 순서로 시작·저장·재시작·레이드를 확인합니다.
한글 UI는 Windows에 설치된 맑은 고딕 또는 굴림을 사용합니다. 해당 폰트가
없으면 현재 게임은 시작 오류를 표시합니다. 폰트 파일은 패키지에 넣지 않습니다.

파일 구성
- Project_Tarkov.exe 및 필요한 Release 라이브러리 DLL
- Assets/: 매니페스트에 지정한 런타임 자원만 포함
- Open_Source_Licenses.txt 및 Licenses/Software/: 설치 패키지의 원문 고지
- package-manifest.json: 파일별 SHA-256 및 미승인 상태
- 제작 원본/Blender, 사용자 Saves, Debug 런타임, PDB는 포함하지 않음

저장과 자원 경로
저장소 밖에서 실행하면 EXE 옆 Assets를 읽고 EXE 옆 Saves에 저장합니다.
저장소 안에서는 저장소 Assets 및 기존 프로필 탐색 경로를 사용할 수 있으므로,
독립 실행 검증은 반드시 저장소 밖에서 해야 합니다.
게임 파일을 교체하기 전 기존 Saves를 별도 백업하고 지우거나 덮어쓰지 않습니다.

격리 검증을 위한 PowerShell 예시(사용자 선택 후 직접 실행)
$env:TARKOV_ASSET_ROOT = (Resolve-Path .\Assets).Path
$env:TARKOV_SAVE_ROOT = Join-Path (Get-Location) 'ValidationSaves'
$env:TARKOV_FRAME_METRICS = Join-Path (Get-Location) 'frames.csv'
Start-Process -FilePath .\Project_Tarkov.exe -Wait
Remove-Item Env:TARKOV_ASSET_ROOT,Env:TARKOV_SAVE_ROOT,Env:TARKOV_FRAME_METRICS
위 환경 변수는 이 PowerShell과 그 자식 프로세스에만 적용합니다.
기존 사용자 Saves를 검증 경로로 지정하지 않습니다.

기본 조작
W/A/S/D 이동, Shift 달리기, Ctrl 웅크리기, Space 점프, Z 포복,
Tab 인벤토리, F 상호작용, V 1/3인칭, 1/2/3 무기 선택,
좌클릭 사격, 우클릭 조준, R 재장전, B 사격 모드, F11 전체 화면.
Q는 종료입니다. T는 개발용 탈출구 이동이며 정상 이동 검증에 쓰지 않습니다.

현재 남은 수락
12/3 사용자가 보고한 문제는 씬 전환 전체화면 내려감, 포복/조끼 미착용 시
재장전, 사망 후 종료, 열린 가방 드래그앤드롭입니다. 시작 메뉴/결과 화면의
커서 표시도 요청했습니다. 수정 후보에서 이 항목을 우선 재확인합니다.
사용자는 나머지 항목은 정상이라고 확인했습니다. 이전 후보에 대한 사용자
확인을 새 후보의 자동 검사 또는 독립 PC/출시 승인으로 바꾸지 않습니다.

고지와 출처
제3자 라이선스 원문은 축약하지 않고 동봉합니다. 소프트웨어 고지와 에셋
출처 기록을 포함하는 것만으로 전체 권리 확인이나 출시 승인이 완료되지는 않습니다.
남아 있는 제작/취득 증빙의 빈틈은 저장소 docs/licenses/README.md를 따릅니다.

재현 가능한 개발 환경
저장소에서 Tools/SetupWorkspace.ps1 -Build -Configuration Release를 사용합니다.
필요 도구와 vcpkg baseline은 저장소 README를 따릅니다.
기존 MSPDB140.DLL 환경 오류 우회는 .build/qa/no-link-pdb.targets로 링크 PDB
생성만 끄던 로컬 기록이며 이 ZIP이 그 설정으로 새 빌드됐다는 의미가 아닙니다.
