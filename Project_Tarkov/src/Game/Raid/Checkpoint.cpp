#include "RaidScene.h"
#include "EndingScene.h"
#include "../World/IndustrialZone.h"
#include "../../Core/Input.h"
#include "../../Core/RuntimePaths.h"
#include "../../Core/Time.h"
#include "../../Scene/SceneManager.h"
#include <imgui.h>
#include <imgui_impl_glfw.h>
#include <imgui_impl_opengl3.h>
#include <algorithm>
#include <cstdio>

bool RaidScene::BeginEndingWalk()
{
    try {endingPath.Load(RuntimePaths::Asset("Maps/IndustrialZone/checkpoint.route"),IndustrialZone::MainCheckpoint(),[this](float x,float z){return collisionWorld.GroundHeight(x,z);});}
    catch(const std::exception& error){hideout.message=error.what();endingPhase=EndingPhase::Blocked;return false;}
    endingPhase=EndingPhase::Walking;endingStalledSeconds=0;endingFade=0;
    endingRetryRequested=false;endingCancelRequested=false;
    playerController.SetInputBlocked(true);Input::SetCursorCaptured(false);return true;
}

bool RaidScene::UpdateCheckpoint(float elapsed)
{
    const float dt=std::clamp(std::isfinite(elapsed)?elapsed:0.f,0.f,.1f);
    const bool nearby=glm::length(player->position-checkpointGuard.position)<2.5f;
    const auto gateLocal=IndustrialZone::ToLocal(IndustrialZone::MainCheckpoint(),player->position);
    const float outsideBlend=std::clamp(-gateLocal.z/38.f,0.f,1.f);
    cityAmbience.SetVolume(.12f*(1.f-.95f*outsideBlend)*(1.f-endingFade));
    const int scav=nearby?-1:combat.FindTalkableScav(*player,collisionWorld);
    hud.interactionHint=nearby?"[F] 검문소 초병과 대화":scav>=0?"[F] 스케브에게 검문소 가는 길 묻기":"";
    if(EndingActive()) {
        if(endingCancelRequested || Input::GetKeyDown(GLFW_KEY_ESCAPE)) {
            endingCancelRequested=false;endingPhase=EndingPhase::None;player->StopMovement();
            playerController.SetInputBlocked(false);Input::SetCursorCaptured(true);return true;
        }
        if(endingRetryRequested){endingRetryRequested=false;BeginEndingWalk();}
        if(endingPhase==EndingPhase::Walking) {
            while(!endingPath.Complete() && endingPath.Arrive(player->position)){}
            if(endingPath.Complete()) {player->StopMovement();endingPhase=EndingPhase::Fading;endingFade=0;return true;}
            const auto target=endingPath.Target();auto direction=target-player->position;direction.y=0;
            const float distance=glm::length(direction);const auto previous=player->position;
            player->SetMovement(direction,dt>0?(std::min)(2.f,distance/dt):0.f);player->Update(dt);
            const float progress=glm::length(glm::vec2(player->position.x-previous.x,player->position.z-previous.z));
            endingStalledSeconds=dt>0 && progress<dt*.05f?endingStalledSeconds+dt:0;
            if(endingStalledSeconds>=3.f){player->StopMovement();endingPhase=EndingPhase::Blocked;hideout.message="검문소 통로가 막혔습니다. 장애물을 정리한 뒤 다시 시도하세요.";}
            playerVisual.Update(dt,*player,{false,false,false,false,0,0,false});FollowCamera(camera);
        } else if(endingPhase==EndingPhase::Fading) {
            endingFade=(std::min)(1.f,endingFade+dt/1.5f);
            if(endingFade>=1.f) {endingPhase=EndingPhase::Loading;sceneManager.RequestLoad(std::make_unique<EndingScene>(sceneManager,hideout));}
        }
        return true;
    }
    if(!guardDialogue && (nearby || scav>=0) && lootingCorpse<0 && !rescuePromptOpen && player->vitals.Alive() && Input::IsFocused() && Input::GetKeyDown(GLFW_KEY_F) && !playerController.IsInventoryOpen()) {
        talkingScav=scav;
        if(scav>=0) {
            const auto delta=IndustrialZone::MainCheckpoint().position-player->position;
            const char* direction=std::abs(delta.x)>std::abs(delta.z)?(delta.x>0?"동쪽":"서쪽"):(delta.z>0?"남쪽":"북쪽");
            char line[512]{};
            std::snprintf(line,sizeof(line),"character scav\nname 스케브\nnode entry\n  say 주 검문소는 여기서 %s으로 약 %.0fm 떨어져 있어. 대로를 따라가면 초병이 지키는 검문소가 나와.\n  goto @end\n",direction,glm::length(glm::vec2(delta.x,delta.z)));
            Dialogue::Script script;std::string error;
            if(!script.LoadFromString(line,error)){hideout.message=error;return false;}
            dialogueScripts[4]=std::move(script);
        }
        auto it=dialogueScripts.find(scav>=0?4:3);
        if(it==dialogueScripts.end()) {
            Dialogue::Script script;std::string error;
            if(!script.LoadFromFile(RuntimePaths::Asset("Dialogue/guard.dlg"),error)){hideout.message=error;return false;}
            it=dialogueScripts.emplace(3,std::move(script)).first;
        }
        Dialogue::Context ctx;
        ctx.hasFlag=[this](const std::string& name){return name=="has_pass"?hideout.story.hasPass:hideout.relations.HasFlag(name);};
        if(!dialogue.Start(it->second,std::move(ctx),"entry"))return false;
        guardDialogue=true;player->StopMovement();playerController.SetInputBlocked(true);Input::SetCursorCaptured(false);
        pendingDialogueInput={};return true;
    }
    if(!guardDialogue)return false;
    if(Input::GetKeyDown(GLFW_KEY_ESCAPE))dialogue.Stop();
    else if(pendingDialogueInput.choice>=0)dialogue.Choose(pendingDialogueInput.choice);
    else if(pendingDialogueInput.advance)dialogue.Advance();
    pendingDialogueInput={};
    if(!dialogue.Active()) {
        guardDialogue=false;
        const auto result=dialogue.TakeResult();
        if(talkingScav>=0) {
            talkingScav=-1;
            playerController.SetInputBlocked(false);Input::SetCursorCaptured(true);return true;
        }
        if(result.completed && !result.replay) {
            for(const auto& flag:result.setFlags)hideout.relations.SetFlag(flag);
            hideout.MarkChanged();
        }
        const bool accepted=result.completed && result.followUp==Dialogue::FollowUp::Ending && hideout.story.hasPass;
        if(accepted) {
            hideout.story.checkpointOpen=true;hideout.MarkChanged();
            // Persist the carried state without running extraction rewards twice.
            hideout.vitals=player->vitals;hideout.loadout=player->GetInventory();hideout.clothingMask=player->clothingMask;
            if(!hideout.Flush()){playerController.SetInputBlocked(false);Input::SetCursorCaptured(true);return true;}
            collisionWorld.SetGateEnabled(checkpointGate,false);BeginEndingWalk();
        } else {hideout.Flush();playerController.SetInputBlocked(false);Input::SetCursorCaptured(true);}
    }
    return true;
}

void RaidScene::RenderCheckpointDialogue(int width,int height)
{
    ImGui_ImplOpenGL3_NewFrame();ImGui_ImplGlfw_NewFrame();ImGui::NewFrame();
    if(guardDialogue)pendingDialogueInput=dialogueView.Draw(dialogue,{},Time::deltaTime,[this](float w,float h){
        const auto* scav=talkingScav>=0?&combat.Enemies()[talkingScav]:nullptr;
        auto* visual=scav?scav->visual.get():&checkpointGuardVisual;
        if(scav)scavDialogueBody=scav->body;
        auto* body=scav?&scavDialogueBody:&checkpointGuard;
        dialogueModelPreview={visual,body,&shader,{},
            {w*.3f,0},{w*.4f,h},ImGui::GetIO().DisplayFramebufferScale,false,false};
        const auto forward=BoxCollision::Rotate({0,0,1},body->rotation.y);
        dialogueModelPreview.camera.position=body->position+forward*2.2f+glm::vec3(0,1.3f,0);
        dialogueModelPreview.camera.front=-forward;dialogueModelPreview.camera.up={0,1,0};dialogueModelPreview.camera.fieldOfView=38;
        ImGui::GetWindowDrawList()->AddCallback(HudWidgets::DrawCharacterPreview,&dialogueModelPreview);
        ImGui::GetWindowDrawList()->AddCallback(ImDrawCallback_ResetRenderState,nullptr);
    });
    if(endingPhase==EndingPhase::Blocked) {
        ImGui::SetNextWindowPos({width*.5f,height*.65f},ImGuiCond_Always,{.5f,.5f});
        ImGui::Begin("검문소 통로###CheckpointBlocked",nullptr,ImGuiWindowFlags_AlwaysAutoResize|ImGuiWindowFlags_NoCollapse);
        ImGui::TextWrapped("%s",hideout.message.c_str());
        if(ImGui::Button("경로 다시 확인"))endingRetryRequested=true;
        ImGui::SameLine();if(ImGui::Button("돌아가기 / Esc"))endingCancelRequested=true;ImGui::End();
    }
    if(endingPhase==EndingPhase::Fading || endingPhase==EndingPhase::Loading)
        ImGui::GetForegroundDrawList()->AddRectFilled({0,0},{float(width),float(height)},IM_COL32(0,0,0,static_cast<int>(255.f*endingFade)));
    ImGui::Render();ImGui_ImplOpenGL3_RenderDrawData(ImGui::GetDrawData());
}
