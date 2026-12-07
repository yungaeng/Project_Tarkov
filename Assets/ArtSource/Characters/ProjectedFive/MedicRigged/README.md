# 의무병 리깅 및 런타임 교체 · 2026-12-07

정수리 후속 수정본은 `medic-crown-fixed.blend`다. 겹친 얇은 내부 면과 뒤집힌 표면이 검은 구멍처럼 보이던 상부(높이 1.685m 이상)만 기존 단발 단면을 따라 닫힌 로우폴리 표면으로 정리했다. 그 아래 앞머리·옆/뒤 머리의 기존 정점 위치와 머리·몸·속옷·장비·관절은 보존했다. `repair_medic_crown.py`는 보존된 `medic-underwear-fixed.blend`를 입력으로 사용하는 국소 수정 도구다. 머리 전체를 새로 생성하거나 얼굴·몸을 바꾸지 않는다. 게임의 상부 6개 시점과 Blender 4방향/상부 렌더로 비교했으며 열린 경계와 비다양체 모서리는 0이다. 상세 기록은 `.build/hideout-camera-crown-20261207/`에 있다.

속옷/어깨 후속 수정본은 `medic-underwear-fixed.blend`다. 몸·머리·헤어·관절 및 다른 의상의 런타임 정점 기록을 보존하고 브라(tag 3)와 티팬티(tag 4)만 실제 게임 몸 삼각형에 맞춰 재단했다. 브라는 소매 없는 곡선 목선·어깨끈·레이서백, 하의는 이어진 허리끈·앞 패널·뒤쪽 좁은 끈이다. 두 의상에 2mm 두께와 테두리를 만들었다. `repair_medic_underwear.py`로 재생성하며 표본 이동/웅크리기와 4방향 게임 깊이 버퍼 검사에서 삭제된 신체 픽셀은 0이다. 상세 결과는 `.build/medic-underwear-20261207/`에 있다.

이 패키지의 `surface.coverage`는 `TKSHELL2`이며 기존 필드 뒤 마지막 0은 브라 착용 시 직사각형 높이 범위로 피부를 숨기지 않는다는 뜻이다. 노출된 어깨/상완/암홀의 피부를 보존하며 다른 캐릭터의 `TKSHELL1` 동작은 유지한다. 기존 버전 게임을 종료하고 최신 Debug/Release로 다시 실행해야 새 설정을 읽는다.

`medic-rigged.blend`는 사용자가 수정한 `04_Medic_Hair/medic-final-for-rigging.blend`에서 만든 게임용 복사본이다. 원본 A 포즈, 네 방향 틀, 수작업 머리카락 정점은 보존했다. `CombatMedic.Body`, `CombatMedic.Head`, `CombatMedic.Hair`는 독립 부품이고 같은 `CombatMedic.Rig`를 따른다. 원본 세 부품의 정점은 합계 5,035개다.

손가락 10개의 개별 관절 체인과 머리카락 양쪽 2개씩의 FK 본에 가중치를 적용했다. 정점당 최대 네 가중치를 정규화하며 공통 `humanoid.rig`와 기존 모션은 변경하지 않았다. 물리 기반 헤어 시뮬레이션을 추가한 것은 아니다. 게임용 복사본의 팔만 T 포즈로 베이크했다.

`Tools/Characters/rig_projected_medic.py`가 리깅·TKCHAR08 내보내기를, `fit_projected_medic_outfit.py`가 기존 의상 범주에 새 몸 표면과 가중치를 맞춘다. `preview_projected_medic_rig.py`는 기존 FBX 대기·걷기·달리기·웅크리기 표본을 적용한다. Blender/런타임 몸 정점 오차는 각 표본에서 최대 0.003mm 미만이다. 완성 리깅본을 입력으로 exporter를 재실행하지 않는다.

설치 대상은 `Assets/Models/Player/CombatMedic/`이다. 원래 런타임 패키지는 `PreviousRuntime/`에 보존했다. `runtime-manifest.json`은 최종 해시와 오프라인 표본, `../RuntimeReplacement/verification.json`은 실제 게임 코드로 수행한 검사 범위를 기록한다.

최신 Release/Debug 빌드, 생산 렌더러의 5종·40개 시점, 의무병/트레이너의 무기·자세 각 48개 표본, 4종 의상 착탈/레이어 억제/격리 프로필 검사를 수행했다. 사용자의 실제 세이브를 수정하지 않았다. 실제 레이드 전체 플레이와 모든 연속 모션·지형에서의 사용자 외형 수락은 별도다. 머리·머리카락의 색은 기존 제작용 클레이 색을 유지한다.
