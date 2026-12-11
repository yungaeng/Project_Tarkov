#pragma once
// 대화 진행 상태기계. UI(ImGui)와 분리되어 있어 Update에서 입력(Advance/Choose)만 적용하면 됩니다.
#include "DialogueScript.h"

#include <cstdint>
#include <functional>
#include <string>
#include <vector>
#include <set>

namespace Dialogue {

// 대화가 끝난 뒤 호스트가 이어서 실행해야 하는 동작
enum class FollowUp { None, Quest, Invite, Switch, Ending };

struct Result {
    bool completed=false;
    bool replay=false;
    int affinityDelta=0;
    std::vector<Effect> effects;
    std::vector<std::string> setFlags,eventIds;
    FollowUp followUp=FollowUp::None;
};

class Session {
public:
    Session()=default;
    Session(const Session&)=delete;
    Session& operator=(const Session&)=delete;
    Session(Session&&)=delete;
    Session& operator=(Session&&)=delete;
    // entryGroup 예: "entry" → entry_first, entry_h, entry_c ... 중 조건에 맞는 첫 노드
    bool Start(const Script& script, Context context, const std::string& entryGroup, bool replay = false);
    void Stop();

    bool Active() const { return state != State::Idle; }
    bool WaitingForGift() const { return state == State::WaitingGift; }

    // ---- 그리기용 읽기 전용 정보 ----
    const Node* Current() const { return current; }
    const std::string& Face() const;
    std::string PageText() const;
    bool OnLastPage() const;
    std::vector<int> VisibleChoices() const;            // Node::choices 인덱스
    std::uint64_t PageToken() const { return token; }   // 페이지가 바뀔 때마다 증가(타자 효과 초기화용)
    const Context& Ctx() const { return context; }
    const std::string& DisplayName() const;

    // ---- 입력(Update에서 호출) ----
    void Advance();
    void Choose(int choiceIndex);
    // itemKey가 비어 있으면 취소. itemName은 {item} 치환에 사용됩니다.
    void GiftChosen(const std::string& itemKey, const std::string& itemName);

    Result TakeResult();
    const std::string& LastError() const { return error; }

private:
    enum class State { Idle, Showing, WaitingGift };

    void GoTo(const std::string& target);
    void Enter(const Node* node);
    void ApplyEffects(const Node& node);
    void Finish(FollowUp followUp=FollowUp::None);

    const Script* script = nullptr;
    Context context;
    Result result;
    std::set<std::string> stagedFlags,usedDaily;
    State state = State::Idle;
    const Node* current = nullptr;
    const Node* beforeGift = nullptr;
    std::size_t page = 0;
    std::uint64_t token = 0;
    int hops = 0;
    std::string faceKey;
    std::string error;
    bool replayMode=false;
};

} // namespace Dialogue
