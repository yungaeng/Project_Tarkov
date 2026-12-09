#pragma once
// 대화 스크립트(.dlg) 데이터 모델과 파서. ImGui/OpenGL 의존성이 없어 단독 테스트가 가능합니다.
#include <climits>
#include <filesystem>
#include <functional>
#include <map>
#include <string>
#include <vector>

namespace Dialogue {

inline constexpr int MinAffinity = -10;
inline constexpr int MaxAffinity = 10;

// 대화가 시작될 때 호스트(RaidScene)가 채워 주는 현재 상태.
struct Context {
    int affinity = 0;
    float hour = 12.f;
    // 이야기 플래그 + 호스트가 계산하는 일시 상태(예: "invited")
    std::function<bool(const std::string&)> hasFlag;
    // 오늘 아직 쓰지 않은 하루 1회 키이면 true
    std::function<bool(const std::string&)> dailyAvailable;
    // {item} 같은 문구 치환 변수
    std::map<std::string, std::string> vars;
};

struct Condition {
    enum class Kind { Affinity, Flag, NoFlag, Hour, Daily, NoDaily };
    Kind kind = Kind::Affinity;
    int low = 0, high = 0;
    std::string key;
};

struct Effect {
    enum class Kind { Affinity, SetFlag, UnlockEvent };
    Kind kind = Kind::Affinity;
    int amount = 0;
    std::string key;     // 플래그 이름 또는 이벤트 id
    std::string daily;   // 비어 있지 않으면 하루 1회만 적용
};

struct Choice {
    std::string label;
    std::string target;
    std::vector<Condition> when;
};

struct Node {
    std::string id;
    std::string face = "neutral";
    std::string cg;                   // 비어 있지 않으면 캐릭터 대신 상단 3/5에 CG 표시 (provider 에는 "cg/<이름>"으로 전달)
    std::vector<Condition> when;
    std::vector<std::string> lines;   // 한 줄 = 한 페이지
    std::vector<Effect> effects;
    std::vector<Choice> choices;
    std::string next;                 // 마지막 페이지 뒤 자동 이동 대상
    int sourceLine = 0;
};

enum class GiftGrade { Like, Neutral, Dislike };

bool Matches(const std::vector<Condition>& conditions, const Context& context);
inline bool IsSpecialTarget(const std::string& target) { return !target.empty() && target[0] == '@'; }
std::string Substitute(const std::string& text, const std::map<std::string, std::string>& vars);

class Script {
public:
    // 실패하면 error에 "줄 번호: 이유"가 들어갑니다(기존 .layout 로더처럼 엄격하게 검증).
    bool LoadFromString(const std::string& text, std::string& error);
    bool LoadFromFile(const std::filesystem::path& path, std::string& error);

    const Node* Find(const std::string& id) const;
    // "prefix_"로 시작하는 노드 중 조건이 맞는 첫 노드. 호감도 구간별 변형 선택에 사용합니다.
    const Node* Resolve(const std::string& groupPrefix, const Context& context) const;
    GiftGrade GradeFor(const std::string& itemKey) const;
    const std::vector<Node>& Nodes() const { return nodes; }

    std::string character;
    std::string displayName;
    int profile = -1;

private:
    std::vector<Node> nodes;
    std::map<std::string, std::size_t> index;
    std::vector<std::string> likes, dislikes;
};

} // namespace Dialogue
