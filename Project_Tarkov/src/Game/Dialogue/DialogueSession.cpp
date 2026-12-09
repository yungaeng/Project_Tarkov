#include "DialogueSession.h"

#include <algorithm>

namespace Dialogue {
namespace {
const std::string kEmpty;
constexpr int kMaxHops = 64;   // goto 순환으로 인한 무한 루프 방지
}

bool Session::Start(const Script& s, Context ctx, const std::string& entryGroup, EffectHandler onEffect)
{
    Stop();
    followUp = FollowUp::None;
    error.clear();
    script = &s;
    context = std::move(ctx);
    handler = std::move(onEffect);
    const Node* first = s.Resolve(entryGroup, context);
    if (!first) { error = "시작 노드를 찾을 수 없습니다: " + entryGroup; script = nullptr; return false; }
    state = State::Showing;
    hops = 0;
    Enter(first);
    return true;
}

void Session::Stop()
{
    state = State::Idle;
    current = nullptr;
    beforeGift = nullptr;
    page = 0;
}

// CG 가 지정된 노드는 "cg/<이름>", 아니면 표정 이름을 돌려줍니다.
const std::string& Session::Face() const { return current ? faceKey : kEmpty; }

const std::string& Session::DisplayName() const { return script ? script->displayName : kEmpty; }

std::string Session::PageText() const
{
    if (!current || page >= current->lines.size()) return {};
    return Substitute(current->lines[page], context.vars);
}

bool Session::OnLastPage() const
{
    return current && (current->lines.empty() || page + 1 >= current->lines.size());
}

std::vector<int> Session::VisibleChoices() const
{
    std::vector<int> visible;
    if (state != State::Showing || !current || !OnLastPage()) return visible;
    for (int i = 0; i < static_cast<int>(current->choices.size()); ++i)
        if (Matches(current->choices[i].when, context)) visible.push_back(i);
    return visible;
}

void Session::ApplyEffects(const Node& node)
{
    for (const auto& effect : node.effects) {
        if (!effect.daily.empty() && context.dailyAvailable && !context.dailyAvailable(effect.daily)) continue;
        if (effect.kind == Effect::Kind::Affinity)
            context.affinity = std::clamp(context.affinity + effect.amount, MinAffinity, MaxAffinity);
        if (handler) handler(effect);   // 호스트가 하루 1회 표시와 실제 저장 상태 변경을 담당
    }
}

void Session::Enter(const Node* node)
{
    if (!node) { Stop(); return; }
    if (++hops > kMaxHops) { error = "goto 순환이 감지되었습니다: " + node->id; Stop(); return; }
    current = node;
    faceKey = node->cg.empty() ? node->face : "cg/" + node->cg;
    page = 0;
    ++token;
    state = State::Showing;
    ApplyEffects(*node);
    // 문구도 선택지도 없는 노드(효과만 있는 중계 노드)는 바로 다음으로 넘어갑니다.
    if (node->lines.empty() && node->choices.empty()) {
        if (!node->next.empty()) GoTo(node->next); else Stop();
    }
}

void Session::GoTo(const std::string& target)
{
    if (target == "@end") { Stop(); return; }
    if (target == "@gift") { beforeGift = current; state = State::WaitingGift; ++token; return; }
    if (target == "@quest") { followUp = FollowUp::Quest; Stop(); return; }
    if (target == "@invite") { followUp = FollowUp::Invite; Stop(); return; }
    if (target == "@switch") { followUp = FollowUp::Switch; Stop(); return; }
    if (target == "@ending") { followUp = FollowUp::Ending; Stop(); return; }

    if (!target.empty() && target.back() == '?') {
        const Node* resolved = script->Resolve(target.substr(0, target.size() - 1), context);
        if (!resolved) { error = "조건에 맞는 노드가 없습니다: " + target; Stop(); return; }
        Enter(resolved);
        return;
    }
    const Node* found = script->Find(target);
    if (!found) { error = "대상 노드를 찾을 수 없습니다: " + target; Stop(); return; }
    Enter(found);
}

void Session::Advance()
{
    if (state != State::Showing || !current) return;
    if (!OnLastPage()) { ++page; ++token; return; }
    if (!VisibleChoices().empty()) return;          // 선택지가 있으면 선택해야 진행
    if (!current->next.empty()) GoTo(current->next);
    else Stop();
}

void Session::Choose(int choiceIndex)
{
    if (state != State::Showing || !current) return;
    const auto visible = VisibleChoices();
    if (std::find(visible.begin(), visible.end(), choiceIndex) == visible.end()) return;
    hops = 0;   // 사용자 입력이 있었으므로 순환 카운터 초기화
    GoTo(current->choices[choiceIndex].target);
}

void Session::GiftChosen(const std::string& itemKey, const std::string& itemName)
{
    if (state != State::WaitingGift) return;
    hops = 0;
    state = State::Showing;
    if (itemKey.empty()) {
        if (script->Find("gift_cancel")) { GoTo("gift_cancel"); return; }
        current = beforeGift;
        faceKey = current ? (current->cg.empty() ? current->face : "cg/" + current->cg) : std::string{};
        // 효과를 다시 적용하지 않고 이전 노드(선택지가 보이는 마지막 페이지)로 복귀
        page = current && !current->lines.empty() ? current->lines.size() - 1 : 0;
        ++token;
        return;
    }
    context.vars["item"] = itemName;
    const char* group = "gift_mid";
    switch (script->GradeFor(itemKey)) {
    case GiftGrade::Like: group = "gift_like"; break;
    case GiftGrade::Dislike: group = "gift_bad"; break;
    case GiftGrade::Neutral: break;
    }
    GoTo(std::string(group) + "?");
}

FollowUp Session::TakeFollowUp()
{
    const FollowUp result = followUp;
    followUp = FollowUp::None;
    return result;
}

} // namespace Dialogue
