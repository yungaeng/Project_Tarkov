# TRELLIS.2 나무 교체 후보 · 2026-12-03

**상업용 채택 미완료. 현재 게임용 나무는 교체하지 않았다.**

사용자는 캐릭터와 같은 로우폴리 스타일의 나무 교체를 요청했고, 소나무·활엽수 기준 이미지를 모두 승인했다. 최종 목표는 상업 이용 가능한 프로젝트 에셋이다. 아래 CUDA 포트 생성본은 그 조건을 충족했다고 확인된 결과물이 아니다.

## 생성과 파일

- `References20261203/`: OpenAI image_gen으로 제작한 승인 기준 이미지 2개와 SHA-256 기록. 소나무는 배경 잔상을 추가 제거했다.
- `Generated20261203/pine/cuda/pine-trellis2-original.glb`: 소나무 생성 원본, 95,538 삼각형.
- `Generated20261203/broadleaf/cuda/broadleaf-trellis2-original.glb`: 활엽수 생성 원본. 정확한 삼각형 수와 해시는 Prepared 보고서와 개별 생성 기록을 따른다.
- 각 `cuda/official-client.json`: 사용 Space·seed·설정·결과·해시. 이 파일 이름의 official-client는 공식 Gradio 클라이언트를 뜻하며 Microsoft 공식 Space라는 뜻이 아니다.
- `Prepared20261203/trees.blend`: 두 생성 원본과 평가용 LOD를 포함한 편집본. 원본 GLB를 덮어쓰지 않는다.
- `Prepared20261203/trees-front.png`, `trees-rear.png`: 저폴리 후보의 오프라인 렌더. 게임 캡처가 아니다.
- `Prepared20261203/preparation.json`: 원본·LOD 수량, 변환 파일 해시, 미설치 상태.
- `ProviderEvidence20261203/`: 실제 이용한 공개 Space의 README·소스·관련 라이선스와 NOTICE 사본. 링크와 파일 내용은 조사 당시 기준이다.

실제 생성 경로는 [suvadityamuk/trellis2-cuda](https://huggingface.co/spaces/suvadityamuk/trellis2-cuda)의 `/cuda_only`이며 Microsoft TRELLIS.2 모델의 C++/CUDA 이식판이다. seed 20261203, face target 100,000, texture 1024를 사용했다. 투명 PNG가 그대로 입력되며 보관한 app.py에서 BRIA 가중치 로딩을 우회하고 RGBA 마스크를 사용하는 경로를 확인했다.

Microsoft 공식 Space는 로그인 후에도 GPU 요청 시간 360초가 현재 허용 시간을 초과한다는 오류로 실행되지 않았다. 다른 공개 PyTorch Space도 실호출 시 240초 제한 오류가 있었다. 이 실패를 성공한 생성으로 기록하지 않는다.

## 상업 이용 미확정 사유

CUDA Space README는 해당 빌드에 nvdiffrast 등의 코드가 포함되어 **비상업용 빌드**라고 명시한다. 보관한 `nvdiffrast-LICENSE` 3.3은 연구·평가와 직접/간접 금전적 이득이 없는 이용으로 제한한다. 포트 자체의 Apache-2.0, TRELLIS.2 본체의 MIT와 실제 빌드 의존성 조건은 구분해야 한다.

이 소프트웨어 라이선스만으로 생성 GLB 전체가 자동으로 동일한 라이선스가 된다고 단정하지 않는다. 다만 이 실행 경로를 상업적 제작에 이용할 수 있다는 근거는 확보하지 못했으므로, 현재 생성본을 상업용으로 채택하거나 배포 승인된 자원으로 표시하지 않는다. 상업 이용 조건을 확인하기 전에 대체 Space를 실행한 것은 작업상 오류이며, 이후 실제 의존성 조건을 확인해 미채택 상태로 남겼다.

공식 Space의 PRO 결제는 GPU 이용 시간 문제만 해결할 수 있으며 상업 이용 조건 전체를 자동으로 해결하는 것은 아니다. 상업 이용 허용이 명시된 제공 경로에서 재생성하거나, 현재 실행 경로에 대한 별도 허용 근거를 확보해야 한다. [fal의 TRELLIS.2 모델 페이지](https://fal.ai/models/fal-ai/trellis-2)는 Commercial use를 표시한다. 해당 경로는 아직 실행하거나 결제하지 않았다.

## 준비 도구와 확인 범위

1. Pillow가 있는 Python으로 `Tools/Vegetation/extract_trellis2_textures.py`를 실행한다. GLB에 내장된 WebP를 Blender 4.3에서도 읽을 수 있는 PNG로 무손실 디코딩하며 원본 GLB와 픽셀 내용은 수정하지 않는다.
2. Blender 백그라운드에서 `Tools/Vegetation/prepare_trellis2_trees.py`를 실행한다. 중복 위치 정점을 결합하고 Decimate, 평면 법선, 높이 1 정규화와 밑동 기준을 적용한다. 게임 식생 셰이더와 맞도록 렌더의 금속/거칠기/법선 텍스처 연결을 해제하고 무광 diffuse로 표시한다.
3. 변환 파일은 `.build/trellis2-trees-20261203/runtime/`에만 준비한다. `Assets/Models/Vegetation/`와 RuntimeAssets 매니페스트·기존 나무·배치·충돌은 바꾸지 않는다.

생성 GLB 다운로드, 앞/뒤 Blender 렌더, 변환 시 유한 좌표·삼각형 구성 확인을 수행했다. 빌드·테스트·게임 실행 및 런타임 교체는 수행하지 않았다. 상업용 경로가 해결된 뒤 최종 원본으로 LOD와 뿌리 지지 형상을 다시 생성하고 게임에 연결해야 한다.
