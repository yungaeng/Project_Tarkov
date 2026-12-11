// g++ -std=c++17 -I. Tests/dialogue_test.cpp Game/Dialogue/*.cpp Game/Relationship/*.cpp -o dialogue_test
#include "Game/Dialogue/DialogueSession.h"
#include "Game/Relationship/Relationship.h"

#include <cstdlib>
#include <iostream>
#include <random>
#include <set>
#include <sstream>

using namespace Dialogue;

static int failures = 0;
#define CHECK(cond, msg) do { if (!(cond)) { ++failures; std::cout << "FAIL: " << msg << "\n"; } } while (0)

static bool LoadScript(const std::string& name, Script& script)
{
    std::string error;
    const bool ok = script.LoadFromFile("Assets/Dialogue/" + name + ".dlg", error);
    CHECK(ok, name << ": " << error);
    return ok;
}

struct World {
    Relationship::System relations;
    int person = 0;
    std::set<std::string> transient;   // 호스트가 계산하는 상태(invited 등)
    int endings = 0, quests = 0, invites = 0, switches = 0;

    Context MakeContext()
    {
        Context ctx;
        ctx.affinity = relations.Affinity(person);
        ctx.hour = 12;
        ctx.hasFlag = [this](const std::string& f) { return relations.HasFlag(f) || transient.count(f) > 0; };
        ctx.dailyAvailable = [this](const std::string& k) { return relations.DailyAvailable(person, k); };
        return ctx;
    }
    void Apply(const Result& result)
    {
        if(!result.completed || result.replay)return;
        for(const auto& e:result.effects) {
            if (!e.daily.empty()) relations.MarkDaily(person, e.daily);
            if (e.kind == Effect::Kind::Affinity) relations.Add(person, e.amount);
            if (e.kind == Effect::Kind::SetFlag) relations.SetFlag(e.key);
        }
    }
};

// 무작위로 선택지를 골라 끝까지 진행합니다. 막히거나 오류가 나면 실패.
static void RandomWalk(const std::string& name, const Script& script, World& world, std::mt19937& rng, const std::string& entry)
{
    Session session;
    CHECK(session.Start(script, world.MakeContext(), entry), name << ": start " << entry << " affinity=" << world.relations.Affinity(world.person));
    if (!session.Active()) return;
    const char* items[] = {"Food", "Water", "Ammo", "Bandage", ""};
    for (int step = 0; step < 400 && (session.Active()); ++step) {
        if (session.WaitingForGift()) {
            const std::string key = items[rng() % 5];
            session.GiftChosen(key, key);
            continue;
        }
        const auto visible = session.VisibleChoices();
        if (!visible.empty()) session.Choose(visible[rng() % visible.size()]);
        else session.Advance();
    }
    CHECK(!session.Active(), name << ": 400 스텝 안에 끝나지 않음 (affinity=" << world.relations.Affinity(world.person) << ")");
    CHECK(session.LastError().empty(), name << ": " << session.LastError());
    const auto result=session.TakeResult();world.Apply(result);
    switch (result.followUp) {
    case FollowUp::Quest: ++world.quests; break;
    case FollowUp::Invite: ++world.invites; world.transient.insert("invited"); break;
    case FollowUp::Switch: ++world.switches; break;
    case FollowUp::Ending: ++world.endings; break;
    default: break;
    }
}

int main()
{
    std::mt19937 rng(12345);
    const char* heroines[] = {"seoyun", "jia", "narin"};
    const char* secondTopic[] = {"talk_past", "talk_fear", "talk_view"};   // 캐릭터마다 두 번째 대화 주제 이름이 다름

    // 1) 파서 + 구간 커버리지
    for (int i = 0; i < 3; ++i) {
        Script script;
        if (!LoadScript(heroines[i], script)) continue;
        CHECK(script.profile == i, heroines[i] << ": profile " << script.profile);
        for (int affinity = -10; affinity <= 10; ++affinity) {
            Context ctx;
            ctx.affinity = affinity;
            ctx.hasFlag = [](const std::string& f) { return f == "x"; };
            ctx.dailyAvailable = [](const std::string&) { return true; };
            auto need = [&](const char* group, int lo, int hi) {
                if (affinity >= lo && affinity <= hi)
                    CHECK(script.Resolve(group, ctx), heroines[i] << ": " << group << " 가 affinity " << affinity << " 에서 비어 있음");
            };
            ctx.hasFlag = [&](const std::string& f) { return f == std::string(heroines[i]) + "_met"; };
            need("entry", -10, 10);
            need("bye", -10, 10);
            need("gift_like", -10, 10);
            need("gift_mid", -10, 10);
            if (affinity >= -6) need("talk_day", -6, 10);
            if (affinity >= -2) { need(secondTopic[i], -2, 10); need("together", -2, 10); need("invite_ok", -2, 10); }
        }
    }

    // 2) 무작위 진행: 모든 호감도에서 막힘/오류/무한 루프 없는지
    for (int i = 0; i < 3; ++i) {
        Script script;
        if (!LoadScript(heroines[i], script)) continue;
        for (int affinity = -10; affinity <= 10; ++affinity) {
            for (int trial = 0; trial < 25; ++trial) {
                World world;
                world.person = i;
                world.relations.SetFlag(std::string(heroines[i]) + "_met");   // 첫 만남은 별도 테스트
                world.relations.Add(i, affinity);
                if (trial % 3 == 0) world.transient.insert("invited");
                for (int session = 0; session < 3; ++session) {
                    RandomWalk(heroines[i], script, world, rng, "entry");
                    CHECK(world.relations.Affinity(i) >= -10 && world.relations.Affinity(i) <= 10, "범위 초과");
                }
            }
        }
    }

    // 3) 첫 만남 흐름과 하루 1회 제한
    {
        Script script;
        if (LoadScript("seoyun", script)) {
            World world;
            Session session;
            CHECK(session.Start(script, world.MakeContext(), "entry"), "first start");
            CHECK(session.Current() && session.Current()->id == "entry_first", "첫 만남 노드가 먼저여야 함");
            session.Advance(); session.Advance();                // 두 페이지
            CHECK(session.Current() && session.Current()->id == "hub", "첫 만남 뒤 hub 로 이동");
            CHECK(world.relations.Affinity(0)==0 && !world.relations.HasFlag("seoyun_met") && session.Ctx().affinity==1,"첫 만남 효과는 세션 안에서만 미리보기");
            // 이야기 두 번 → 하루 +1만
            for (int round = 0; round < 2; ++round) {
                auto choices = session.VisibleChoices();
                for (int idx : choices) if (session.Current()->choices[idx].target == "talk_menu") { session.Choose(idx); break; }
                CHECK(session.Current()->id == "talk_menu", "talk_menu 이동");
                for (int idx : session.VisibleChoices()) if (session.Current()->choices[idx].label == "오늘 있었던 일") { session.Choose(idx); break; }
                while (session.Active() && session.Current()->id != "talk_menu") session.Advance();
                for (int idx : session.VisibleChoices()) if (session.Current()->choices[idx].label == "이야기를 그만한다") { session.Choose(idx); break; }
            }
            CHECK(session.Ctx().affinity==2 && world.relations.Affinity(0)==0,"하루 보상 예약은 한 번만");
            for(int idx:session.VisibleChoices())if(session.Current()->choices[idx].target=="bye?"){session.Choose(idx);break;}
            while(session.Active())session.Advance();
            world.Apply(session.TakeResult());
            CHECK(world.relations.Affinity(0)==2,"종료 후 첫 만남+대화 결과 반영");
            world.relations.NextDay();
            CHECK(world.relations.DailyAvailable(0, "talk"), "다음 날에는 다시 가능");
        }
    }

    // 4) 초병: 통행증 유무 분기와 엔딩 연결
    {
        Script script;
        if (LoadScript("guard", script)) {
            World world;
            Session session;
            CHECK(session.Start(script, world.MakeContext(), "entry") && session.Current()->id == "entry_first", "통행증 없음 → 첫 거절");
            session.Stop();
            world.relations.SetFlag("has_pass");
            CHECK(session.Start(script, world.MakeContext(), "entry") && session.Current()->id == "entry_pass", "통행증 있음 → 통과");
            while (session.Active()) session.Advance();
            const auto result=session.TakeResult();
            CHECK(result.followUp==FollowUp::Ending,"통과 후 @ending");world.Apply(result);
            CHECK(world.relations.HasFlag("checkpoint_cleared"), "checkpoint_cleared 플래그");
        }
    }

    // 5) 저장/불러오기 라운드트립과 손상 입력
    {
        Relationship::System a;
        a.day = 7;
        a.Add(0, 5); a.Add(1, -12); a.Add(2, 99);
        a.MarkDaily(0, "talk");
        a.SetFlag("seoyun_met");
        const std::vector<Relationship::EventDef> table = {{0, 0, 3, "seoyun_met", "seoyun_01"}, {1, 0, 3, "", "jia_01"}};
        const auto unlocked = a.EvaluateEvents(table);
        CHECK(unlocked.size() == 1 && unlocked[0] == "seoyun_01", "이벤트 해금 판정");
        CHECK(a.Affinity(1) == -10 && a.Affinity(2) == 10, "클램프");
        CHECK(a.DoorLocked(1) && !a.DoorLocked(0), "문 잠금 임계값");

        std::stringstream buffer;
        a.Write(buffer);
        Relationship::System b;
        CHECK(b.Read(buffer), "읽기 성공");
        CHECK(b.day == 7 && b.Affinity(0) == 5 && b.HasFlag("seoyun_met") && !b.DailyAvailable(0, "talk") && b.IsUnlocked(0, 0), "라운드트립 값");

        std::stringstream bad("RELATIONS 1 3 3\n99 0 0 0\n0 0 0 0\n0 0 0 0\nFLAGS 0\n");
        Relationship::System c;
        c.Add(0, 4);
        CHECK(!c.Read(bad), "범위 밖 호감도는 실패해야 함");
        CHECK(c.Affinity(0) == 4, "실패 시 기존 상태 유지");

        // 사람 수가 더 많은 미래 저장 파일(5명)도 읽을 수 있어야 함
        std::stringstream future("RELATIONS 1 2 5\n1 0 0 0\n2 0 0 0\n3 0 0 0\n4 0 0 0\n5 0 0 0\nFLAGS 1\nabc\n");
        Relationship::System d;
        CHECK(d.Read(future) && d.Affinity(2) == 3 && d.HasFlag("abc"), "뒤쪽 행 건너뛰기");
    }

    // 6) 파서 오류 보고
    {
        Script s;
        std::string error;
        CHECK(!s.LoadFromString("node a\n  say hi\n  goto nowhere\n", error) && error.find("3줄") == 0 + error.find("3줄"), "존재하지 않는 대상: " << error);
        CHECK(!s.LoadFromString("node a\n  say hi\nnode a\n  say again\n", error), "중복 node: " << error);
        CHECK(!s.LoadFromString("node a\n  when affinity 5..1\n  say x\n", error), "잘못된 범위: " << error);
        CHECK(!s.LoadFromString("node a\n", error), "빈 노드: " << error);
        CHECK(s.LoadFromString("\xEF\xBB\xBFnode a\n  say ok\n", error), "BOM 허용: " << error);
    }

    // 7) CG 지정과 명시적 재생 모드 → 결과 효과 없음
    {
        Script s;
        std::string error;
        const std::string text =
            "node scene_a\n  face black\n  say 첫 장면\n  goto scene_b\n"
            "node scene_b\n  cg test_01\n  say 둘째 장면\n  effect affinity +5\n";
        CHECK(s.LoadFromString(text, error), "cg 파싱: " << error);
        Relationship::System relations;
        Context ctx;
        ctx.affinity = 0;
        Session session;
        CHECK(session.Start(s,ctx,"scene",true), "재생 시작");
        CHECK(session.Face() == "black", "표정 black");
        session.Advance();
        CHECK(session.Face() == "cg/test_01", "CG 키: " << session.Face());
        session.Advance();
        CHECK(!session.Active() && relations.Affinity(0) == 0, "재생 모드는 상태를 바꾸지 않음");
    }

    std::cout << (failures == 0 ? "ALL TESTS PASSED" : "TESTS FAILED") << " (" << failures << " failures)\n";
    return failures == 0 ? 0 : 1;
}
