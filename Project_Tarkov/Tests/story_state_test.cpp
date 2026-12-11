// Standalone regression source. Not executed by the implementation task.
// Compile with src/Game/Dialogue/DialogueScript.cpp and DialogueSession.cpp;
// add Project_Tarkov/src to the include path. No OpenGL/game process required.
#include "Game/Hideout/StoryState.h"
#include "Game/Dialogue/DialogueSession.h"
#include <cassert>
#include <sstream>

int main()
{
    StoryState state;state.hasPass=true;state.rooms[2]={true,true};
    std::stringstream serialized;state.Write(serialized);
    StoryState restored;assert(restored.Read(serialized));
    assert(restored.hasPass && restored.LockedMask()==4 && restored.rooms[2].visitor);
    std::istringstream broken("STORY 1 2 0 0 4");
    assert(!restored.Read(broken));assert(restored.hasPass && restored.LockedMask()==4);
    std::istringstream future("STORY 1 1 0 0 5\n0 0\n0 0\n0 0\n0 0\n1 1\nEND");
    assert(restored.Read(future));std::string end;future>>end;assert(end=="END");

    Dialogue::Script script;std::string error;
    assert(script.LoadFromString("character test\nnode memory_01\n say remembered\n effect affinity +10\n effect flag changed\n goto @ending\n",error));
    Dialogue::Session replay;Dialogue::Context ctx;ctx.affinity=2;
    assert(replay.Start(script,ctx,"memory_01",true));
    assert(replay.Ctx().affinity==2);
    replay.Advance();assert(!replay.Active());const auto replayResult=replay.TakeResult();
    assert(replayResult.effects.empty() && replayResult.followUp==Dialogue::FollowUp::None);
    Dialogue::Session normal;
    assert(normal.Start(script,ctx,"memory_01"));
    assert(normal.Ctx().affinity==10 && normal.TakeResult().effects.empty());
    normal.Advance();const auto result=normal.TakeResult();
    assert(result.completed && result.followUp==Dialogue::FollowUp::Ending && result.effects.size()==2 && result.affinityDelta==8);
    assert(normal.TakeResult().effects.empty());
    assert(normal.Start(script,ctx,"memory_01"));normal.Stop();
    assert(!normal.TakeResult().completed);
}
