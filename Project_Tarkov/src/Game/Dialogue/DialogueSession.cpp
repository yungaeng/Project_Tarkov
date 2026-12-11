#include "DialogueSession.h"

#include <algorithm>

namespace Dialogue {
namespace {
const std::string kEmpty;
constexpr int kMaxHops = 64;   // goto 순환으로 인한 무한 루프 방지
}

bool Session::Start(const Script& s, Context ctx, const std::string& entryGroup, bool replay)
{
    Stop();
    result={};result.replay=replay;stagedFlags.clear();usedDaily.clear();
    error.clear();
    script = &s;
    context = std::move(ctx);
    const auto externalFlags=context.hasFlag;
    const auto externalDaily=context.dailyAvailable;
    context.hasFlag=[this,externalFlags](const std::string& flag){return stagedFlags.count(flag)>0 || (externalFlags && externalFlags(flag));};
    context.dailyAvailable=[this,externalDaily](const std::string& key){return usedDaily.count(key)==0 && (!externalDaily || externalDaily(key));};
    replayMode=replay;
    const Node* first = s.Find(entryGroup);
    if(!first)first=s.Resolve(entryGroup, context);
    if (!first) { error = "시작 노드를 찾을 수 없습니다: " + entryGroup; script = nullptr; return false; }
    state = State::Showing;
    hops = 0;
    Enter(first);
    return true;
}

void Session::Stop()
{
    state = State::Idle;current=nullptr;beforeGift=nullptr;page=0;
    result={};stagedFlags.clear();usedDaily.clear();
}

void Session::Finish(FollowUp followUp)
{
    state=State::Idle;current=nullptr;beforeGift=nullptr;page=0;
    result.completed=true;result.replay=replayMode;
    result.followUp=replayMode?FollowUp::None:followUp;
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
    if(replayMode)return;
    for(const auto& effect:node.effects) {
        if(!effect.daily.empty() && context.dailyAvailable && !context.dailyAvailable(effect.daily))continue;
        if(effect.kind==Effect::Kind::Affinity) {
            const int before=context.affinity;
            context.affinity=static_cast<int>(std::clamp(std::int64_t(context.affinity)+effect.amount,std::int64_t(MinAffinity),std::int64_t(MaxAffinity)));
            result.affinityDelta+=context.affinity-before;
        } else if(effect.kind==Effect::Kind::SetFlag) {
            stagedFlags.insert(effect.key);result.setFlags.push_back(effect.key);
        } else if(effect.kind==Effect::Kind::UnlockEvent)result.eventIds.push_back(effect.key);
        if(!effect.daily.empty())usedDaily.insert(effect.daily);
        result.effects.push_back(effect);
    }
}

void Session::Enter(const Node* node)
{
    if (!node) { Finish(); return; }
    if (++hops > kMaxHops) { error = "goto 순환이 감지되었습니다: " + node->id; Stop(); return; }
    current = node;
    faceKey = node->cg.empty() ? node->face : "cg/" + node->cg;
    page = 0;
    ++token;
    state = State::Showing;
    ApplyEffects(*node);
    // 문구도 선택지도 없는 노드(효과만 있는 중계 노드)는 바로 다음으로 넘어갑니다.
    if (node->lines.empty() && node->choices.empty()) {
        if (!node->next.empty()) GoTo(node->next); else Finish();
    }
}

void Session::GoTo(const std::string& target)
{
    if(replayMode && IsSpecialTarget(target)){Finish();return;}
    if (target == "@end") { Finish(); return; }
    if (target == "@gift") { beforeGift = current; state = State::WaitingGift; ++token; return; }
    if (target == "@quest") { Finish(FollowUp::Quest); return; }
    if (target == "@invite") { Finish(FollowUp::Invite); return; }
    if (target == "@switch") { Finish(FollowUp::Switch); return; }
    if (target == "@ending") { Finish(FollowUp::Ending); return; }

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
    else Finish();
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

Result Session::TakeResult()
{
    if(Active())return {};
    Result finished=std::move(result);result={};
    return finished;
}

} // namespace Dialogue
