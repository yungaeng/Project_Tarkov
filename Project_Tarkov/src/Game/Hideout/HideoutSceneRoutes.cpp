#include "HideoutScene.h"
#include "GalleryScene.h"
#include "../Raid/RaidScene.h"
#include "../../Scene/SceneManager.h"
#include "../../Graphics/Renderer.h"
#include "../../Core/Input.h"
#include <cstdlib>

void HideoutScene::Init() {
    InitPresentation();EnterHideout();
    char* setting=nullptr;size_t length=0;
    if(_dupenv_s(&setting,&length,"TARKOV_RAID_PORTRAIT")==0 && setting) {
        const bool start=std::string(setting)=="1";std::free(setting);if(start)StartRaid();
    }
}
void HideoutScene::Update(float dt){UpdateHideout(dt);}
void HideoutScene::Render(){
    shader.HotReload();Renderer::BeginFrame();int width=0,height=0;
    glfwGetFramebufferSize(glfwGetCurrentContext(),&width,&height);
    if(width>0 && height>0)RenderHideoutMap(width,height);
}
bool HideoutScene::RequestClose(){
    hud.ApplyPending();auto commands=std::move(pendingHideoutActions);pendingHideoutActions.clear();
    for(auto& command:commands)command();
    hideout.trading.Rollback(tradeSession,hideout);
    if(!tradeSession.buy.empty() || !tradeSession.sell.empty())return false;
    return !hideout.ready || hideout.Flush();
}
void HideoutScene::LoadFailed(const std::string& error){hideout.message=error;raidDoorMessage=error;SetHideoutUi(HideoutUi::Inventory);}
void HideoutScene::Shutdown(){
    pendingHideoutActions.clear();dialogue.Stop();dialoguePortraits.clear();dialoguePortraitVisual.Reset();
    hideoutSwitchNpcVisual.Reset();hideoutMerchantVisual.Reset();hideoutResidentVisuals.clear();hideoutResidentNpcs.clear();
    mapBatches.clear();for(auto& blanket:bedBlankets)blanket.clear();GameplayScene::Shutdown();
}
void HideoutScene::StartRaid()
{
    if (!hideout.ready) return;
    if (!hideout.vitals.Alive()) {
        hideout.message = "건강 탭에서 피격 부위를 치료한 뒤 출격하세요.";
        return;
    }
    hideout.trading.Rollback(tradeSession,hideout);
    if(!tradeSession.buy.empty() || !tradeSession.sell.empty()) {
        hideout.message="거래 대기 물품을 원위치한 뒤 출격하세요.";
        return;
    }
    if(!hideout.Flush())return;
    sceneManager.RequestLoad(std::make_unique<RaidScene>(sceneManager,hideout));
}


void GalleryScene::Init(){HideoutScene::Init();SetHideoutUi(HideoutUi::Gallery);}
void GalleryScene::Update(float dt){
    HideoutScene::Update(dt);
    if(hideoutUi==HideoutUi::None && !dialogue.Active()) {
        if(hideout.Flush())sceneManager.RequestLoad(std::make_unique<HideoutScene>(sceneManager,hideout));
        else SetHideoutUi(HideoutUi::Gallery);
    }
}
