#include "DialogueScript.h"

#include <algorithm>
#include <fstream>
#include <sstream>

namespace Dialogue {
namespace {

std::string Trim(const std::string& s)
{
    const auto first = s.find_first_not_of(" \t\r\n");
    if (first == std::string::npos) return {};
    const auto last = s.find_last_not_of(" \t\r\n");
    return s.substr(first, last - first + 1);
}

std::vector<std::string> Tokens(const std::string& s)
{
    std::vector<std::string> out;
    std::istringstream in(s);
    for (std::string t; in >> t;) out.push_back(t);
    return out;
}

bool ParseInt(const std::string& s, int& value)
{
    try {
        std::size_t used = 0;
        value = std::stoi(s, &used);
        return used == s.size();
    } catch (...) { return false; }
}

// "-6..-3", ">=3", "<=-2" 형식
bool ParseRange(const std::string& s, int& low, int& high)
{
    if (s.rfind(">=", 0) == 0) { high = INT_MAX; return ParseInt(s.substr(2), low); }
    if (s.rfind("<=", 0) == 0) { low = INT_MIN; return ParseInt(s.substr(2), high); }
    const auto dots = s.find("..");
    if (dots == std::string::npos) return false;
    return ParseInt(s.substr(0, dots), low) && ParseInt(s.substr(dots + 2), high) && low <= high + 24 /*시간 래핑 허용*/;
}

// tokens[from..]에서 조건을 읽습니다. 'if' 키워드는 건너뜁니다. 여러 조건은 AND.
bool ParseConditions(const std::vector<std::string>& tokens, std::size_t from,
                     std::vector<Condition>& out, std::string& why)
{
    for (std::size_t i = from; i < tokens.size();) {
        const std::string& word = tokens[i];
        if (word == "if") { ++i; continue; }
        Condition c;
        if (word == "affinity" || word == "hour") {
            if (i + 1 >= tokens.size()) { why = word + " 뒤에 범위가 필요합니다"; return false; }
            c.kind = word == "affinity" ? Condition::Kind::Affinity : Condition::Kind::Hour;
            if (!ParseRange(tokens[i + 1], c.low, c.high)) { why = "범위 형식 오류: " + tokens[i + 1]; return false; }
            if (c.kind == Condition::Kind::Affinity && c.low > c.high) { why = "범위 순서 오류: " + tokens[i + 1]; return false; }
            i += 2;
        } else if (word == "flag" || word == "noflag" || word == "daily" || word == "nodaily") {
            if (i + 1 >= tokens.size()) { why = word + " 뒤에 이름이 필요합니다"; return false; }
            c.kind = word == "flag" ? Condition::Kind::Flag : word == "noflag" ? Condition::Kind::NoFlag
                   : word == "daily" ? Condition::Kind::Daily : Condition::Kind::NoDaily;
            c.key = tokens[i + 1];
            i += 2;
        } else {
            why = "알 수 없는 조건: " + word;
            return false;
        }
        out.push_back(std::move(c));
    }
    return true;
}

bool KnownSpecial(const std::string& t)
{
    return t == "@end" || t == "@gift" || t == "@quest" || t == "@invite" || t == "@switch" || t == "@ending";
}

std::string Fail(int line, const std::string& why) { return std::to_string(line) + "줄: " + why; }

} // namespace

bool Matches(const std::vector<Condition>& conditions, const Context& context)
{
    for (const auto& c : conditions) {
        switch (c.kind) {
        case Condition::Kind::Affinity:
            if (context.affinity < c.low || context.affinity > c.high) return false;
            break;
        case Condition::Kind::Hour: {
            const int h = (static_cast<int>(context.hour) % 24 + 24) % 24;
            const bool inside = c.low <= c.high ? (h >= c.low && h <= c.high) : (h >= c.low || h <= c.high);
            if (!inside) return false;
            break;
        }
        case Condition::Kind::Flag:
            if (!context.hasFlag || !context.hasFlag(c.key)) return false;
            break;
        case Condition::Kind::NoFlag:
            if (context.hasFlag && context.hasFlag(c.key)) return false;
            break;
        case Condition::Kind::Daily:
            if (!context.dailyAvailable || !context.dailyAvailable(c.key)) return false;
            break;
        case Condition::Kind::NoDaily:
            if (context.dailyAvailable && context.dailyAvailable(c.key)) return false;
            break;
        }
    }
    return true;
}

std::string Substitute(const std::string& text, const std::map<std::string, std::string>& vars)
{
    std::string out;
    for (std::size_t i = 0; i < text.size(); ++i) {
        if (text[i] == '{') {
            const auto close = text.find('}', i);
            if (close != std::string::npos) {
                const auto it = vars.find(text.substr(i + 1, close - i - 1));
                if (it != vars.end()) { out += it->second; i = close; continue; }
            }
        }
        out += text[i];
    }
    return out;
}

bool Script::LoadFromFile(const std::filesystem::path& path, std::string& error)
{
    std::ifstream file(path, std::ios::binary);
    if (!file) { error = "파일을 열 수 없습니다: " + path.string(); return false; }
    std::stringstream buffer;
    buffer << file.rdbuf();
    return LoadFromString(buffer.str(), error);
}

bool Script::LoadFromString(const std::string& source, std::string& error)
{
    *this = Script{};
    std::string text = source;
    if (text.size() >= 3 && static_cast<unsigned char>(text[0]) == 0xEF && static_cast<unsigned char>(text[1]) == 0xBB &&
        static_cast<unsigned char>(text[2]) == 0xBF) text.erase(0, 3);   // UTF-8 BOM

    std::map<std::string, std::vector<Choice>> menus;
    enum class Block { None, Node, Menu } block = Block::None;
    Node* node = nullptr;
    std::vector<Choice>* menu = nullptr;

    std::istringstream stream(text);
    std::string raw;
    int lineNumber = 0;
    while (std::getline(stream, raw)) {
        ++lineNumber;
        const std::string line = Trim(raw);
        if (line.empty() || line[0] == '#') continue;
        const auto split = line.find_first_of(" \t");
        const std::string key = split == std::string::npos ? line : line.substr(0, split);
        const std::string rest = split == std::string::npos ? std::string{} : Trim(line.substr(split));

        if (key == "character") { character = rest; continue; }
        if (key == "name") { displayName = rest; continue; }
        if (key == "profile") {
            if (!ParseInt(rest, profile) || profile < 0) { error = Fail(lineNumber, "profile은 0 이상의 정수여야 합니다"); return false; }
            continue;
        }
        if (key == "likes" || key == "dislikes") {
            auto& list = key == "likes" ? likes : dislikes;
            for (auto& t : Tokens(rest)) list.push_back(t);
            continue;
        }
        if (key == "menu") {
            if (rest.empty() || rest.find(' ') != std::string::npos) { error = Fail(lineNumber, "menu 이름이 필요합니다"); return false; }
            if (menus.count(rest)) { error = Fail(lineNumber, "중복된 menu: " + rest); return false; }
            block = Block::Menu; node = nullptr; menu = &menus[rest];
            continue;
        }
        if (key == "node") {
            if (rest.empty() || rest.find(' ') != std::string::npos) { error = Fail(lineNumber, "node id가 필요합니다"); return false; }
            if (index.count(rest)) { error = Fail(lineNumber, "중복된 node: " + rest); return false; }
            index[rest] = nodes.size();
            nodes.push_back({});
            node = &nodes.back();   // 이후 push_back이 있으면 무효가 되므로 블록마다 다시 잡습니다.
            node->id = rest;
            node->sourceLine = lineNumber;
            block = Block::Node; menu = nullptr;
            continue;
        }

        if (block == Block::None) { error = Fail(lineNumber, "node/menu 밖에서 사용할 수 없는 명령: " + key); return false; }
        if (block == Block::Node) node = &nodes[nodes.size() - 1];

        if (key == "choice") {
            const auto arrow = rest.find(" -> ");
            if (arrow == std::string::npos) { error = Fail(lineNumber, "choice 형식: choice 라벨 -> 대상 [if 조건]"); return false; }
            Choice choice;
            choice.label = Trim(rest.substr(0, arrow));
            const auto tail = Tokens(rest.substr(arrow + 4));
            if (choice.label.empty() || tail.empty()) { error = Fail(lineNumber, "choice 라벨/대상이 비었습니다"); return false; }
            choice.target = tail[0];
            std::string why;
            if (!ParseConditions(tail, 1, choice.when, why)) { error = Fail(lineNumber, why); return false; }
            (block == Block::Menu ? *menu : node->choices).push_back(std::move(choice));
            continue;
        }
        if (block == Block::Menu) { error = Fail(lineNumber, "menu 안에서는 choice만 사용할 수 있습니다"); return false; }

        if (key == "when") {
            std::string why;
            if (!ParseConditions(Tokens(rest), 0, node->when, why)) { error = Fail(lineNumber, why); return false; }
        } else if (key == "face") {
            if (rest.empty()) { error = Fail(lineNumber, "face 이름이 필요합니다"); return false; }
            node->face = rest;
        } else if (key == "cg") {
            if (rest.empty() || rest.find(' ') != std::string::npos) { error = Fail(lineNumber, "cg 이름이 필요합니다 (공백 없이)"); return false; }
            node->cg = rest;
        } else if (key == "say") {
            if (rest.empty()) { error = Fail(lineNumber, "say 내용이 비었습니다"); return false; }
            std::string value;
            for (std::size_t i = 0; i < rest.size(); ++i) {
                if (rest[i] == '\\' && i + 1 < rest.size() && rest[i + 1] == 'n') { value += '\n'; ++i; }
                else value += rest[i];
            }
            node->lines.push_back(std::move(value));
        } else if (key == "effect") {
            const auto t = Tokens(rest);
            Effect effect;
            if (t.size() >= 2 && t[0] == "affinity") {
                effect.kind = Effect::Kind::Affinity;
                if (!ParseInt(t[1], effect.amount)) { error = Fail(lineNumber, "affinity 증감값 오류: " + t[1]); return false; }
                if (t.size() == 4 && t[2] == "daily") effect.daily = t[3];
                else if (t.size() != 2) { error = Fail(lineNumber, "effect affinity +N [daily 키]"); return false; }
            } else if (t.size() == 2 && t[0] == "flag") {
                effect.kind = Effect::Kind::SetFlag; effect.key = t[1];
            } else if (t.size() == 2 && t[0] == "event") {
                effect.kind = Effect::Kind::UnlockEvent; effect.key = t[1];
            } else { error = Fail(lineNumber, "effect 형식 오류: " + rest); return false; }
            node->effects.push_back(std::move(effect));
        } else if (key == "use") {
            const auto it = menus.find(rest);
            if (it == menus.end()) { error = Fail(lineNumber, "정의되지 않은 menu(먼저 선언해야 합니다): " + rest); return false; }
            node->choices.insert(node->choices.end(), it->second.begin(), it->second.end());
        } else if (key == "goto") {
            if (rest.empty() || rest.find(' ') != std::string::npos) { error = Fail(lineNumber, "goto 대상이 필요합니다"); return false; }
            node->next = rest;
        } else {
            error = Fail(lineNumber, "알 수 없는 명령: " + key);
            return false;
        }
    }

    // ---- 검증: 모든 이동 대상이 존재하고 끊긴 노드가 없어야 합니다 ----
    auto targetExists = [&](const std::string& target) {
        if (IsSpecialTarget(target)) return KnownSpecial(target);
        if (!target.empty() && target.back() == '?') {
            const std::string prefix = target.substr(0, target.size() - 1) + "_";
            return std::any_of(nodes.begin(), nodes.end(), [&](const Node& n) { return n.id.rfind(prefix, 0) == 0; });
        }
        return index.count(target) > 0;
    };
    for (const auto& n : nodes) {
        if (n.lines.empty() && n.choices.empty() && n.next.empty()) { error = Fail(n.sourceLine, "내용이 없는 노드: " + n.id); return false; }
        if (!n.next.empty() && !targetExists(n.next)) { error = Fail(n.sourceLine, n.id + ": goto 대상을 찾을 수 없음 " + n.next); return false; }
        for (const auto& c : n.choices)
            if (!targetExists(c.target)) { error = Fail(n.sourceLine, n.id + ": choice 대상을 찾을 수 없음 " + c.target); return false; }
    }
    for (auto& [name, list] : menus)
        for (const auto& c : list)
            if (!targetExists(c.target)) { error = "menu " + name + ": choice 대상을 찾을 수 없음 " + c.target; return false; }

    error.clear();
    return true;
}

const Node* Script::Find(const std::string& id) const
{
    const auto it = index.find(id);
    return it == index.end() ? nullptr : &nodes[it->second];
}

const Node* Script::Resolve(const std::string& groupPrefix, const Context& context) const
{
    const std::string prefix = groupPrefix + "_";
    for (const auto& n : nodes)
        if (n.id.rfind(prefix, 0) == 0 && Matches(n.when, context)) return &n;
    return nullptr;
}

GiftGrade Script::GradeFor(const std::string& itemKey) const
{
    if (std::find(dislikes.begin(), dislikes.end(), itemKey) != dislikes.end()) return GiftGrade::Dislike;
    if (std::find(likes.begin(), likes.end(), itemKey) != likes.end()) return GiftGrade::Like;
    return GiftGrade::Neutral;
}

} // namespace Dialogue
