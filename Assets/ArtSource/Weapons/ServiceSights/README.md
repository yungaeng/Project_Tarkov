# K2·K5 외형과 조준 장치 · 2026-12-02

현재 게임용 OBJ를 바탕으로 조준 장치를 수정한 별도 편집본은 `service-sights.blend`다. K2는 사용자가 제공한 조준 그림·실물 사진처럼 원형 가늠자와 원형 보호울, 끝이 좁은 가늠쇠, 보호울 위 녹색 표식을 사용한다. 장전손잡이는 사용자의 요청에 따라 1인칭 화면 오른쪽(모델 -X)에 표시한다. 이는 실제 총기의 구조를 그대로 재현한다고 주장하는 변경이 아니다.

K5는 덮인 슬라이드·측면 배출구 형태, 실제로 뚫린 낮은 가늠자 홈, 가늠쇠와 작은 흰색 표식을 사용한다. 제공된 뒤쪽 사진을 참고해 슬라이드 뒤를 둥글게 하고 가늠자 위 모서리를 낮게 다듬었다. 사용자가 표시한 뒤쪽 양옆 돌출 레버/핀은 제거했다. 기존 권총 외형을 참고 형상에 맞춰 줄이고 몸체·슬라이드·탄창·효과와 파지 위치를 함께 맞췄다. 분리 탄창과 장전 애니메이션은 유지한다. 치수는 게임용 외형 근사이며 측정 도면이나 작동 내부 구조를 제작하지 않는다.

참고: [K2 운용 자료](https://vault.armsdirectory.com/wp-content/uploads/2022/02/18092818/K2OPERATION.pdf), [SNT K2/K2C1](https://www.sntdefense.com/kor/firearms), [SNT K5/DP51 제품 자료](https://www.sntmotiv.com/eng/business/catalog/defense.pdf?v=260116), [실물 K5/DP51 소개](https://www.forgottenweapons.com/legacy-of-the-k5-daewoo-dp51-through-lionheart-vulcan-9/). 웹 사진을 텍스처로 복사하지 않고 직접 만든 형상에 참고했다. 변경된 조준 장치의 정확한 실물 치수 일치를 검증한 것은 아니다.

`Tools/Weapons/update_service_sights.py`는 게임용 무기·바닥 표시·아이콘 4칸을 함께 갱신하고 실제 출력 표면을 렌더한다. 이전 OBJ 백업 `.build/wardrobe-sights-20261202/before-weapons/`가 있어야 같은 변경을 재생성할 수 있다. 백업이 없는 상태에서 수정된 권총을 다시 축소하는 작업은 거부한다. 이후 수작업 수정은 편집본을 기준으로 한다. `manifest.json`에 참고 주소·조준점·해시를 기록한다. 게임 실행 검증은 [프로젝트 기록](../../../../docs/IMPLEMENTED.md#wardrobe-service-sights-20261202)을 따른다.
