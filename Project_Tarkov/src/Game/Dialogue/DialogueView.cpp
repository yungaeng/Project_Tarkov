#include "DialogueView.h"

#include <imgui.h>

#include <algorithm>
#include <cstdio>

namespace Dialogue {
namespace {

// UTF-8 코드포인트 단위로 앞에서 count 개까지의 끝 포인터를 구합니다(한글이 깨지지 않게).
const char* Utf8End(const char* begin, const char* end, std::size_t count)
{
    const char* p = begin;
    while (p < end && count > 0) {
        const unsigned char c = static_cast<unsigned char>(*p);
        p += c < 0x80 ? 1 : (c >> 5) == 0x6 ? 2 : (c >> 4) == 0xE ? 3 : (c >> 3) == 0x1E ? 4 : 1;
        --count;
    }
    return std::min(p, end);
}

std::size_t Utf8Length(const std::string& s)
{
    std::size_t n = 0;
    for (unsigned char c : s) if ((c & 0xC0) != 0x80) ++n;
    return n;
}

} // namespace

ViewInput View::Draw(const Session& session, const PortraitProvider& portraits, float dt,
    const std::function<void(float,float)>& modelPortrait)
{
    ViewInput input;
    if (!session.Active() || !session.Current()) return input;

    const ImVec2 screen = ImGui::GetIO().DisplaySize;
    const float topHeight = screen.y * 0.6f;               // 3/5
    const float bottomHeight = screen.y - topHeight;       // 2/5

    // 배경을 살짝 어둡게
    ImGui::GetBackgroundDrawList()->AddRectFilled({0.f, 0.f}, screen, IM_COL32(0, 0, 0, 90));

    // ---------------- 상단 3/5: 캐릭터 이미지 ----------------
    const Portrait portrait = portraits ? portraits(session.Face()) : Portrait{};
    ImGui::SetNextWindowPos({0.f, 0.f}, ImGuiCond_Always);
    ImGui::SetNextWindowSize({screen.x, topHeight}, ImGuiCond_Always);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, {0.f, 0.f});
    ImGui::PushStyleVar(ImGuiStyleVar_WindowBorderSize, 0.f);
    ImGui::Begin("##vn_portrait", nullptr,
                 ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoInputs | ImGuiWindowFlags_NoBackground |
                 ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoFocusOnAppearing |
                 ImGuiWindowFlags_NoBringToFrontOnFocus);
    if (portrait.texture != 0 && portrait.width > 0 && portrait.height > 0) {
        // 영역 안에 비율을 유지해 맞추고, 가로 중앙 / 아래쪽 정렬
        const float scale = std::min(screen.x / portrait.width, topHeight / portrait.height);
        const ImVec2 size(portrait.width * scale, portrait.height * scale);
        const ImVec2 p0((screen.x - size.x) * 0.5f, topHeight - size.y);
        ImGui::GetWindowDrawList()->AddImage(static_cast<ImTextureID>(static_cast<intptr_t>(portrait.texture)),
                                             p0, {p0.x + size.x, p0.y + size.y}, {0.f, 0.f}, {1.f, 1.f});
    } else if(modelPortrait) modelPortrait(screen.x,topHeight);
    ImGui::End();
    ImGui::PopStyleVar(2);

    // ---------------- 하단 2/5: 대사 + 선택지 ----------------
    if (session.PageToken() != lastToken) { lastToken = session.PageToken(); revealed = 0.f; }
    const std::string text = session.PageText();
    const std::size_t total = Utf8Length(text);
    if (charsPerSecond <= 0.f) revealed = static_cast<float>(total);
    else revealed = std::min(static_cast<float>(total), revealed + std::max(0.f, dt) * charsPerSecond);
    const bool fullyShown = revealed >= static_cast<float>(total);

    ImGui::SetNextWindowPos({0.f, topHeight}, ImGuiCond_Always);
    ImGui::SetNextWindowSize({screen.x, bottomHeight}, ImGuiCond_Always);
    ImGui::SetNextWindowBgAlpha(0.88f);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, {screen.x * 0.06f, 18.f});
    ImGui::PushStyleVar(ImGuiStyleVar_WindowRounding, 0.f);
    ImGui::PushStyleColor(ImGuiCol_WindowBg, ImVec4(.04f,.05f,.045f,.94f));
    ImGui::PushStyleColor(ImGuiCol_Button, ImVec4(.17f,.18f,.15f,.9f));
    ImGui::PushStyleColor(ImGuiCol_ButtonHovered, ImVec4(.30f,.31f,.23f,1.f));
    ImGui::PushStyleColor(ImGuiCol_ButtonActive, ImVec4(.36f,.37f,.27f,1.f));
    ImGui::Begin("##vn_text", nullptr,
                 ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoMove | ImGuiWindowFlags_NoSavedSettings |
                 ImGuiWindowFlags_NoCollapse | ImGuiWindowFlags_NoNav);
    ImGui::SetWindowFontScale(fontScale);

    if (!session.DisplayName().empty())
        ImGui::TextColored({.84f,.77f,.50f,1.f}, "%s", session.DisplayName().c_str());
    ImGui::Separator();
    ImGui::Spacing();

    ImGui::PushTextWrapPos(ImGui::GetWindowWidth() - screen.x * 0.06f);
    const char* begin = text.c_str();
    ImGui::TextUnformatted(begin, Utf8End(begin, begin + text.size(), static_cast<std::size_t>(revealed)));
    ImGui::PopTextWrapPos();

    const auto visible = session.VisibleChoices();
    if (fullyShown && !visible.empty()) {
        ImGui::Spacing();
        const float buttonWidth = std::min(screen.x * 0.5f, 520.f);
        int number = 1;
        for (int index : visible) {
            char label[256];
            std::snprintf(label, sizeof(label), "%d. %s##choice%d", number, session.Current()->choices[index].label.c_str(), index);
            if (ImGui::Button(label, {buttonWidth, 0.f})) input.choice = index;
            if (number <= 9 && ImGui::IsKeyPressed(static_cast<ImGuiKey>(ImGuiKey_1 + number - 1), false)) input.choice = index;
            ++number;
        }
    } else if (fullyShown) {
        ImGui::SetCursorPosY(ImGui::GetWindowHeight() - ImGui::GetTextLineHeightWithSpacing() * 1.6f);
        ImGui::TextDisabled(">> 클릭 또는 Space");
    }

    // 클릭/Space/Enter: 글자가 아직 나오는 중이면 전부 표시, 다 나왔으면 다음으로 (선택지가 있으면 선택해야 진행)
    const bool pressed = (ImGui::IsWindowHovered(ImGuiHoveredFlags_RootAndChildWindows) && ImGui::IsMouseClicked(0)) ||
                         ImGui::IsKeyPressed(ImGuiKey_Space, false) || ImGui::IsKeyPressed(ImGuiKey_Enter, false) ||
                         ImGui::IsKeyPressed(ImGuiKey_KeypadEnter, false);
    if (pressed && input.choice < 0) {
        if (!fullyShown) revealed = static_cast<float>(total);
        else if (visible.empty()) input.advance = true;
    }
    ImGui::End();
    ImGui::PopStyleColor(4);
    ImGui::PopStyleVar(2);
    return input;
}

GiftInput View::DrawGiftPicker(const std::string& title, const std::vector<GiftOption>& options)
{
    GiftInput result;
    const ImVec2 screen = ImGui::GetIO().DisplaySize;
    ImGui::SetNextWindowPos({screen.x * 0.5f, screen.y * 0.38f}, ImGuiCond_Always, {0.5f, 0.5f});
    ImGui::SetNextWindowSize({std::min(screen.x * 0.5f, 460.f), 0.f}, ImGuiCond_Always);
    ImGui::Begin(title.c_str(), nullptr, ImGuiWindowFlags_NoCollapse | ImGuiWindowFlags_NoMove | ImGuiWindowFlags_NoResize |
                                         ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings);
    if (options.empty()) ImGui::TextWrapped("건넬 수 있는 물건이 없습니다.");
    for (int i = 0; i < static_cast<int>(options.size()); ++i) {
        char label[256];
        std::snprintf(label, sizeof(label), "%s  x%d##gift%d", options[i].label.c_str(), options[i].count, i);
        if (ImGui::Button(label, {-1.f, 0.f})) { result.chosen = true; result.index = i; }
    }
    ImGui::Spacing();
    if (ImGui::Button("취소##giftcancel", {-1.f, 0.f}) || ImGui::IsKeyPressed(ImGuiKey_Escape, false)) result.cancelled = true;
    ImGui::End();
    return result;
}

} // namespace Dialogue
