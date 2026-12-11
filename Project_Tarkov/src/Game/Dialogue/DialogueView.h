#pragma once
// 비주얼 노벨 화면(ImGui). 상단 3/5 = 캐릭터 이미지, 하단 2/5 = 대사와 선택 버튼.
// Draw()는 상태를 바꾸지 않고 입력(ViewInput)만 돌려줍니다. 호스트가 다음 Update 맨 앞에서 Session에 적용하세요.
#include "DialogueSession.h"

#include <cstdint>
#include <functional>
#include <string>
#include <vector>

namespace Dialogue {

struct Portrait {
    unsigned int texture = 0;   // OpenGL 텍스처 id (0 이면 이미지 없음)
    int width = 0, height = 0;  // 원본 픽셀 크기(비율 유지에 사용)
};
// face 이름(neutral, smile ...)을 현재 대화 캐릭터의 텍스처로 바꿔 주는 함수. 호스트가 Texture 로 구현합니다.
using PortraitProvider = std::function<Portrait(const std::string& face)>;

struct ViewInput {
    bool advance = false;   // 다음 페이지 / 다음 노드
    int choice = -1;        // Node::choices 인덱스 (선택 안 함 = -1)
};

struct GiftOption {
    std::string key;        // 스크립트의 likes/dislikes 키 (예: "Food")
    std::string label;      // 화면에 보일 이름
    int count = 0;
};
struct GiftInput {
    bool chosen = false;
    bool cancelled = false;
    int index = -1;
};

class View {
public:
    ViewInput Draw(const Session& session, const PortraitProvider& portraits, float deltaTime,
        const std::function<void(float,float)>& modelPortrait = {});
    GiftInput DrawGiftPicker(const std::string& title, const std::vector<GiftOption>& options);

    float charsPerSecond = 40.f;   // 타자 효과 속도 (0 이면 즉시 표시)
    float fontScale = 1.25f;

private:
    std::uint64_t lastToken = ~std::uint64_t(0);
    float revealed = 0.f;
};

} // namespace Dialogue
