#include "Relationship.h"

#include <algorithm>
#include <istream>
#include <ostream>
#include <fstream>
#include <sstream>
#include <stdexcept>

namespace Relationship {
namespace {
std::vector<EventDef> eventTable;
std::function<void(const std::string&)> relationshipLogger;
std::filesystem::path loadedEventPath;
}

Tier TierOf(int a)
{
    if (a <= -7) return Tier::Hostile;
    if (a <= -3) return Tier::Cold;
    if (a <= 2) return Tier::Neutral;
    if (a <= 6) return Tier::Friendly;
    return Tier::Close;
}

const char* TierName(Tier tier)
{
    switch (tier) {
    case Tier::Hostile: return "적대";
    case Tier::Cold: return "냉담";
    case Tier::Neutral: return "보통";
    case Tier::Friendly: return "호의";
    case Tier::Close: return "친밀";
    }
    return "보통";
}

int System::Affinity(int person) const
{
    return person >= 0 && person < PersonCount ? people[person].affinity : 0;
}

const std::vector<EventDef>& System::Events() {return eventTable;}
void System::LoadEvents(const std::filesystem::path& path,std::function<void(const std::string&)> logger)
{
    if(path==loadedEventPath){relationshipLogger=std::move(logger);return;}
        std::ifstream input(path);
        if(!input)throw std::runtime_error("Missing relationship events.layout");
        std::vector<EventDef> result;std::string line;
        while(std::getline(input,line)) {
            std::istringstream row(line);std::string tag,extra;EventDef event;
            if(!(row>>tag)||tag[0]=='#')continue;
            if(tag!="event" || !(row>>event.id>>event.person>>event.bit>>event.minAffinity>>event.maxAffinity>>event.requiresFlag>>event.node) ||
                (row>>extra)||event.person<0||event.person>=PersonCount||event.bit<0||event.bit>=MaxEvents||
                event.minAffinity<MinAffinity||event.maxAffinity>MaxAffinity||event.minAffinity>event.maxAffinity)
                throw std::runtime_error("Invalid relationship event: "+line);
            for(const auto& previous:result)if(previous.id==event.id || (previous.person==event.person&&previous.bit==event.bit))
                throw std::runtime_error("Duplicate relationship event: "+event.id);
            if(event.requiresFlag=="-")event.requiresFlag.clear();
            result.push_back(std::move(event));
        }

    if(result.empty())throw std::runtime_error("Empty relationship event table");
    eventTable=std::move(result);loadedEventPath=path;relationshipLogger=std::move(logger);
}

int System::Add(int person, int delta, const std::string& reason)
{
    if (person < 0 || person >= PersonCount) return 0;
    int& value = people[person].affinity;
    const int before = value;
    value = static_cast<int>(std::clamp(std::int64_t(value)+delta,std::int64_t(MinAffinity),std::int64_t(MaxAffinity)));
    if(relationshipLogger)relationshipLogger("Relationship person="+std::to_string(person)+" reason="+reason+" delta="+std::to_string(value-before));
    EvaluateEvents(Events());
    return value - before;
}

bool System::DailyAvailable(int person, const std::string& key) const
{
    if (person < 0 || person >= PersonCount) return false;
    const auto it = people[person].lastDaily.find(key);
    return it == people[person].lastDaily.end() || it->second != day;
}

void System::MarkDaily(int person, const std::string& key)
{
    if (person >= 0 && person < PersonCount) people[person].lastDaily[key] = day;
}

bool System::SetFlag(const std::string& name)
{
    if (name.empty() || name.find_first_of(" \t\r\n") != std::string::npos) return false;
    flags.insert(name);
    EvaluateEvents(Events());
    return true;
}

std::vector<std::string> System::EvaluateEvents(const std::vector<EventDef>& table)
{
    std::vector<std::string> unlocked;
    for (const auto& def : table) {
        if (def.person < 0 || def.person >= PersonCount || def.bit < 0 || def.bit >= MaxEvents) continue;
        State& state = people[def.person];
        const std::uint32_t mask = 1u << def.bit;
        if (state.unlockedEvents & mask) continue;
        if (state.affinity < def.minAffinity || state.affinity > def.maxAffinity) continue;
        if (!def.requiresFlag.empty() && !HasFlag(def.requiresFlag)) continue;
        state.unlockedEvents |= mask;
        unlocked.push_back(def.id);
    }
    return unlocked;
}

bool System::IsUnlocked(int person, int bit) const
{
    return person >= 0 && person < PersonCount && bit >= 0 && bit < MaxEvents &&
           (people[person].unlockedEvents >> bit & 1u);
}

void System::MarkSeen(int person, int bit)
{
    if (IsUnlocked(person, bit)) people[person].seenEvents |= 1u << bit;
}

void System::Write(std::ostream& out) const
{
    out << "RELATIONS 1 " << day << ' ' << PersonCount << '\n';
    for (const auto& p : people) {
        out << p.affinity << ' ' << p.seenEvents << ' ' << p.unlockedEvents << ' ' << p.lastDaily.size();
        for (const auto& [key, d] : p.lastDaily) out << ' ' << key << ' ' << d;
        out << '\n';
    }
    out << "FLAGS " << flags.size() << '\n';
    for (const auto& f : flags) out << f << '\n';
}

bool System::Read(std::istream& in)
{
    std::string tag;
    int version = 0, newDay = 0, rows = 0;
    if (!(in >> tag >> version >> newDay >> rows) || tag != "RELATIONS" || version != 1 || newDay < 0 || rows < 0 || rows > 64)
        return false;

    System next;
    next.day = newDay;
    for (int i = 0; i < rows; ++i) {
        State s;
        std::size_t dailyCount = 0;
        if (!(in >> s.affinity >> s.seenEvents >> s.unlockedEvents >> dailyCount) ||
            s.affinity < MinAffinity || s.affinity > MaxAffinity || dailyCount > 64)
            return false;
        for (std::size_t k = 0; k < dailyCount; ++k) {
            std::string key;
            int d = 0;
            if (!(in >> key >> d) || d < 0) return false;
            s.lastDaily[key] = d;
        }
        if (i < PersonCount) next.people[i] = std::move(s);   // 모르는 뒤쪽 행은 읽고 버림
    }

    std::size_t flagCount = 0;
    if (!(in >> tag >> flagCount) || tag != "FLAGS" || flagCount > 4096) return false;
    for (std::size_t i = 0; i < flagCount; ++i) {
        std::string name;
        if (!(in >> name)) return false;
        next.flags.insert(std::move(name));
    }
    *this = std::move(next);
    return true;
}

} // namespace Relationship
