#include "HideoutScene.h"
#include "../../Core/Input.h"
#include "../../Core/WorldClock.h"
#include "../World/HideoutMap.h"
#include <imgui.h>
#include <algorithm>
#include <cmath>

void HideoutScene::SetHideoutUi(HideoutUi next)
{
    if(next==hideoutUi)return;
    if(next==HideoutUi::ExitMenu)previousHideoutUi=hideoutUi;
    if(hideoutUi==HideoutUi::Trade && next!=HideoutUi::ExitMenu) {
        hideout.trading.Rollback(tradeSession,hideout);
        if(!tradeSession.sell.empty()||!tradeSession.buy.empty())return;
        tradeSession.open=false;
    }
    hideoutUi=next;
    if(next==HideoutUi::Trade)tradeSession.open=true;
    const bool blocked=next!=HideoutUi::None;
    playerController.SetInputBlocked(blocked);
    if(player&&blocked){player->StopMovement();player->SetSprinting(false);}
    Input::SetCursorCaptured(!blocked);
}

void HideoutScene::PrepareBedVisual(int room)
{
    cachedBedRoom=room; // Variants are prepared once when room topology changes.
}

void HideoutScene::UpdateHideoutServices(float /*dt*/)
{
    hideout.deferredWrites=true;
    hud.ApplyPending();
    auto commands=std::move(pendingHideoutActions);pendingHideoutActions.clear();
    for(auto& command:commands)command();
    if(!hideout.ready)return;
    if(hideout.dirty && WorldClock::elapsed-lastHideoutSave>=.5 && tradeSession.sell.empty() && tradeSession.buy.empty()) {
        hideout.Flush();lastHideoutSave=WorldClock::elapsed;
    }
    const double sharedDt=std::max(0.0,WorldClock::elapsed-lastRelationshipTime);
    lastRelationshipTime=WorldClock::elapsed;
    const int day=WorldClock::Day();
    while(observedClockDay<day){hideout.AdvanceStoryDay();togetherElapsed.fill(0);++observedClockDay;}
    for(int person=0;person<Relationship::PersonCount;++person) {
        const auto& profile=hideout.scavProfiles[person];
        const int room=profile.assignedRoom;
        const bool locked=profile.unlocked && hideout.relations.DoorLocked(person);
        if(room>0&&room<4 && appliedRoomLocks[room]!=locked) {
            appliedRoomLocks[room]=locked;hideout.story.rooms[room].locked=locked;
            if(locked && person<static_cast<int>(invitedResidents.size()) && invitedResidents[person])ToggleResidentInvite(person);
            collisionWorld.SetGateEnabled(roomGates[room],locked);hideout.MarkChanged();
            // A newly locked room never traps a player inside it.
            if(locked && player && int(player->position.x/6.f)==room && player->position.z<0)
                player->position={room*6.f+3.f,0,1.f};
        }
        const bool sharing=profile.unlocked && !locked && person<static_cast<int>(invitedResidents.size()) &&
            invitedResidents[person] && player && player->position.x>=0 && player->position.x<6 && player->position.z<0;
        if(sharing && hideoutUi==HideoutUi::None && !hideoutBedPoseActive &&
            hideout.relations.DailyAvailable(person,"together")) {
            togetherElapsed[person]+=sharedDt*24.0*60.0/WorldClock::cycleSeconds;
            if(togetherElapsed[person]>=30) {
                hideout.relations.Add(person,1,"shared_time");
                hideout.relations.MarkDaily(person,"together");hideout.MarkChanged();
            }
        }
    }
    if(hideoutUi==HideoutUi::Board || hideoutUi==HideoutUi::Gallery) {
        if(Input::GetKeyDown(GLFW_KEY_ESCAPE)||Input::GetKeyDown(GLFW_KEY_F))SetHideoutUi(HideoutUi::None);
    }
}

bool HideoutScene::BeginMemory(int person,int bit)
{
    if(!hideout.relations.IsUnlocked(person,bit) || !hideout.scavProfiles[person].unlocked)return false;
    const auto& events=Relationship::System::Events();
    const auto it=std::find_if(events.begin(),events.end(),[&](const auto& e){return e.person==person&&e.bit==bit;});
    if(it==events.end()||!BeginScavDialogue(person,true,it->node))return false;
    SetHideoutUi(HideoutUi::Dialogue);return true;
}

bool HideoutScene::RenderHideoutJournal()
{
    if(hideoutUi!=HideoutUi::Board && hideoutUi!=HideoutUi::Gallery)return false;
    const bool board=hideoutUi==HideoutUi::Board;
    ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetCenter(),ImGuiCond_Always,{.5f,.5f});
    ImGui::SetNextWindowSize({620,480},ImGuiCond_Always);
    ImGui::Begin(board?"현황판":"회상 앨범",nullptr,ImGuiWindowFlags_NoCollapse|ImGuiWindowFlags_NoSavedSettings);
    if(!hideout.message.empty())ImGui::TextWrapped("%s",hideout.message.c_str());
    if(board) {
        ImGui::Text("이야기 %d일째",hideout.relations.day+1);
        for(int person=0;person<Relationship::PersonCount;++person) {
            const auto& profile=hideout.scavProfiles[person];
            if(!profile.unlocked)continue;
            const int affinity=hideout.relations.Affinity(person);
            ImGui::Text("%s · %s · %d",profile.name,Relationship::TierName(Relationship::TierOf(affinity)),affinity);
            ImGui::ProgressBar((affinity+10)/20.f,{-1,14});
            if(profile.assignedRoom>=0) {
                const auto& room=hideout.story.rooms[profile.assignedRoom];
                ImGui::TextDisabled("방 %d · %s%s",profile.assignedRoom+1,room.locked?"잠김":"개방",room.visitor?" · 방문자 있음":"");
            }
        }
        ImGui::Separator();
        for(int i=0;i<Trading::TraderCount;++i) {
            const auto id=static_cast<Trading::TraderId>(i);const auto& trader=hideout.trading.GetTrader(id);
            ImGui::Text("%s · %s · %d",trader.name.c_str(),hideout.trading.TrustName(id),trader.loyalty);
            if(hideout.trading.TrustLevel(id)<5)ImGui::TextDisabled("다음 단계 %d점",hideout.trading.NextTrustThreshold(id));
        }
        ImGui::Text("통행증: %s",hideout.story.hasPass?"보유":"미보유 · 거래소의 통행증 발급 임무");
    } else {
        bool any=false;
        for(const auto& event:Relationship::System::Events()) {
            if(!hideout.relations.IsUnlocked(event.person,event.bit))continue;
            any=true;
            const std::string label=std::string(hideout.scavProfiles[event.person].name)+" · 함께한 기억##"+event.id;
            if(ImGui::Button(label.c_str(),{-1,42}))QueueHideout([this,event]{BeginMemory(event.person,event.bit);});
        }
        if(!any)ImGui::TextWrapped("주민과 친밀해지면 함께한 기억을 다시 볼 수 있습니다.");
        ImGui::TextDisabled("회상은 호감도·선물·임무·이야기 진행을 변경하지 않습니다.");
    }
    if(ImGui::Button("닫기",{120,32}))QueueHideout([this]{SetHideoutUi(HideoutUi::None);});
    ImGui::End();return true;
}
