#pragma once
// 호감도/이야기 플래그/하루 1회 제한/이벤트 해금을 한 곳에서 관리합니다.
// 호감도 변경은 반드시 System::Add를 거치게 해서 클램프와 이벤트 판정을 일원화하세요.
#include <array>
#include <cstdint>
#include <iosfwd>
#include <map>
#include <set>
#include <string>
#include <vector>
#include <filesystem>
#include <functional>

namespace Relationship {

inline constexpr int MinAffinity = -10;
inline constexpr int MaxAffinity = 10;
inline constexpr int PersonCount = 3;      // Hideout::scavProfiles 와 같은 인덱스
inline constexpr int DoorLockAt = -6;      // 이 값 이하이면 방 문을 잠급니다
inline constexpr int MaxEvents = 32;

enum class Tier { Hostile, Cold, Neutral, Friendly, Close };   // -10..-7 / -6..-3 / -2..2 / 3..6 / 7..10
Tier TierOf(int affinity);
const char* TierName(Tier tier);           // UI 표시용 한글 이름

struct State {
    int affinity = 0;
    std::uint32_t seenEvents = 0;
    std::uint32_t unlockedEvents = 0;
    std::map<std::string, int> lastDaily;  // 하루 1회 키 -> 마지막으로 쓴 날(story day)
};

// 이벤트 해금 조건 테이블 한 줄. 본문 연출(.scn)은 id로만 연결합니다.
struct EventDef {
    int person = 0;
    int bit = 0;                 // 0..MaxEvents-1
    int minAffinity = 0;
    std::string requiresFlag;    // 비어 있으면 호감도만 확인
    std::string id;              // 예: "seoyun_01"
    int maxAffinity = MaxAffinity;
    std::string node;
};

class System {
public:
    int day = 0;                                   // 이야기 날짜. 취침/레이드 복귀 때 NextDay()
    std::array<State, PersonCount> people{};
    std::set<std::string> flags;

    void NextDay() { ++day; }

    int Affinity(int person) const;
    // 클램프 후 실제 변화량을 반환합니다.
    int Add(int person, int delta, const std::string& reason = "dialogue");
    static const std::vector<EventDef>& Events();
    static void LoadEvents(const std::filesystem::path& path,
        std::function<void(const std::string&)> logger = {});

    bool DailyAvailable(int person, const std::string& key) const;
    void MarkDaily(int person, const std::string& key);

    bool HasFlag(const std::string& name) const { return flags.count(name) > 0; }
    bool SetFlag(const std::string& name);         // 공백 없는 이름만 허용

    bool DoorLocked(int person) const { return Affinity(person) <= DoorLockAt; }

    // 조건을 만족하는데 아직 해금되지 않은 이벤트를 해금하고 id 목록을 반환합니다.
    std::vector<std::string> EvaluateEvents(const std::vector<EventDef>& table);
    bool IsUnlocked(int person, int bit) const;
    void MarkSeen(int person, int bit);

    // 저장 형식(텍스트): 알 수 없는 개수/뒤쪽 행은 건너뛰고, 범위를 벗어난 값은 실패 처리합니다.
    //   RELATIONS 1 <day> <personRows>
    //   <affinity> <seen> <unlocked> <dailyCount> [<key> <day>]...   (사람마다 한 줄)
    //   FLAGS <count>
    //   <name>...
    void Write(std::ostream& out) const;
    bool Read(std::istream& in);                   // 실패 시 *this는 바뀌지 않습니다.
};

} // namespace Relationship
