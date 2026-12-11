#include "../../Core/LoadingTimer.h"
#include "../../Core/Time.h"
#include "HideoutScene.h"
#include "GalleryScene.h"
#include "BedCamera.h"
#include "../World/SceneLights.h"
#include "../../Core/WorldClock.h"
#include "../../Core/Logger.h"
#include "../../Core/RuntimePaths.h"
#include "../Raid/RaidResultScene.h"
#include "../World/HideoutMap.h"
#include "../World/HideoutLayout.h"
#include "../Inventory/InventoryCommands.h"
#include <imgui.h>
#include <imgui_impl_glfw.h>
#include <imgui_impl_opengl3.h>
#include "../../Core/Input.h"
#include "../../Scene/SceneManager.h"
#include "../../Graphics/Renderer.h"
#include "../../Graphics/HideoutModels.h"
#include <glm/trigonometric.hpp>
#include <glm/gtc/matrix_transform.hpp>
#include <stdexcept>
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <filesystem>
#include <memory>
#include <random>
#include <utility>
#include <string>
#include <vector>
#include <array>

namespace {
const std::array<const char*,Relationship::PersonCount> DialogueScripts{
    "seoyun","jia","narin"
};

const std::vector<Relationship::EventDef>& HideoutDialogueEvents()
{
    return Relationship::System::Events();
}

struct GiftDefinition {
    const char* key;
    ItemType type;
};

constexpr std::array<GiftDefinition,3> GiftDefinitions{{
    {"Food",ItemType::Food},
    {"Bandage",ItemType::Bandage},
    {"Ammo",ItemType::Ammo}
}};
}

Dialogue::Context HideoutScene::BuildDialogueContext(int profile) const
{
    Dialogue::Context context;
    context.affinity=hideout.relations.Affinity(profile);
    context.hour=WorldClock::Hour();
    context.hasFlag=[this,profile](const std::string& flag) {
        if(flag=="invited")
            return profile>=0 && profile<static_cast<int>(invitedResidents.size()) &&
                invitedResidents[static_cast<std::size_t>(profile)];
        for(const auto& event:HideoutDialogueEvents())if(flag=="seen_"+event.id)
            return (hideout.relations.people[event.person].seenEvents & (1u<<event.bit))!=0;
        return hideout.relations.HasFlag(flag);
    };
    context.dailyAvailable=[this,profile](const std::string& key) {
        return hideout.relations.DailyAvailable(profile,key);
    };
    return context;
}

bool HideoutScene::ApplyDialogueResult(int profile,const Dialogue::Result& result)
{
    if(!result.completed || result.replay)return false;
    auto storage=hideout.storage;auto relations=hideout.relations;
    for(const auto& gift:reservedGifts)if(storage.Count(gift.first)<gift.second || storage.Take(gift.first,gift.second)!=gift.second) {
        hideout.message="선물 물품이 변경되어 대화 결과를 반영하지 않았습니다.";return false;
    }
    for(const auto& effect:result.effects) {
        if(!effect.daily.empty() && !relations.DailyAvailable(profile,effect.daily))continue;
        switch(effect.kind) {
        case Dialogue::Effect::Kind::Affinity:relations.Add(profile,effect.amount,effect.daily.empty()?"dialogue":effect.daily);break;
        case Dialogue::Effect::Kind::SetFlag:relations.SetFlag(effect.key);break;
        case Dialogue::Effect::Kind::UnlockEvent:relations.EvaluateEvents(HideoutDialogueEvents());break;
        }
        if(!effect.daily.empty())relations.MarkDaily(profile,effect.daily);
    }
    if(replayPerson>=0 && replayBit>=0)relations.MarkSeen(replayPerson,replayBit);
    hideout.storage=std::move(storage);hideout.relations=std::move(relations);hideout.MarkChanged();return true;
}

Dialogue::Portrait HideoutScene::LoadDialoguePortrait(int profile,const std::string& face)
{
    if(profile<0 || profile>=static_cast<int>(DialogueScripts.size())) return {};
    const std::string character=DialogueScripts[static_cast<std::size_t>(profile)];
    const bool cg=face.rfind("cg/",0)==0;
    const std::string asset= cg
        ? "Dialogue/CG/"+face.substr(3)+".png"
        : "Dialogue/Portraits/"+character+"_"+face+".png";
    auto found=dialoguePortraits.find(asset);
    if(found==dialoguePortraits.end()) {
        const auto path=RuntimePaths::Asset(asset);
        if(!std::filesystem::exists(path)) {
            dialoguePortraits.emplace(asset,nullptr);
            return {};
        }
        auto texture=std::make_unique<Texture>();
        if(!texture->Load(asset.c_str(),false)) {
            dialoguePortraits.emplace(asset,nullptr);
            return {};
        }
        found=dialoguePortraits.emplace(asset,std::move(texture)).first;
    }
    if(!found->second) return {};
    return {found->second->id,found->second->width,found->second->height};
}

Dialogue::Portrait HideoutScene::GetDialoguePortrait(int profile,const std::string& face) const
{
    if(profile<0 || profile>=static_cast<int>(DialogueScripts.size()))return {};
    const bool cg=face.rfind("cg/",0)==0;
    const std::string asset=cg?"Dialogue/CG/"+face.substr(3)+".png":
        "Dialogue/Portraits/"+std::string(DialogueScripts[profile])+"_"+face+".png";
    const auto found=dialoguePortraits.find(asset);
    if(found==dialoguePortraits.end() || !found->second)return {};
    return {found->second->id,found->second->width,found->second->height};
}

bool HideoutScene::BeginScavDialogue(int profile, bool replay, const std::string& entry)
{
    if(profile<0 || profile>=static_cast<int>(DialogueScripts.size()) ||
        profile>=static_cast<int>(hideout.scavProfiles.size()) ||
        !hideout.scavProfiles[static_cast<std::size_t>(profile)].unlocked) {
        hideout.message="대화를 시작할 수 없는 인물입니다.";
        SetHideoutUi(HideoutUi::None);
        Input::SetCursorCaptured(true);
        return false;
    }
    auto found=dialogueScripts.find(profile);
    if(found==dialogueScripts.end()) {
        Dialogue::Script script;
        std::string error;
        const auto path=RuntimePaths::Asset(
            std::string("Dialogue/")+DialogueScripts[static_cast<std::size_t>(profile)]+".dlg");
        if(!script.LoadFromFile(path,error)) {
            Logger::Error(error);
            hideout.message=error;
            SetHideoutUi(HideoutUi::None);
            Input::SetCursorCaptured(true);
            return false;
        }
        found=dialogueScripts.emplace(profile,std::move(script)).first;
    }
    dialoguePerson=profile;
    dialogueReplay=replay;dialogueCancelled=false;replayPerson=-1;replayBit=-1;
    reservedGifts.clear();
    if(!dialogue.Start(found->second,BuildDialogueContext(profile),entry,replay)) {
        hideout.message=dialogue.LastError();
        dialoguePerson=-1;
        SetHideoutUi(HideoutUi::None);
        Input::SetCursorCaptured(true);
        return false;
    }
    pendingDialogueInput={};
    pendingGiftInput={};
    dialoguePortraits.clear();
    for(const auto& node:found->second.Nodes())
        LoadDialoguePortrait(profile,node.cg.empty()?node.face:"cg/"+node.cg);
    dialoguePortraitBody=Character{};
    dialoguePortraitBody.position={0,0,0};dialoguePortraitBody.rotation.y=0;
    dialoguePortraitBody.clothingMask=hideout.scavProfiles[profile].clothingMask;
    dialoguePortraitBody.scale=hideout.scavProfiles[profile].scale;
    dialoguePortraitVisual.Reset();
    dialoguePortraitVisual.Init(ScavCharacterId(profile),hideout.scavProfiles[profile].appearance);
    dialoguePortraitVisual.Update(0,dialoguePortraitBody,{false,false,false,false,0,0,false});
    player->StopMovement();
    playerController.SetInputBlocked(true);
    Input::SetCursorCaptured(false);
    return true;
}

void HideoutScene::ToggleResidentInvite(int profile)
{
    if(profile<0 || profile>=static_cast<int>(invitedResidents.size()) ||
        profile>=static_cast<int>(hideout.scavProfiles.size())) return;
    const auto it=std::find(hideoutResidentProfiles.begin(),hideoutResidentProfiles.end(),profile);
    if(it==hideoutResidentProfiles.end()) return;
    const auto index=static_cast<std::size_t>(it-hideoutResidentProfiles.begin());
    if(index>=hideoutResidentRooms.size() || index>=hideoutResidentNpcs.size()) return;
    invitedResidents[static_cast<std::size_t>(profile)]=!invitedResidents[static_cast<std::size_t>(profile)];
    const int room=invitedResidents[static_cast<std::size_t>(profile)]
        ? 0 : hideout.scavProfiles[static_cast<std::size_t>(profile)].assignedRoom;
    hideoutResidentRooms[index]=room;
    auto& npc=*hideoutResidentNpcs[index];
    npc.position={room*6.f+2.f+profile*.8f,0.f,-4.f};
    npc.StopMovement();
    residentWalks[index]={{},1.5f,false};
}

void HideoutScene::FinishScavDialogue(Dialogue::Result result)
{
    const int profile=dialoguePerson;
    if(dialogueReplay) {
        dialogueReplay=false;dialoguePerson=-1;dialoguePortraits.clear();reservedGifts.clear();
        pendingDialogueInput={};pendingGiftInput={};
        SetHideoutUi(HideoutUi::Gallery);return;
    }
    const bool applied=!dialogueCancelled && ApplyDialogueResult(profile,result);
    const auto followUp=applied?result.followUp:Dialogue::FollowUp::None;
    reservedGifts.clear();replayPerson=-1;replayBit=-1;
    bool keepQuestOpen=followUp==Dialogue::FollowUp::Quest;
    switch(followUp) {
    case Dialogue::FollowUp::Quest:
        scavQuestPanelOpen=true;
        break;
    case Dialogue::FollowUp::Invite:
        ToggleResidentInvite(profile);
        break;
    case Dialogue::FollowUp::Switch:
        if(hideout.SelectScav(profile)) {
            player->appearance=hideout.appearance;
            player->characterId=hideout.ActiveCharacterId();
            player->scale=hideout.activeScale;
            player->clothingMask=hideout.clothingMask;
            player->GetInventory()=hideout.loadout;
            playerVisual.Reset();
            playerVisual.Init(hideout.ActiveCharacterId(),hideout.appearance);
            ConfigureHideoutSwitchNpc();
        }
        break;
    case Dialogue::FollowUp::Ending:
        hideout.message="이야기가 완료되었습니다.";
        break;
    case Dialogue::FollowUp::None:
        break;
    }
    if(applied) {
        hideout.relations.EvaluateEvents(HideoutDialogueEvents());
        if(!hideout.Save()) hideout.message="대화 상태를 저장하지 못했습니다: "+hideout.message;
    }
    dialoguePortraits.clear();
    pendingDialogueInput={};
    pendingGiftInput={};
    playerController.SetInputBlocked(false);
    Input::SetCursorCaptured(!keepQuestOpen);
    if(!keepQuestOpen) {
        dialoguePerson=-1;
        SetHideoutUi(HideoutUi::None);
    }
}

void HideoutScene::UpdateDialogue()
{
    if(!dialogue.Active()) return;
    if(Input::GetKeyDown(GLFW_KEY_ESCAPE)) {
        if(dialogue.WaitingForGift()) {
            dialogue.GiftChosen("","");
            return;
        }
        dialogueCancelled=true;dialogue.Stop();
        FinishScavDialogue(dialogue.TakeResult());
        return;
    }
    if(dialogue.WaitingForGift()) {
        if(pendingGiftInput.cancelled) dialogue.GiftChosen("","");
        else if(pendingGiftInput.chosen && pendingGiftInput.index>=0 &&
            pendingGiftInput.index<static_cast<int>(GiftDefinitions.size())) {
            const auto& gift=GiftDefinitions[static_cast<std::size_t>(pendingGiftInput.index)];
            if(hideout.storage.Count(gift.type)>reservedGifts[gift.type]) {
                ++reservedGifts[gift.type];dialogue.GiftChosen(gift.key,GetItemDefinition(gift.type).name);
            }
            else
                dialogue.GiftChosen("","");
        }
        pendingGiftInput={};
    } else if(pendingDialogueInput.choice>=0) {
        dialogue.Choose(pendingDialogueInput.choice);
        pendingDialogueInput={};
    } else if(pendingDialogueInput.advance) {
        dialogue.Advance();
        pendingDialogueInput={};
    }
    if(!dialogueReplay && dialogue.Current()) {
        for(const auto& event:HideoutDialogueEvents())
            if(event.person==dialoguePerson && event.node==dialogue.Current()->id && hideout.relations.IsUnlocked(event.person,event.bit)) {
                replayPerson=event.person;replayBit=event.bit;
            }
    }
    if(!dialogue.Active()) FinishScavDialogue(dialogue.TakeResult());
}

void HideoutScene::ApplyScavQuestAction()
{
    if(!scavQuestPanelOpen) return;
    const auto action=pendingScavQuestAction;
    pendingScavQuestAction=RaidHud::ScavQuestAction::None;
    if(action==RaidHud::ScavQuestAction::Close) {
        scavQuestPanelOpen=false;
        dialoguePerson=-1;
        SetHideoutUi(HideoutUi::None);
        Input::SetCursorCaptured(true);
        return;
    }
    const int questId=401+dialoguePerson;
    switch(action) {
    case RaidHud::ScavQuestAction::Accept:
        hideout.trading.AcceptQuest(questId,hideout);
        break;
    case RaidHud::ScavQuestAction::Deliver:
        hideout.trading.DeliverQuest(questId,hideout);
        break;
    case RaidHud::ScavQuestAction::Complete:
        hideout.trading.CompleteQuest(questId,hideout);
        break;
    default:
        break;
    }
}

void HideoutScene::RebuildHideout(int)
{
    HideoutMap::Build(collisionWorld,mapBatches,hideout.AvailableRoomCount(),hideout.rescuedRoomMask,-2,false);
    worldMaterials.Prepare(mapBatches);
    for(int room=0;room<4;++room) {
        roomGates[room]=collisionWorld.AddGate({{room*6.f+2.05f,0,-.12f},{room*6.f+3.95f,2.6f,.12f}},hideout.story.rooms[room].locked);
        appliedRoomLocks[room]=hideout.story.rooms[room].locked;
        bedBlankets[room].clear();
        if(room>=Hideout::InitialRoomCount && !hideout.HasRescuedSurvivor(room))continue;
        if(HideoutModels::Available())HideoutModels::AppendBlanket(bedBlankets[room],room);
        else {
            std::vector<WorldGeometry::Block> blankets;HideoutLayout::AppendBlanket(room,blankets);
            WorldGeometry::Bake(blankets,bedBlankets[room]);
        }
        worldMaterials.Prepare(bedBlankets[room]);
    }
    cachedBedRoom=-1;
    collisionWorld.BuildIndex();
}

void HideoutScene::EnterHideout()
{
    sceneManager.RunLoading([this] { LoadHideout(); }, [this] { Render(); });
}

void HideoutScene::LoadHideout()
{
    LoadingTimer loadingTimer("Enter hideout");
    if (!hideout.floorLoot.WorldItems().empty()) hideout.floorLoot.PrepareAssets();
    // Recover legacy zero-water incapacitated profiles without clearing ordinary injuries.
    if (hideout.vitals.Hydration() <= 0.f && !hideout.vitals.Alive()) {
        auto body=hideout.vitals.BodyHealth();
        for (float& health : body) health=(std::max)(health,51.f);
        hideout.vitals.Restore(body,100.f,hideout.vitals.Stamina());
    }
    hideout.vitals.RefillHydration();
    hideout.deferredWrites=true;
    observedClockDay=WorldClock::Day();
    syncedInventoryRevision=~std::uint64_t(0);
    lastHideoutSave=WorldClock::elapsed;lastRelationshipTime=WorldClock::elapsed;
    RebuildHideout();
    player = std::make_unique<Player>();
    player->SetCollisionWorld(&collisionWorld);
    player->position = {3,0,2};
    player->appearance = hideout.appearance;
    player->characterId = hideout.ActiveCharacterId();
    player->scale = hideout.activeScale;
    player->clothingMask = hideout.clothingMask;
    // Allow walking to medical care even when the saved profile needs healing.
    playerVisual.Reset();
    playerVisual.Init(hideout.ActiveCharacterId(),hideout.appearance);
    ConfigureHideoutSwitchNpc();
    hideoutMerchant.position={28.5f,0.f,2.7f};
    hideoutMerchant.rotation.y=-90.f;
    hideoutMerchant.clothingMask=ClothingBit(ItemType::Shirt)|ClothingBit(ItemType::Trousers)|ClothingBit(ItemType::Boots);
    hideoutMerchantVisual.Init(PlayerAppearance::Male,"Models/Player/GoldenMerchant/");
    CharacterVisualState merchantState;
    merchantState.hasWeapon=false;
    hideoutMerchantVisual.Update(0,hideoutMerchant,merchantState);
    playerController.Reset();
    camera = Camera{};
    if(hideoutUi==HideoutUi::Inventory) SetHideoutUi(HideoutUi::None);
    if(hideoutUi==HideoutUi::Storage) SetHideoutUi(HideoutUi::None);
    if(hideoutUi==HideoutUi::Trade) SetHideoutUi(HideoutUi::None);
    if(hideoutUi==HideoutUi::ExitMenu) SetHideoutUi(HideoutUi::None);
    SetHideoutUi(HideoutUi::None);hideoutZone=0;
    hideoutPromptRoom = -1;
    hideoutPromptProfile = -1;
    hideoutNearbyScav = -1;
    hideoutBedPoseActive=false;
    hideoutBedPoseMessage.clear();
    if(hideoutUi==HideoutUi::Bed)SetHideoutUi(HideoutUi::None);
    hideoutBedScavMoved=false;
    hideoutBedScavProfile=-1;
    hideoutBedSelectionRoom=-1;
    hideoutBedTestPrompt=false;
    hideoutInteraction={};
    hideoutCameraInRoom = false;
    hideoutCameraModelHidden = false;
    hideoutCameraBlend = 0.f;
    deployRequested = false;
    raidDoorMessage.clear();
    playerVisual.Update(0, *player, {false,false,false,false,0,0,false});
    cameraController.Follow(camera,*player);
    camera.position=collisionWorld.ConstrainCamera(
        player->position+glm::vec3(0,player->GetEyeHeight(),0),camera.position);
    Time::Init();
}

void HideoutScene::ConfigureHideoutSwitchNpc()
{
    hideoutSwitchNpcAppearance = hideout.appearance == PlayerAppearance::Female
        ? PlayerAppearance::Male : PlayerAppearance::Female;
    hideoutSwitchNpc.position = {
        hideoutSwitchNpcAppearance == PlayerAppearance::Female ? 9.f : 3.f, 0.f, -4.5f
    };
    hideoutSwitchNpcVisual.Reset();
    const bool switchingToPmc=hideoutSwitchNpcAppearance==PlayerAppearance::Male;
    hideoutSwitchNpc.clothingMask=switchingToPmc ? hideout.pmcProfile.clothingMask : hideout.scavProfiles[0].clothingMask;
    hideoutSwitchNpc.scale=switchingToPmc ? hideout.pmcProfile.scale : hideout.scavProfiles[0].scale;
    hideoutSwitchNpcVisual.Init(switchingToPmc ? CharacterId::KoreanSurvivor : CharacterId::CombatMedic,hideoutSwitchNpcAppearance);
    CharacterVisualState npcState;
    npcState.hasWeapon = false;
    hideoutSwitchNpcVisual.Update(0, hideoutSwitchNpc, npcState);
    hideoutResidentNpcs.clear();
    hideoutResidentVisuals.clear();
    hideoutResidentRooms.clear();
    hideoutResidentProfiles.clear();
    residentWalks.clear();
    invitedResidents.resize(hideout.scavProfiles.size());
    for (int profile=0;profile<static_cast<int>(hideout.scavProfiles.size());++profile) {
        const auto& state=hideout.scavProfiles[profile];
        if(!state.unlocked){invitedResidents[profile]=false;continue;}
        if (hideout.appearance==PlayerAppearance::Female && profile==hideout.activeScav) continue;
        const int room=invitedResidents[profile] ? 0 : state.assignedRoom;
        auto resident=std::make_unique<Character>();
        resident->SetCollisionWorld(&collisionWorld);
        residentWalks.push_back({{},1.f+profile*.7f,false});
        resident->clothingMask=state.clothingMask;
        resident->scale=state.scale;
        resident->position=room>=0 ? glm::vec3(room*6.f+3.f,0.f,-4.5f)
            : glm::vec3(20.f+profile*.8f,0.f,-2.2f);
        auto visual=std::make_unique<CharacterVisual>();
        visual->Init(ScavCharacterId(profile),state.appearance);
        visual->Update(0,*resident,npcState);
        hideoutResidentNpcs.push_back(std::move(resident));
        hideoutResidentVisuals.push_back(std::move(visual));
        hideoutResidentRooms.push_back(room);
        hideoutResidentProfiles.push_back(profile);
    }
}

std::vector<int> HideoutScene::HideoutBedScavProfiles() const
{
    std::vector<int> profiles;
    for (std::size_t i=0;i<hideoutResidentProfiles.size();++i) {
        const int profile=hideoutResidentProfiles[i];
        if (profile<0 || profile>=static_cast<int>(hideout.scavProfiles.size())) continue;
        const int room=hideoutResidentRooms[i];
        if (!hideout.scavProfiles[profile].unlocked || room<1 || room>=Hideout::HideoutRoomCount) continue;
        profiles.push_back(profile);
    }
    return profiles;
}

Character* HideoutScene::HideoutBedTarget()
{
    if (hideoutBedScavProfile>=0) {
        for (std::size_t i=0;i<hideoutResidentProfiles.size();++i)
            if (hideoutResidentProfiles[i]==hideoutBedScavProfile) return hideoutResidentNpcs[i].get();
        return nullptr;
    }
    return &hideoutSwitchNpc;
}

CharacterVisual* HideoutScene::HideoutBedTargetVisual()
{
    if (hideoutBedScavProfile>=0) {
        for (std::size_t i=0;i<hideoutResidentProfiles.size();++i)
            if (hideoutResidentProfiles[i]==hideoutBedScavProfile) return hideoutResidentVisuals[i].get();
        return nullptr;
    }
    return &hideoutSwitchNpcVisual;
}

void HideoutScene::BeginHideoutBedPoseTest(int room, int scavProfile)
{
    if (!player || room<0 || room>=Hideout::HideoutRoomCount ||
        (room>=Hideout::InitialRoomCount && !hideout.HasRescuedSurvivor(room))) return;
    if (scavProfile>=0) {
        const auto profiles=HideoutBedScavProfiles();
        if (std::find(profiles.begin(),profiles.end(),scavProfile)==profiles.end()) return;
    }
    hideoutBedBeforePlayerPosition=player->position;
    hideoutBedPoseMessage.clear();
    hideoutBedBeforePlayerRotation=player->rotation.y;
    hideoutBedBeforeNpcPosition=hideoutSwitchNpc.position;
    hideoutBedBeforeNpcRotation=hideoutSwitchNpc.rotation.y;
    hideoutBedBeforeCamera=camera;
    hideoutBedTestRoom=room;
    hideoutBedScavProfile=scavProfile;
    if(hideoutUi==HideoutUi::Bed)SetHideoutUi(HideoutUi::None);
    hideoutBedSelectionRoom=-1;
    // Mattress top: .58 + (.20 * .9) / 2.
    const glm::vec3 bedPosition=HideoutLayout::Anchor(room,"bed")+glm::vec3(0,.67f,0);
    hideoutBedNpcMoved=scavProfile<0;
    hideoutBedScavMoved=scavProfile>=0;
    if (hideoutBedScavMoved) {
        auto* target=HideoutBedTarget();
        auto* visual=HideoutBedTargetVisual();
        if (!target || !visual) return;
        hideoutBedBeforeScavPosition=target->position;
        hideoutBedBeforeScavRotation=target->rotation.y;
        target->position=bedPosition;
        target->rotation.y=0.f;
        CharacterVisualState targetState;
        targetState.dead=room!=1;
        targetState.scriptedCorpsePose=room!=1;
        targetState.hasWeapon=false;
        visual->SetRoomTwoLootPose(room==1?1:(room>=2?room+3:0));
        if (room==1) {
            target->position.z-=.25f;
            target->rotation.y=180.f;
        }
        visual->Update(room==0?10.f:0.f,*target,targetState);
        if (room==0) visual->CenterDeathPoseOnSurface(*target,bedPosition);
    } else if (hideoutBedNpcMoved) {
        hideoutSwitchNpc.position=bedPosition;
        hideoutSwitchNpc.rotation.y=0.f;
        CharacterVisualState npcState;
        npcState.dead=room != 1;
        npcState.scriptedCorpsePose=room != 1;
        hideoutSwitchNpcVisual.SetRoomTwoLootPose(room == 1 ? 1 : (room >= 2 ? room + 3 : 0));
        if (room == 1) {
            hideoutSwitchNpc.position.z -= .25f;
            hideoutSwitchNpc.rotation.y = 180.f;
        }
        // Only room 1 uses the raid death fit; rooms 3/4 have Blender-authored targets.
        hideoutSwitchNpcVisual.Update(room == 0 ? 10.f : 0.f,hideoutSwitchNpc,npcState);
        if (room == 0) hideoutSwitchNpcVisual.CenterDeathPoseOnSurface(hideoutSwitchNpc,bedPosition);
    }

    playerVisual.SetLootPreview(false);
    playerVisual.SetHideoutKneelPose(false);
    player->SetLooting(false);
    playerVisual.Update(0,*player,{false,false,false,false,0,0,false});
    hideoutBedPoseElapsed=0.f;
    hideoutBedPoseLooting=false;
    hideoutBedCorpseAligned=false;
    hideoutCameraInRoom=false;
    hideoutCameraModelHidden=false;
    hideoutCameraBlend=0.f;
    hideoutBedPoseActive=true;
    PrepareBedVisual(room);
    BeginHideoutBedLooting();
    if (hideoutBedPoseActive) hideoutBedTestPrompt=false;
    Input::SetCursorCaptured(true);
}

void HideoutScene::BeginHideoutBedLooting()
{
    const glm::vec3 bedPosition=HideoutLayout::Anchor(hideoutBedTestRoom,"bed")+glm::vec3(0,.67f,0);
    auto* target=HideoutBedTarget();
    auto* targetVisual=HideoutBedTargetVisual();
    if (!target || !targetVisual) return;
    auto finish = [&] {
        const auto origin = player->position;
        const auto supports = playerVisual.FarmingSupports(*player);
        const auto supported = [&](const glm::vec3& candidate) {
            const auto shift = candidate-origin;
            for (auto point : supports) {
                point += shift;
                if (std::abs(point.x-bedPosition.x) > .69f || std::abs(point.z-bedPosition.z) > 1.03f) return false;
            }
            return true;
        };
        if (!playerVisual.BeginFarmingPair(*player,*target,*targetVisual,supported)) {
            EndHideoutBedPoseTest();
            hideoutBedPoseMessage="파밍 대상의 자세를 준비할 수 없습니다.";
            hideoutBedTestPrompt=true;
            return;
        }
        hideoutBedPoseLooting=true;
    };
    if (hideoutBedTestRoom == 1) {
        player->position = bedPosition + glm::vec3(0,0,.1f);
        player->rotation.y = 180.f;
        player->SetLooting(true);
        playerVisual.SetRoomTwoLootPose(2);
        playerVisual.Update(0,*player,{false,false,false,false,0,0,false});
        playerVisual.FitRoomTwoLootHands(*player,*target,*targetVisual);
        finish();
        return;
    }
    if (hideoutBedTestRoom == 2) {
        player->position = bedPosition;
        player->rotation.y = 180.f;
        player->SetLooting(true);
        playerVisual.SetRoomTwoLootPose(3);
        playerVisual.Update(0,*player,{false,false,false,false,0,0,false});
        finish();
        return;
    }
    if (hideoutBedTestRoom == 3) {
        player->position = bedPosition;
        player->rotation.y = 180.f;
        player->SetLooting(true);
        playerVisual.SetRoomTwoLootPose(4);
        playerVisual.Update(0,*player,{false,false,false,false,0,0,false});
        finish();
        return;
    }
    const auto placementClear=[&](const glm::vec3& candidate,float,
        const std::array<glm::vec3,4>& supports) {
        const float bedLeft=bedPosition.x-.69f,bedRight=bedPosition.x+.69f;
        const float bedFront=bedPosition.z-1.03f,bedBack=bedPosition.z+1.03f;
        if (candidate.x<bedLeft||candidate.x>bedRight||
            candidate.z<bedFront||candidate.z>bedBack) return false;
        for (const auto& support:supports)
            if (support.x<bedLeft||support.x>bedRight||
                support.z<bedFront||support.z>bedBack) return false;
        return true;
    };
    // Keep the raid facing direction and fitted hand targets together.
    // Moving the actor after fitting would move its hands off the corpse.
    player->position=playerVisual.FitLootPose(*player,*target,
        *targetVisual,placementClear,180.f,bedPosition.y);
    player->rotation.y=playerVisual.FittedLootYaw();
    player->SetLooting(true);
    playerVisual.Update(0,*player,{false,false,false,false,0,0,false});
    finish();
}

void HideoutScene::EndHideoutBedPoseTest()
{
    if (!hideoutBedPoseActive || !player) return;
    playerVisual.SetFarmingPresentation(false);
    if (auto* targetVisual=HideoutBedTargetVisual()) targetVisual->SetFarmingPresentation(false);
    player->SetLooting(false);
    playerVisual.SetRoomTwoLootPose(0);
    player->position=hideoutBedBeforePlayerPosition;
    player->rotation.y=hideoutBedBeforePlayerRotation;
    if (hideoutBedNpcMoved) {
        hideoutSwitchNpc.position=hideoutBedBeforeNpcPosition;
        hideoutSwitchNpc.rotation.y=hideoutBedBeforeNpcRotation;
        hideoutSwitchNpcVisual.Reset();
        hideoutSwitchNpcVisual.Init(hideoutSwitchNpcAppearance);
        CharacterVisualState npcState;
        hideoutSwitchNpcVisual.Update(0,hideoutSwitchNpc,npcState);
    }
    if (hideoutBedScavMoved) {
        if (auto* target=HideoutBedTarget()) {
            target->position=hideoutBedBeforeScavPosition;
            target->rotation.y=hideoutBedBeforeScavRotation;
        }
        if (auto* visual=HideoutBedTargetVisual()) {
            visual->Reset();
            visual->Init(ScavCharacterId(hideoutBedScavProfile),hideout.scavProfiles[hideoutBedScavProfile].appearance);
            CharacterVisualState scavState;
            scavState.hasWeapon=false;
            if (auto* target=HideoutBedTarget()) visual->Update(0,*target,scavState);
        }
    }
    hideoutBedNpcMoved=false;
    hideoutBedScavMoved=false;
    hideoutBedScavProfile=-1;
    if(hideoutUi==HideoutUi::Bed)SetHideoutUi(HideoutUi::None);
    hideoutBedSelectionRoom=-1;
    hideoutBedTestRoom=-1;
    hideoutBedPoseElapsed=0.f;
    hideoutBedPoseLooting=false;
    hideoutBedCorpseAligned=false;
    playerVisual.SetLootPreview(false);
    playerVisual.SetHideoutKneelPose(false);
    hideoutBedPoseActive=false;
    hideoutBedTestPrompt=false;
    hideoutCameraInRoom=false;
    hideoutCameraModelHidden=false;
    hideoutCameraBlend=0.f;
    PrepareBedVisual(-1);
    camera=hideoutBedBeforeCamera;
    Input::SetCursorCaptured(true);
}

void HideoutScene::UpdateHideout(float dt)
{
    dt = std::clamp(std::isfinite(dt) ? dt : 0.f, 0.f, .1f);
    UpdateHideoutServices(dt);
    if(!hideout.ready) {
        if(newGameRequested) {
            newGameRequested=false;
            if(hideout.StartNewGame())EnterHideout();
            return;
        }
        if(pendingRecoveryBackup>=0) {
            const auto backup=static_cast<std::size_t>(pendingRecoveryBackup);
            pendingRecoveryBackup=-1;
            if(hideout.RestoreBackup(backup)) EnterHideout();
        }
        return;
    }
    if(sleepRequested) {
        sleepRequested=false;
        if(hideoutUi==HideoutUi::Bed)SetHideoutUi(HideoutUi::None);
        hideoutBedSelectionRoom=-1;
        WorldClock::SleepUntilMorning();
        lastRelationshipTime=WorldClock::elapsed;togetherElapsed.fill(0);
        hideout.AdvanceStoryDay();
        observedClockDay=WorldClock::Day();
        hideout.relations.EvaluateEvents(HideoutDialogueEvents());
        hideout.Save();
        Input::SetCursorCaptured(true);
        return;
    }
    if(dialogue.Active()) {
        player->StopMovement();
        UpdateDialogue();
        return;
    }
    if(scavQuestPanelOpen) {
        player->StopMovement();
        if(Input::GetKeyDown(GLFW_KEY_ESCAPE)) {
            pendingScavQuestAction=RaidHud::ScavQuestAction::Close;
        }
        ApplyScavQuestAction();
        return;
    }
    if((hideoutUi==HideoutUi::Dialogue) && dialoguePerson<0) {
        BeginScavDialogue(hideoutPromptProfile);
        return;
    }
    if(hideoutUi==HideoutUi::Board || hideoutUi==HideoutUi::Gallery)return;
    if ((hideoutUi==HideoutUi::Bed)) {
        if (Input::GetKeyDown(GLFW_KEY_ESCAPE)) {
            if(hideoutUi==HideoutUi::Bed)SetHideoutUi(HideoutUi::None);
            hideoutBedSelectionRoom=-1;
            Input::SetCursorCaptured(true);
        }
        return;
    }
    if (hideoutBedPoseActive) {
        if (Input::GetKeyDown(GLFW_KEY_F)||Input::GetKeyDown(GLFW_KEY_ESCAPE)) {
            EndHideoutBedPoseTest();
            return;
        }
        player->StopMovement();
        hideoutBedPoseElapsed+=dt;
        CharacterVisualState npcState;
        npcState.dead=hideoutBedTestRoom != 1;
        npcState.scriptedCorpsePose=hideoutBedTestRoom != 1;
        npcState.hasWeapon=false;
        auto* target=HideoutBedTarget();
        auto* targetVisual=HideoutBedTargetVisual();
        if (target && targetVisual) targetVisual->Update(dt,*target,npcState);
        playerVisual.Update(dt,*player,{false,false,false,false,0,0,false});
        // Grips constrain the hands after the waist-only animation; there is no search gesture.
        if (!target || !targetVisual || !playerVisual.UpdateFarmingPair(*player,*target,*targetVisual)) {
            EndHideoutBedPoseTest();
            hideoutBedPoseMessage="파밍 대상을 확인할 수 없어 자세를 종료했습니다.";
            hideoutBedTestPrompt=true;
            return;
        }
        camera=BedInspectionCamera(collisionWorld,HideoutLayout::Anchor(hideoutBedTestRoom,"bed"));
        return;
    }
    if (deployRequested) {
        deployRequested=false;
        StartRaid();
        raidDoorMessage=hideout.message;
        return;
    }
    if ((hideoutUi==HideoutUi::ExitMenu)) {
        if (Input::GetKeyDown(GLFW_KEY_ESCAPE)) {
            if(hud.HandlePauseEscape()) return;
            SetHideoutUi(previousHideoutUi);
        }
        return;
    }
    if ((hideoutUi==HideoutUi::Trade)) {
        if (Input::GetKeyDown(GLFW_KEY_ESCAPE) || Input::GetKeyDown(GLFW_KEY_F)) {
            hideout.trading.Rollback(tradeSession,hideout);
            tradeSession.open=false;
            if(hideoutUi==HideoutUi::Trade) SetHideoutUi(HideoutUi::None);
            Input::SetCursorCaptured(!(hideoutUi==HideoutUi::Trade));
        }
        return;
    }
    if ((hideoutUi==HideoutUi::Inventory)||(hideoutUi==HideoutUi::Storage)) {
        if (Input::GetKeyDown(GLFW_KEY_ESCAPE)) {
            SetHideoutUi(HideoutUi::ExitMenu);
            Input::SetCursorCaptured(false);
        } else if (Input::GetKeyDown(GLFW_KEY_F) || Input::GetKeyDown(GLFW_KEY_TAB)) {
            if(hideoutUi==HideoutUi::Inventory) SetHideoutUi(HideoutUi::None);
            if(hideoutUi==HideoutUi::Storage) SetHideoutUi(HideoutUi::None);
            hud.CloseStoredContainer();
            player->appearance = hideout.appearance;
            player->clothingMask = hideout.clothingMask;
            Input::SetCursorCaptured(true);
        }
        return;
    }
    if ((hideoutUi!=HideoutUi::None)) {
        if (Input::GetKeyDown(GLFW_KEY_ESCAPE)) {
            SetHideoutUi(HideoutUi::None);
            Input::SetCursorCaptured(true);
        }
        return;
    }
    if (Input::IsFocused() && Input::GetKeyDown(GLFW_KEY_TAB)) {
        SetHideoutUi(HideoutUi::Inventory);
        if(hideoutUi==HideoutUi::Storage) SetHideoutUi(HideoutUi::None);
        hud.SetHideoutHealthTab(false);
        player->StopMovement();
        player->SetSprinting(false);
        Input::SetCursorCaptured(false);
        return;
    }
    if (Input::GetKeyDown(GLFW_KEY_ESCAPE)) {
        SetHideoutUi(HideoutUi::ExitMenu);
        player->StopMovement();
        Input::SetCursorCaptured(false);
        return;
    }
#ifdef _DEBUG
    if (Input::GetKeyDown(GLFW_KEY_Y) &&
        hideout.HasRescuedSurvivor(Hideout::InitialRoomCount) &&
        hideout.ChangeAppearance(hideout.appearance,Hideout::InitialRoomCount)) {
        RebuildHideout();
        ConfigureHideoutSwitchNpc();
        return;
    }
#endif
    if (Input::IsFocused()) cameraController.Rotate(camera, Input::GetMouseDelta());
    playerController.UpdateMovement(*player, camera);
    player->Update(dt);
    UpdatePlayerAudio(dt,GameSound::StepHard);
    playerVisual.Update(dt, *player, {false,false,false,false,0,0,false});
    CharacterVisualState npcState;
    npcState.hasWeapon = false;
    hideoutSwitchNpcVisual.Update(dt, hideoutSwitchNpc, npcState);
    hideoutMerchantVisual.Update(dt,hideoutMerchant,npcState);
    static std::mt19937 wanderRandom{std::random_device{}()};
    for (std::size_t i=0;i<hideoutResidentNpcs.size();++i) {
        auto& npc=*hideoutResidentNpcs[i];
        auto& walk=residentWalks[i];
        const int room=hideoutResidentRooms[i];
        if(room>=0 && hideout.story.rooms[room].locked) {npc.StopMovement();walk.walking=false;}
        if (room>=0 && !hideout.story.rooms[room].locked && dt>0.f) {
            walk.wait-=dt;
            if (!walk.walking && walk.wait<=0.f) {
                walk.target={room*6.f+std::uniform_real_distribution<float>(.9f,5.1f)(wanderRandom),
                    npc.position.y,std::uniform_real_distribution<float>(-6.8f,-1.3f)(wanderRandom)};
                walk.walking=collisionWorld.CanOccupy(walk.target,npc.GetSettings().bodyRadius,npc.GetBodyHeight());
                walk.wait=.5f;
            }
            if (walk.walking) {
                auto delta=walk.target-npc.position;
                delta.y=0.f;
                npc.SetMovement(delta,(std::min)(.85f,glm::length(delta)/dt));
            } else npc.StopMovement();
            npc.Update(dt);
            if (walk.walking && (glm::distance(npc.position,walk.target)<.12f || npc.GetMoveSpeed()<.1f)) {
                walk.walking=false;
                walk.wait=std::uniform_real_distribution<float>(1.5f,4.5f)(wanderRandom);
                npc.StopMovement();
            }
        }
        hideoutResidentVisuals[i]->Update(dt,npc,npcState);
    }
    const auto p = player->position;
    const float roomRight=hideout.AvailableRoomCount()*6.f;
    // Use hysteresis at the doorway so small movements do not toggle the view.
    if (!hideoutCameraInRoom && p.x > .2f && p.x < roomRight-.2f && p.z < -.65f && p.z > -7.5f)
        hideoutCameraInRoom = true;
    else if (hideoutCameraInRoom &&
        (p.x < -.2f || p.x > roomRight+.2f || p.z > .15f || p.z < -7.8f))
        hideoutCameraInRoom = false;
    const float cameraTarget = hideoutCameraInRoom ? 1.f : 0.f;
    hideoutCameraBlend += std::clamp(cameraTarget - hideoutCameraBlend,
        -dt / .7f, dt / .7f);
    const float cameraEase = hideoutCameraBlend * hideoutCameraBlend *
        (3.f - 2.f * hideoutCameraBlend);
    const auto previousCameraPosition = camera.position;
    cameraController.Follow(camera, *player);
    const auto thirdPersonCameraPosition = camera.position;
    const auto desiredCameraPosition = glm::mix(thirdPersonCameraPosition,
        playerVisual.FirstPersonCameraPosition(*player), cameraEase);
    camera.position = hideoutCameraBlend == 0.f ? thirdPersonCameraPosition :
        glm::mix(previousCameraPosition, desiredCameraPosition, 1.f - std::exp(-dt * 10.f));
    const auto cameraFocus=p+glm::vec3(0,player->GetEyeHeight(),0);
    camera.position=collisionWorld.ConstrainCamera(cameraFocus,camera.position);
    if (!hideoutCameraModelHidden && (hideoutCameraBlend >= .98f ||
        glm::length(camera.position-cameraFocus)<.6f))
        hideoutCameraModelHidden = true;
    else if (hideoutCameraModelHidden && hideoutCameraBlend <= .02f &&
        glm::length(camera.position-cameraFocus)>=.6f)
        hideoutCameraModelHidden = false;
    if(syncedInventoryRevision!=hideout.revision) {
        player->GetInventory()=hideout.loadout;
        player->clothingMask=hideout.clothingMask;
        syncedInventoryRevision=hideout.revision;
    }
    hideout.floorLoot.Update(dt,*player,camera,collisionWorld,Input::IsFocused(),false);
    if ((hideoutUi==HideoutUi::None) && hideout.floorLoot.Target() && Input::GetKeyDown(GLFW_KEY_F)) {
        const auto id=hideout.floorLoot.Target()->stack.id;
        hideout.TakeFromFloor({InventoryCommands::Action::Move,{3,id},0},*player,collisionWorld);
        return;
    }
    const int zone=HideoutMap::AtRaidDoor(p)?1:0;
    if (Input::IsFocused() && ((zone && zone!=hideoutZone) ||
        (HideoutMap::NearRaidDoor(p) && Input::GetKeyDown(GLFW_KEY_F)))) {
        hideoutZone=zone;
        player->StopMovement();
        player->SetSprinting(false);
        SetHideoutUi(HideoutUi::Deploy);
        raidDoorMessage.clear();
        Input::SetCursorCaptured(false);
        return;
    }
    hideoutZone=zone;
    constexpr float npcInteractionRadius=1.2f;
    float nearestNpcDistance=npcInteractionRadius*npcInteractionRadius;
    bool nearSwitchNpc=false;
    hideoutPromptProfile=-1;
    hideoutNearbyScav=-1;
    PlayerAppearance interactionAppearance=hideoutSwitchNpcAppearance;
    int interactionRoom=-1;
    std::size_t interactionResident=0;
    const float npcDx=p.x-hideoutSwitchNpc.position.x,npcDz=p.z-hideoutSwitchNpc.position.z;
    const float baseNpcDistance=npcDx*npcDx+npcDz*npcDz;
    if (hideoutSwitchNpcAppearance==PlayerAppearance::Male && baseNpcDistance<nearestNpcDistance) {
        nearestNpcDistance=baseNpcDistance;
        nearSwitchNpc=true;
    }
    for (std::size_t i=0;i<hideoutResidentNpcs.size();++i) {
        const auto& resident=hideoutResidentNpcs[i];
        const int residentRoom=hideoutResidentRooms[i];
        if(residentRoom>=0 && hideout.story.rooms[residentRoom].locked)continue;
        const float dx=p.x-resident->position.x,dz=p.z-resident->position.z;
        const float distance=dx*dx+dz*dz;
        if (distance<nearestNpcDistance) {
            nearestNpcDistance=distance;
            nearSwitchNpc=true;
            interactionAppearance=PlayerAppearance::Female;
            interactionRoom=hideoutResidentRooms[i];
            interactionResident=i;
            hideoutPromptProfile=hideoutResidentProfiles[i];
            hideoutNearbyScav=hideoutPromptProfile;
        }
    }
    hideoutInteraction={};
    if (p.x>.2f && p.x<roomRight && p.z < .25f && p.z > -8.f) {
        hideoutFurnitureRoom = (std::min)(Hideout::HideoutRoomCount-1,
            static_cast<int>(p.x/6.f));
        if(!hideout.story.rooms[hideoutFurnitureRoom].locked) {
            hideoutInteraction=HideoutLayout::NearestInteraction(hideoutFurnitureRoom,p);

        }
    }
    if(hideoutInteraction.kind==HideoutLayout::Kind::Board || hideoutInteraction.kind==HideoutLayout::Kind::Gallery) {
        if(Input::GetKeyDown(GLFW_KEY_F)) {
            if(hideoutInteraction.kind==HideoutLayout::Kind::Board)SetHideoutUi(HideoutUi::Board);
            else if(hideout.Flush())sceneManager.RequestLoad(std::make_unique<GalleryScene>(sceneManager,hideout));
            return;
        }
    }
    hideoutBedTestRoom=-1;
    for (int room=0;room<Hideout::HideoutRoomCount;++room) {
        if ((room>=Hideout::InitialRoomCount && !hideout.HasRescuedSurvivor(room)) || hideout.story.rooms[room].locked) continue;
        const auto bed=HideoutLayout::Anchor(room,"bed");
        const float bedDx=p.x-bed.x,bedDz=p.z-bed.z;
        const float radius=HideoutLayout::InteractionRadius("bed");
        if (p.x>=room*6.f && p.x<(room+1)*6.f &&
            bedDx*bedDx+bedDz*bedDz<radius*radius) {
            hideoutBedTestRoom=room;
            break;
        }
    }
    hideoutBedTestPrompt=hideoutBedTestRoom>=0;
    if ((hideoutUi==HideoutUi::None) && hideoutBedTestPrompt && Input::GetKeyDown(GLFW_KEY_F)) {
        hideoutBedSelectionRoom=hideoutBedTestRoom;
        SetHideoutUi(HideoutUi::Bed);
        player->StopMovement();
        Input::SetCursorCaptured(false);
        return;
    }
    if ((hideoutUi==HideoutUi::None) && nearSwitchNpc && HideoutStorageIndex()<0 && Input::GetKeyDown(GLFW_KEY_F)) {
        SetHideoutUi(hideoutPromptProfile>=0 ? HideoutUi::Dialogue : HideoutUi::SwitchChar);
        hideoutPromptAppearance=interactionAppearance;
        hideoutPromptRoom=interactionRoom;
        if ((hideoutUi==HideoutUi::Dialogue)) {
            auto& npc=*hideoutResidentNpcs[interactionResident];
            npc.StopMovement();
            npc.Update(0.f);
            player->StopMovement();
            player->Update(0.f);
            auto facing=npc.position-player->position;
            if (std::hypot(facing.x,facing.z)<.001f)
                facing={std::sin(glm::radians(player->rotation.y)),0,std::cos(glm::radians(player->rotation.y))};
            player->rotation.y=glm::degrees(std::atan2(facing.x,facing.z));
            npc.rotation.y=player->rotation.y+180.f;
            camera.yaw=glm::degrees(std::atan2(facing.z,facing.x));
            camera.pitch=0.f;
            camera.UpdateDirection();
            cameraController.Follow(camera,*player);
            camera.position=collisionWorld.ConstrainCamera(cameraFocus,
                glm::mix(camera.position,playerVisual.FirstPersonCameraPosition(*player),cameraEase));
        }
        player->StopMovement();
        Input::SetCursorCaptured(false);
    } else if ((hideoutUi==HideoutUi::None) && !hideoutBedTestPrompt &&
        HideoutMap::NearTradingStairwell(p.x,p.z,hideout.AvailableRoomCount()) && Input::GetKeyDown(GLFW_KEY_F)) {
        SetHideoutUi(HideoutUi::Trade);
        player->StopMovement();
        Input::SetCursorCaptured(false);
    } else if ((hideoutUi==HideoutUi::None) && HideoutStorageIndex()>=0 && Input::GetKeyDown(GLFW_KEY_F)) {
        SetHideoutUi(HideoutUi::Storage);
        if(hideoutUi==HideoutUi::Inventory) SetHideoutUi(HideoutUi::None);
        player->StopMovement();
        Input::SetCursorCaptured(false);
    }
}

void HideoutScene::RenderHideoutMap(int width, int height)
{
    glViewport(0,0,width,height);
    const float time = static_cast<float>(WorldClock::elapsed);
    EnvironmentLighting::current = EnvironmentLighting::AtHour(WorldClock::Hour(),time);
    SceneLights::Hideout(hideout.rescuedRoomMask,hideout.AvailableRoomCount());
    SceneLights::Camps(time,CampLocations::raidToHideout,true);
    sky.Render(camera,float(width),float(height));
    Renderer::PrepareFrame(shader,camera,float(width),float(height));
    worldMaterials.Render(raidMap->batches,shader,camera,float(width),float(height),CampLocations::raidToHideout);
    raidMap->city.Render(worldMaterials,shader,camera,float(width),float(height),CampLocations::raidToHideout);
    std::vector<Vegetation::Contact> plantContacts;
    auto addPlantContact=[&](const Character& actor) {
        plantContacts.push_back({actor.position,actor.GetBodyHeight(),actor.GetSettings().bodyRadius});
    };
    addPlantContact(*player);
    for(const auto& resident:hideoutResidentNpcs) addPlantContact(*resident);
    addPlantContact(hideoutMerchant);
    if(hideoutSwitchNpcAppearance==PlayerAppearance::Male || hideout.scavProfiles[0].unlocked)
        addPlantContact(hideoutSwitchNpc);
    raidMap->vegetation.Render(camera,float(width),float(height),plantContacts,CampLocations::raidToHideout);
    worldMaterials.Render(mapBatches,shader,camera,float(width),float(height));
    for(int room=0;room<4;++room)if(room!=cachedBedRoom)
        worldMaterials.Render(bedBlankets[room],shader,camera,float(width),float(height));
    shader.Bind();
    hideout.floorLoot.Render(shader,cubeMesh,camera,float(width),float(height));
    for(int room=1;room<4;++room)if(hideout.story.rooms[room].locked) {
        auto model=glm::translate(glm::mat4(1),glm::vec3(room*6.f+3,1.25f,0));
        model=glm::scale(model,glm::vec3(1.86f,2.5f,.2f));
        Renderer::Draw(shader,cubeMesh,camera,model,float(width),float(height),{.24f,.18f,.12f});
    }
    if (!hideoutCameraModelHidden)
        playerVisual.Render(*player,shader,camera,float(width),float(height),glm::vec3(1),false);
    const bool defaultScavIsResident=hideout.appearance==PlayerAppearance::Male &&
        hideout.scavProfiles[0].unlocked && hideout.scavProfiles[0].assignedRoom==1;
    const bool defaultScavBedTest=defaultScavIsResident && hideoutBedPoseActive &&
        hideoutBedScavProfile<0;
    const bool selectedScavBedTest=hideoutBedPoseActive && hideoutBedScavProfile>=0;
    if((hideoutSwitchNpcAppearance==PlayerAppearance::Male || hideout.scavProfiles[0].unlocked) &&
        !selectedScavBedTest && (!defaultScavIsResident || defaultScavBedTest))
        hideoutSwitchNpcVisual.Render(hideoutSwitchNpc,shader,camera,float(width),float(height),glm::vec3(1),false);
    for (std::size_t i=0;i<hideoutResidentNpcs.size();++i) {
        if(defaultScavBedTest && hideoutResidentProfiles[i]==0) continue;
        hideoutResidentVisuals[i]->Render(*hideoutResidentNpcs[i],shader,camera,
            float(width),float(height),glm::vec3(1),false);
    }
    hideoutMerchantVisual.Render(hideoutMerchant,shader,camera,float(width),float(height),glm::vec3(1),false);
    raidMap->campProps.Render(camera,float(width),float(height),time,CampLocations::raidToHideout);
    shader.Bind();
    EnvironmentLighting::current=EnvironmentLighting::State{};
    EnvironmentLighting::ClearPoints();
    if ((hideoutUi==HideoutUi::Trade)) {
        bool panelOpen=true;
        hud.RenderTrading(hideout,tradeSession,panelOpen);
        if(!panelOpen) QueueHideout([this]{SetHideoutUi(HideoutUi::None);});
        return;
    }
    if ((hideoutUi==HideoutUi::Storage)) {
        bool panelOpen=true,exitOpen=false;
        hud.RenderHideoutStorage(hideout,hideoutFurnitureRoom,HideoutStorageIndex(),
            *player,playerVisual,shader,panelOpen,exitOpen,collisionWorld);
        if(!panelOpen)QueueHideout([this]{SetHideoutUi(HideoutUi::None);});
        if(exitOpen)QueueHideout([this]{SetHideoutUi(HideoutUi::ExitMenu);});
        return;
    }
    if ((hideoutUi==HideoutUi::Inventory)) {
        bool exitOpen=false;
        hud.RenderHideout(hideout,*player,playerVisual,shader,true,&exitOpen,-1,-1,&collisionWorld);
        if(exitOpen)QueueHideout([this]{SetHideoutUi(HideoutUi::ExitMenu);});
        return;
    }
    ImGui_ImplOpenGL3_NewFrame();
    ImGui_ImplGlfw_NewFrame();
    ImGui::NewFrame();
    ImGui::SetNextWindowPos({18,18},ImGuiCond_Always);
    ImGui::Begin("월드 시각",nullptr,ImGuiWindowFlags_NoDecoration|ImGuiWindowFlags_NoSavedSettings|
        ImGuiWindowFlags_NoInputs|ImGuiWindowFlags_AlwaysAutoResize);
    const int worldMinutes=WorldClock::Minutes();
    ImGui::Text("은신처 · 현지 시각 %02d:%02d",worldMinutes/60,worldMinutes%60);
    ImGui::End();
    if(!hideout.ready) {
        ImGui::SetNextWindowPos({width*.5f,height*.5f},ImGuiCond_Always,{.5f,.5f});
        ImGui::SetNextWindowSize({(std::min)(640.f,width-32.f),0.f},ImGuiCond_Always);
        ImGui::Begin("은신처 저장 복구",nullptr,ImGuiWindowFlags_AlwaysAutoResize|
            ImGuiWindowFlags_NoCollapse|ImGuiWindowFlags_NoSavedSettings);
        ImGui::TextWrapped("%s",hideout.message.c_str());
        ImGui::Spacing();
        const auto backups=hideout.RecoveryBackups();
        if(backups.empty()) {
            ImGui::TextWrapped("사용 가능한 백업이 없습니다. 저장 파일은 변경되지 않았습니다.");
        } else {
            ImGui::TextUnformatted("복원할 백업을 선택하세요. 현재 손상된 저장 파일은 별도 파일로 보존됩니다.");
            for(std::size_t i=0;i<backups.size();++i) {
                const std::string label="백업 복구: "+backups[i];
                if(ImGui::Button(label.c_str(),{500,36}))
                    pendingRecoveryBackup=static_cast<int>(i);
            }
        }
        ImGui::Separator();
        ImGui::Checkbox("기존 저장을 별도 보존한 뒤 새 게임을 시작합니다",&newGameConfirmed);
        ImGui::BeginDisabled(!newGameConfirmed);
        if(ImGui::Button("새 게임 시작"))newGameRequested=true;
        ImGui::EndDisabled();
        ImGui::End();
        ImGui::Render();
        ImGui_ImplOpenGL3_RenderDrawData(ImGui::GetDrawData());
        return;
    }
    if(RenderHideoutJournal()) { ImGui::Render();ImGui_ImplOpenGL3_RenderDrawData(ImGui::GetDrawData());return; }
    const auto bedScavChoices=HideoutBedScavProfiles();
    if ((hideoutUi==HideoutUi::Bed)) {
        ImGui::SetNextWindowPos({width*.5f,height*.5f},ImGuiCond_Always,{.5f,.5f});
        ImGui::Begin("침대",nullptr,ImGuiWindowFlags_AlwaysAutoResize|
            ImGuiWindowFlags_NoCollapse|ImGuiWindowFlags_NoSavedSettings);
        if (ImGui::Button("오전 7시까지 수면",{280,36})) {
            sleepRequested=true;
        }
        ImGui::Separator();
        if (bedScavChoices.empty() && ImGui::Button("파밍 자세 테스트",{280,36})) {
            QueueHideout([this]{BeginHideoutBedPoseTest(hideoutBedSelectionRoom);});
        }
        if (!bedScavChoices.empty()) ImGui::TextUnformatted("파밍 대상 스캐브 선택");
        for (const int profile : bedScavChoices) {
            const auto& scav=hideout.scavProfiles[profile];
            const auto resident=std::find(hideoutResidentProfiles.begin(),hideoutResidentProfiles.end(),profile);
            if (resident==hideoutResidentProfiles.end()) continue;
            const auto index=static_cast<std::size_t>(resident-hideoutResidentProfiles.begin());
            if (index>=hideoutResidentRooms.size()) continue;
            const int room=hideoutResidentRooms[index];
            const std::string label="방 "+std::to_string(room+1)+" · "+scav.name;
            if (ImGui::Button(label.c_str(),{280,36})) {
                const int bedRoom=hideoutBedSelectionRoom;
                QueueHideout([this,bedRoom,profile]{if(hideoutUi==HideoutUi::Bed)SetHideoutUi(HideoutUi::None);BeginHideoutBedPoseTest(bedRoom,profile);});
            }
        }
        if (ImGui::Button("취소",{120,36})) {
            QueueHideout([this]{if(hideoutUi==HideoutUi::Bed)SetHideoutUi(HideoutUi::None);hideoutBedSelectionRoom=-1;SetHideoutUi(HideoutUi::None);});
        }
        ImGui::End();
    }
    if ((hideoutUi==HideoutUi::None) && !hideoutBedPoseActive && !(hideoutUi==HideoutUi::Bed) &&
        !hideoutBedTestPrompt && !(hideoutUi==HideoutUi::ExitMenu)) {
        const auto* floorItem=hideout.floorLoot.Target();
        const bool nearTradingStairwell=player && HideoutMap::NearTradingStairwell(
            player->position.x,player->position.z,hideout.AvailableRoomCount());
        const bool nearRaidDoor=player && HideoutMap::NearRaidDoor(player->position);
        const bool showInteractionHint=hideoutInteraction.kind==HideoutLayout::Kind::Board || hideoutInteraction.kind==HideoutLayout::Kind::Gallery || floorItem || HideoutStorageIndex()==Hideout::PelicanStorage ||
            HideoutStorageIndex()>=0 || hideoutNearbyScav>=0 || nearTradingStairwell || nearRaidDoor;
        if (showInteractionHint) {
            ImGui::SetNextWindowPos({width*.5f,height*.86f},ImGuiCond_Always,{.5f,0.f});
            ImGui::Begin("은신처 보관함 안내",nullptr,ImGuiWindowFlags_NoDecoration|
                ImGuiWindowFlags_NoSavedSettings|ImGuiWindowFlags_NoInputs|ImGuiWindowFlags_AlwaysAutoResize);
            if (nearRaidDoor) {
                ImGui::TextUnformatted("[F] 비상구 · 출격 확인");
                if (!raidDoorMessage.empty()) ImGui::TextColored({1,.65f,.35f,1},"%s",raidDoorMessage.c_str());
            }
            else if(hideoutInteraction.kind==HideoutLayout::Kind::Board)ImGui::TextUnformatted("[F] 현황판");
            else if(hideoutInteraction.kind==HideoutLayout::Kind::Gallery)ImGui::TextUnformatted("[F] 회상 앨범");
            else if (floorItem)
                ImGui::Text("[F] %s 회수",GetItemDefinition(floorItem->stack.type).name);
            else if (HideoutStorageIndex()==Hideout::PelicanStorage)
                ImGui::TextUnformatted("[F] 펠리컨 케이스 열기 · 창고");
            else if (HideoutStorageIndex()>=0)
                ImGui::TextUnformatted("[F] 보관함 열기");
            else if(hideoutNearbyScav>=0)
                ImGui::Text("[F] %s와 대화",hideout.scavProfiles[hideoutNearbyScav].name);
            else if (nearTradingStairwell)
                ImGui::TextUnformatted("[F] 거래소 · 상인과 거래");
            ImGui::End();
        }
    }
    if (hideoutBedPoseActive||(hideoutBedTestPrompt&&!(hideoutUi==HideoutUi::Bed))) {
        ImGui::SetNextWindowPos({width*.5f,height*.76f},ImGuiCond_Always,{.5f,0.f});
        ImGui::Begin("침대 자세 테스트",nullptr,ImGuiWindowFlags_NoDecoration|
            ImGuiWindowFlags_NoSavedSettings|ImGuiWindowFlags_NoInputs|
            ImGuiWindowFlags_AlwaysAutoResize);
        if (hideoutBedPoseActive) ImGui::TextUnformatted("[F/Esc] 자세 종료");
        else ImGui::TextUnformatted("[F] 침대 사용 · 수면 / 파밍");
        if (hideoutBedPoseActive)
            ImGui::TextUnformatted(hideoutBedPoseLooting
                ? (hideoutBedTestRoom == 1 ? "적: 손·무릎 지지 / 플레이어: 뒤에서 장비 수색" :
                    (hideoutBedTestRoom == 2 ? "3번 방 한쪽 다리 수색 자세" :
                        (hideoutBedTestRoom == 3 ? "4번 방 양다리 수색 자세" : "침대 위 적 시체 파밍 중")))
                : "침대 위 적 사망 · 파밍 준비 중");
        if (hideoutBedPoseActive && hideoutBedScavProfile>=0)
            ImGui::Text("파밍 대상: %s",hideout.scavProfiles[hideoutBedScavProfile].name);
        if (!hideoutBedPoseMessage.empty())
            ImGui::TextColored({.95f,.68f,.30f,1.f},"%s",hideoutBedPoseMessage.c_str());
        ImGui::End();
    }
    if(hideoutUi==HideoutUi::Deploy || hideoutUi==HideoutUi::SwitchChar || hideoutUi==HideoutUi::Dialogue) {
        if ((hideoutUi==HideoutUi::Dialogue)) {
            const int profile=dialoguePerson>=0?dialoguePerson:hideoutPromptProfile;
            if(scavQuestPanelOpen) {
                pendingScavQuestAction=hud.RenderScavDialogue(hideout,profile);
            } else if(dialogue.Active()) {
                if(dialogue.WaitingForGift()) {
                    std::vector<Dialogue::GiftOption> choices;
                    choices.reserve(GiftDefinitions.size());
                    for(const auto& gift:GiftDefinitions) {
                        choices.push_back({gift.key,GetItemDefinition(gift.type).name,
                            std::max(0,hideout.storage.Count(gift.type)-(reservedGifts.count(gift.type)?reservedGifts.at(gift.type):0))});
                    }
                    pendingGiftInput=dialogueView.DrawGiftPicker(
                        dialogue.DisplayName(),choices);
                } else {
                    pendingDialogueInput=dialogueView.Draw(dialogue,
                        [this,profile](const std::string& face) {
                            return GetDialoguePortrait(profile,face);
                        },Time::deltaTime,[this](float w,float h) {
                            dialogueModelPreview={&dialoguePortraitVisual,&dialoguePortraitBody,&shader,{},
                                {w*.3f,0},{w*.4f,h},ImGui::GetIO().DisplayFramebufferScale,false,false};
                            dialogueModelPreview.camera.position={0,1.25f,2.1f};
                            dialogueModelPreview.camera.front={0,0,-1};
                            dialogueModelPreview.camera.up={0,1,0};
                            dialogueModelPreview.camera.fieldOfView=38;
                            ImGui::GetWindowDrawList()->AddCallback(HudWidgets::DrawCharacterPreview,&dialogueModelPreview);
                            ImGui::GetWindowDrawList()->AddCallback(ImDrawCallback_ResetRenderState,nullptr);
                        });
                }
            }
        } else {
        ImGui::SetNextWindowPos({width*.5f,height*.5f},ImGuiCond_Always,{.5f,.5f});
        if((hideoutUi==HideoutUi::Deploy)) ImGui::SetNextWindowSizeConstraints({400,0},{(std::min)(680.f,width-32.f),height-40.f});
        ImGui::Begin("은신처 상호작용",nullptr,ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoCollapse);
        const auto nextAppearance = hideoutPromptAppearance;
        const auto expiring=(hideoutUi==HideoutUi::Deploy)&&hideout.appearance==PlayerAppearance::Male
            ?hideout.trading.ExpiringQuests(hideout):std::vector<const Trading::QuestDef*>{};
        ImGui::TextUnformatted((hideoutUi==HideoutUi::Deploy) ? "출격 확인" :
            (hideoutUi==HideoutUi::Trade) ? "거래소에서 상인과 거래하시겠습니까?" :
            nextAppearance == PlayerAppearance::Male ? "PMC로 전환하시겠습니까?" : "SCAV로 전환하시겠습니까?");
        if ((hideoutUi==HideoutUi::Deploy)) {
            ImGui::TextUnformatted(hideout.appearance == PlayerAppearance::Female
                ? "SCAV: 착용 장비와 휴대품을 창고에 자동 보관하고 무작위 장비로 출격합니다."
                : "PMC: 현재 착용 장비와 휴대품을 가지고 출격합니다.");
            if (hideout.appearance == PlayerAppearance::Female)
                ImGui::TextUnformatted("창고 공간이 부족하면 출격할 수 없습니다.");
            if(!expiring.empty()) {
                ImGui::Separator();
                ImGui::TextColored({1.f,.55f,.35f,1.f},"이번 출격 시 실패할 미션: 총 %d개",static_cast<int>(expiring.size()));
                ImGui::BeginChild("##ExpiringMissions",{0,(std::min)(180.f,expiring.size()*58.f+8.f)},true);
                for(const auto* mission:expiring) {
                    ImGui::PushTextWrapPos(ImGui::GetCursorPosX()+600.f);
                    ImGui::TextWrapped("[%s] %s",hideout.trading.GetTrader(mission->trader).name.c_str(),mission->title.c_str());
                    ImGui::TextDisabled("허용 레이드 %d회 소진 · 신뢰도 -%d",mission->raidLimit,mission->failurePenalty);
                    ImGui::PopTextWrapPos();
                }
                ImGui::EndChild();
                ImGui::TextWrapped("해당 미션이 실패됩니다. 정말로 출격하시겠습니까?");
            } else ImGui::TextUnformatted("레이드에 진입하시겠습니까?");
        }
        ImGui::BeginDisabled(!Input::IsFocused());
        if(ImGui::Button((hideoutUi==HideoutUi::Deploy)?"출격":"예",{120,36})) {
            QueueHideout([this,nextAppearance] {
            if((hideoutUi==HideoutUi::Deploy)) deployRequested=true;
            else if((hideoutUi==HideoutUi::Trade)) {
                tradeSession=Trading::TradeSession{};
                tradeSession.open=true;
                SetHideoutUi(HideoutUi::Trade);
            }
            else if(hideout.ChangeAppearance(nextAppearance,hideoutPromptRoom)) {
                player->appearance=hideout.appearance;
                player->characterId=hideout.ActiveCharacterId();
                player->scale=hideout.activeScale;
                player->clothingMask=hideout.clothingMask;
                player->GetInventory()=hideout.loadout;
                playerVisual.Reset();
                playerVisual.Init(hideout.ActiveCharacterId(),hideout.appearance);
                if (hideoutPromptRoom>=Hideout::InitialRoomCount) {
                    RebuildHideout();
                }
                ConfigureHideoutSwitchNpc();
            }
            if(hideoutUi!=HideoutUi::Trade)SetHideoutUi(HideoutUi::None);
            hideoutPromptRoom=-1;
            });
        }
        ImGui::SameLine();
        if(ImGui::Button((hideoutUi==HideoutUi::Deploy)?"취소":"아니요",{120,36})) {
            QueueHideout([this] {
            SetHideoutUi(HideoutUi::None);
            hideoutPromptRoom=-1;
            Input::SetCursorCaptured(true);
            });
        }
        ImGui::EndDisabled();
        ImGui::End();
        }
    }
    if(hideoutUi==HideoutUi::ExitMenu) {
        bool open=true;hud.RenderHideoutPauseMenu(open);
        if(!open)QueueHideout([this]{SetHideoutUi(previousHideoutUi);});
    }
    ImGui::Render();
    ImGui_ImplOpenGL3_RenderDrawData(ImGui::GetDrawData());
}
