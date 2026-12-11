#include "../../Core/LoadingTimer.h"
#include "../../Core/Time.h"
#include "../../Core/RuntimePaths.h"
#include "../../Core/Logger.h"
#include "../../Core/AssetCatalog.h"
#include "RaidScene.h"
#include "../../Core/WorldClock.h"
#include "../World/SceneLights.h"
#include "RaidResultScene.h"
#include "../Hideout/HideoutScene.h"
#include "../World/IndustrialZone.h"
#include "../World/CoastalCity.h"
#include "../World/HideoutMap.h"
#include "../../Core/Input.h"
#include "../../Scene/SceneManager.h"
#include "../../Graphics/Renderer.h"
#include <glm/trigonometric.hpp>
#include <glm/gtc/matrix_transform.hpp>
#include <stdexcept>
#include <algorithm>
#include <cmath>
#include <chrono>
#include <cstdlib>
#include <fstream>
#include <filesystem>
#include <memory>
#include <random>
#include <utility>

void RaidScene::Init()
{
    InitPresentation();
    char* setting=nullptr;size_t length=0;
    if(_dupenv_s(&setting,&length,"TARKOV_RAID_PORTRAIT")==0 && setting){raidPortrait=std::string(setting)=="1";std::free(setting);}
    if(!hideout.ready)throw std::runtime_error(hideout.message);
    PrepareRaid();
}

void RaidScene::Update(float dt)
{
    hud.ApplyPending();
    if (raid.Finished()) {
        if (retrySettlementSave) {
            retrySettlementSave = false;
            if (summary.settlement == RaidSummary::Settlement::PendingSave && hideout.recoveryPendingSave) {
                if (hideout.Save()) {
                    summary.settlement = RaidSummary::Settlement::Saved;
                    summary.saveError.clear();
                    summary.closeWarning = false;
                } else summary.saveError = hideout.message;
            }
        }
        if (raid.returnToHideout && summary.settlement == RaidSummary::Settlement::Saved) {
            raid.returnToHideout=false;
            sceneManager.RequestLoad(std::make_unique<HideoutScene>(sceneManager,hideout));
        }
        return;
    }
    if(Input::IsFocused() && Input::GetKeyDown(GLFW_KEY_ESCAPE) && !guardDialogue && !EndingActive()) {
        HandleEscape();
        return;
    }
    if(pauseMenuOpen) {cityAmbience.RefreshVolume();player->StopMovement();return;}
    if(UpdateCheckpoint(dt))return;
    if (rescueRequested) {
        rescueRequested=false;
        if (combat.RecruitRescue()) {
            loot.Notify("여성이 동행합니다. 적의 공격으로부터 보호하며 함께 탈출하세요.");
            Input::SetCursorCaptured(true);
        }
    }
    if (rescuePromptOpen) {
        if (Input::GetKeyDown(GLFW_KEY_ESCAPE)) {
            rescuePromptOpen=false;
            Input::SetCursorCaptured(true);
        } else {
            player->StopMovement();
            return;
        }
    }
    const float elapsed = std::isfinite(dt) ? (std::max)(0.0f, dt) : 0.0f;
    raid.remaining = (std::max)(0.0f, raid.remaining - elapsed);
    // Timeout wins over extraction on the same frame.
    if (raid.remaining <= 0) { FinishRaid(RaidPhase::Missing); return; }
    dt = std::clamp(elapsed, 0.0f, 0.1f);
    if (focusGeneration != Input::FocusGeneration()) { actions.Cancel(); combat.CancelInput(); }
    focusGeneration = Input::FocusGeneration();
    bool corpseInteraction = false;
    if (lootingCorpse>=0 && !combat.Corpse(lootingCorpse)) {
        CloseCorpseLoot();
        corpseInteraction=true;
    } else if (lootingCorpse>=0 && corpseLootPanelOpen &&
        (closeLootRequested || !Input::IsFocused() || Input::GetKeyDown(GLFW_KEY_ESCAPE) ||
         Input::GetKeyDown(GLFW_KEY_F) || Input::GetKeyDown(GLFW_KEY_TAB))) {
        CloseCorpseLoot();
        corpseInteraction=true;
    }
    if (lootingCorpse < 0 && !corpseInteraction) playerController.UpdateInterface();
    corpseTarget = playerController.IsGameplayInputEnabled() && lootingCorpse < 0 ?
        combat.FindCorpse(*player, collisionWorld) : -1;
    if (lootingCorpse<0 && playerController.IsGameplayInputEnabled() && !corpseInteraction &&
        lootingCorpse<0 && corpseTarget<0 &&
        Input::GetKeyDown(GLFW_KEY_F) && combat.CanInteractWithRescue(*player,collisionWorld)) {
        rescuePromptOpen=true;
        player->StopMovement();
        actions.Cancel();
        combat.CancelInput();
        Input::SetCursorCaptured(false);
    }
    auto beginCorpseLoot=[&]() {
        const auto* corpse=combat.Corpse(corpseTarget);
        if (!corpse) return;
        corpseInteraction=true;
        corpse->visual->SetLootCorpseFlipped(false,corpse->body);
        beforeLootCamera = camera;
        beforeLootPosition = player->position;
        beforeLootRotation = player->rotation.y;
        const auto placementClear = [&](const glm::vec3& candidate, float height,
            const std::array<glm::vec3, 4>& supports) {
            for (const auto& support : supports)
                if (!collisionWorld.IsSupported(support, .04f, .1f) ||
                    !collisionWorld.CanOccupy(support + glm::vec3(0, .002f, 0), .06f, .15f)) return false;
            if (!collisionWorld.CanOccupy(candidate + glm::vec3(0, .002f, 0), .35f, height)) return false;
            return combat.LootSpaceClear(candidate, corpseTarget);
        };
        lootingCorpse = corpseTarget;
        bool fitted=false;
        for(float approach:{180.f,90.f,-90.f,0.f,135.f,-135.f,45.f,-45.f}) {
            const auto anchor=playerVisual.FitLootPose(*player,corpse->body,*corpse->visual,placementClear,approach);
            player->position=anchor;player->rotation.y=playerVisual.FittedLootYaw();player->SetLooting(true);
            const auto supports=playerVisual.LootSupports();
            const auto clearPair=[&](const glm::vec3& candidate) {
                auto moved=supports;
                for(auto& support:moved)support+=candidate-anchor;
                return placementClear(candidate,playerVisual.LootPoseHeight(),moved);
            };
            if(playerVisual.BeginFarmingPair(*player,corpse->body,*corpse->visual,clearPair,true)){fitted=true;break;}
        }
        if (!fitted) {
            CloseCorpseLoot();
            loot.Notify("수색할 공간이 부족합니다. 시체 옆의 넓은 쪽에서 다시 시도하세요.");
            return;
        }
        corpseLootPanelOpen=true;
        freeLook = false;
        actions.Cancel();
        combat.CancelInput();
        Input::SetCursorCaptured(false);
    };
    if (!corpseInteraction && lootingCorpse<0 && corpseTarget>=0 &&
        Input::GetKeyDown(GLFW_KEY_F)) {
        beginCorpseLoot();
    }
    if (lootingCorpse >= 0 && corpseLootPanelOpen) {
        if (takeCorpseStack) {
            loot.Notify(combat.TakeCorpseItem(lootingCorpse, takeCorpseStack, *player) ?
                "시체에서 아이템을 획득했습니다." : "휴대 공간이 부족하거나 아이템이 없습니다.");
            takeCorpseStack = 0;
        }
        if (takeCorpseWeapon) {
            loot.Notify(combat.TakeCorpseRifle(lootingCorpse, *player) ? "소총을 획득했습니다." : "무기 슬롯과 휴대 공간이 가득 찼습니다.");
            takeCorpseWeapon = false;
        }
    }
    actions.Update(*player,loot,camera,collisionWorld,
        (playerController.IsInventoryOpen()||corpseLootPanelOpen)&&Input::IsFocused());
    const bool canLook = playerController.IsGameplayInputEnabled() && player->vitals.Alive() && lootingCorpse < 0;
    if (canLook && Input::GetKeyDown(GLFW_KEY_V))
        firstPerson = !firstPerson;
    const bool wantsFreeLook = canLook &&
        (Input::GetKey(GLFW_KEY_LEFT_ALT) || Input::GetKey(GLFW_KEY_RIGHT_ALT));
    if (wantsFreeLook && !freeLook)
        previewCamera = camera;
    freeLook = wantsFreeLook;
    if (canLook)
        cameraController.Rotate(freeLook ? previewCamera : camera, Input::GetMouseDelta());
    if (lootingCorpse < 0) playerController.UpdateMovement(*player, camera);
    else { player->StopMovement(); player->SetSprinting(false); }
#ifdef _DEBUG
    if (canLook &&
        Input::GetKeyDown(GLFW_KEY_T)) {
        player->position = IndustrialZone::Exits()[raid.assignedExit].position;
        player->StopMovement();
    }
#endif
    if (lootingCorpse < 0) player->Update(dt);
    UpdatePlayerAudio(dt,GameSound::StepHard);
    player->vitals.Update(dt, player->IsSprinting() && player->IsMoving());
    if (player->position.y < -30) player->vitals.Damage(100);
    FollowCamera(camera);
    combat.Update(dt, *player, camera, collisionWorld, loot, canLook);
    if (player->characterId==CharacterId::KoreanSurvivor) {
        while (questKillCountSeen<combat.KillRecords().size()) {
            hideout.trading.OnRaidEnemyKilled(hideout);
            ++questKillCountSeen;
        }
        hideout.trading.OnRaidPosition(player->position.x,player->position.z,hideout);
    }
    if (player->vitals.Alive() && combat.Equipped() && lootingCorpse < 0)
        player->rotation.y = glm::degrees(std::atan2(camera.front.x, camera.front.z));
    FollowCamera(camera);
    loot.Update(dt,*player,camera,collisionWorld,
        canLook&&corpseTarget<0&&!corpseInteraction&&!rescuePromptOpen&&lootingCorpse<0,
        Input::GetKeyDown(GLFW_KEY_F)&&!rescuePromptOpen);
    CharacterVisualState visualState{!player->vitals.Alive(), combat.Equipped(), combat.Aiming(),
        combat.Fired(), combat.ReloadTime(), camera.pitch, combat.HasWeapon()};
    visualState.magazineInserted = combat.ActiveWeapon() && combat.ActiveWeapon()->magazineInserted;
    visualState.pistol = combat.ActiveWeapon() && combat.ActiveWeapon()->type == ItemType::Pistol;
    visualState.hit=combat.HitReceived();
    visualState.meleeRemaining=combat.MeleeTime();
    visualState.firstPerson=firstPerson && lootingCorpse<0;
    playerVisual.Update(dt, *player, visualState);
    if (lootingCorpse >= 0) {
        const auto* corpse = combat.Corpse(lootingCorpse);
        if (!corpse || !playerVisual.UpdateFarmingPair(*player,corpse->body,*corpse->visual)) {
            CloseCorpseLoot();
            loot.Notify("수색 대상을 확인할 수 없어 수색을 종료했습니다.");
        }
    }
    combat.ResolveMelee(*player,playerVisual,collisionWorld);
    // Resolve against this frame's animated pose, including stance transitions.
    if (firstPerson && lootingCorpse < 0) FollowCamera(camera);
    if (freeLook)
        FollowCamera(previewCamera);
    if (!player->vitals.Alive()) { FinishRaid(RaidPhase::Dead); return; }
    const float raidElapsed=RaidConfig::RaidDuration-raid.remaining;
    const int previousExit=raid.assignedExit;
    int atExit=-1,nearestOpen=-1;float nearestDistance=std::numeric_limits<float>::infinity();
    for(std::size_t i=0;i<IndustrialZone::Exits().size();++i) {
        const auto& exit=IndustrialZone::Exits()[i];const auto delta=player->position-exit.position;
        if(IndustrialZone::Contains(exit,player->position))atExit=static_cast<int>(i);
        const float distance=glm::length(glm::vec2(delta.x,delta.z));
        if(CoastalCity::ExitOpen(exit.name,raidElapsed)&&distance<nearestDistance){nearestDistance=distance;nearestOpen=static_cast<int>(i);}
    }
    if(atExit>=0)raid.assignedExit=atExit;else if(nearestOpen>=0)raid.assignedExit=nearestOpen;
    if(previousExit!=raid.assignedExit)raid.extraction=0;
    const auto offset = player->position - IndustrialZone::Exits()[raid.assignedExit].position;
    raid.exitDistance = glm::length(glm::vec2(offset.x, offset.z));
    const auto* rescuedBody=combat.RescueBody();
    const bool rescuedAtExit=!combat.HasRecruitedRescue() ||
        (rescuedBody && IndustrialZone::Contains(IndustrialZone::Exits()[raid.assignedExit],rescuedBody->position));
    const bool atAssignedExit = IndustrialZone::Contains(IndustrialZone::Exits()[raid.assignedExit],player->position);
    raid.extractionState = !atAssignedExit ? ExtractionState::Outside :
        !CoastalCity::ExitOpen(IndustrialZone::Exits()[raid.assignedExit].name,raidElapsed) ? ExtractionState::Closed :
        !rescuedAtExit ? ExtractionState::WaitingForRescue :
        lootingCorpse >= 0 ? ExtractionState::Searching : ExtractionState::CountingDown;
    if (raid.extractionState == ExtractionState::CountingDown)
        raid.extraction += elapsed;
    else raid.extraction = 0;
    if (raid.extraction >= RaidConfig::DefaultExtractTime) FinishRaid(RaidPhase::Extracted);
}

void RaidScene::Render()
{
    shader.HotReload();
    Renderer::BeginFrame();
    int width = 0, height = 0;
    glfwGetFramebufferSize(glfwGetCurrentContext(), &width, &height);
    if (width <= 0 || height <= 0) return;
    if (raid.Finished()) {
        // Present death/MIA with the existing UI context instead of tearing it
        // down, constructing another HUD and drawing a fresh naked preview.
        raid.returnToHideout = hud.RenderExtractionSummary(summary, *player, playerVisual,
            shader, nullptr, nullptr, &retrySettlementSave, false);
        return;
    }
    const int sceneWidth = width;
    glViewport(0, 0, sceneWidth, height);
    Camera viewCamera = freeLook ? previewCamera : camera;
    if (raidPortrait && raid.phase == RaidPhase::Active) {
        const float yaw = glm::radians(player->rotation.y);
        const glm::vec3 forward(std::sin(yaw), 0, std::cos(yaw));
        const glm::vec3 side(forward.z, 0, -forward.x);
        const auto target = player->position + glm::vec3(0, player->GetEyeHeight() - .06f, 0);
        viewCamera.position = target + forward * .84f + side * .24f + glm::vec3(0,.03f,0);
        viewCamera.front = glm::normalize(target - viewCamera.position);
        viewCamera.up = {0,1,0};
        viewCamera.fieldOfView = 34.f;
    }
    const float worldSeconds = static_cast<float>(WorldClock::elapsed);
    EnvironmentLighting::current = EnvironmentLighting::AtHour(WorldClock::Hour(), worldSeconds);
    SceneLights::Camps(worldSeconds);
    sky.Render(viewCamera, float(sceneWidth), float(height));
    Renderer::PrepareFrame(shader, viewCamera, float(sceneWidth), float(height));
    worldMaterials.Render(raidMap->batches, shader, viewCamera, float(sceneWidth), float(height));
    raidMap->city.Render(worldMaterials,shader,viewCamera,float(sceneWidth),float(height));
    std::vector<Vegetation::Contact> plantContacts;
    auto addPlantContact=[&](const Character& actor) {
        plantContacts.push_back({actor.position,actor.GetBodyHeight(),actor.GetSettings().bodyRadius});
    };
    addPlantContact(*player);
    for(const auto& enemy:combat.Enemies())
        if(enemy.state!=EnemyState::Dead) addPlantContact(enemy.body);
    if(const auto* survivor=combat.RescueBody()) addPlantContact(*survivor);
    raidMap->vegetation.Render(viewCamera, float(sceneWidth), float(height), plantContacts);
    shader.Bind();
    loot.Render(shader, cubeMesh, viewCamera, static_cast<float>(sceneWidth), static_cast<float>(height));
    if(!hideout.story.checkpointOpen) {
        const auto& checkpoint=IndustrialZone::MainCheckpoint();
        auto gateModel=glm::translate(glm::mat4(1),IndustrialZone::ToWorld(checkpoint,{0,1.3f,-3}));
        gateModel=glm::rotate(gateModel,glm::radians(checkpoint.yaw),{0,1,0});
        gateModel=glm::scale(gateModel,glm::vec3(20,.22f,.3f));
        Renderer::Draw(shader,cubeMesh,viewCamera,gateModel,float(sceneWidth),float(height),{.35f,.32f,.23f});
    }
    for(const auto& exit:IndustrialZone::Exits()) {
        auto lamp=glm::translate(glm::mat4(1),exit.position+glm::vec3(8,3.6f,0));
        lamp=glm::scale(lamp,glm::vec3(.55f,.55f,.55f));
        const bool open=CoastalCity::ExitOpen(exit.name,RaidConfig::RaidDuration-raid.remaining);
        Renderer::Draw(shader,cubeMesh,viewCamera,lamp,float(sceneWidth),float(height),open?glm::vec3(.15f,.85f,.2f):glm::vec3(.95f,.12f,.08f));
    }
    // A wall can compress the orbit camera into the player's head on stairs.
    // Keep the close view readable until there is room for the orbit again.
    const bool cameraInsidePlayer=!firstPerson && !freeLook && !raidPortrait && lootingCorpse<0 &&
        glm::length(viewCamera.position-(player->position+glm::vec3(0,player->GetEyeHeight(),0)))<.85f;
    if(!cameraInsidePlayer)playerVisual.Render(*player, shader, viewCamera,
        static_cast<float>(sceneWidth), static_cast<float>(height), glm::vec3(0.3f, 0.8f, 0.4f), firstPerson && lootingCorpse < 0);
    combat.Render(shader, viewCamera, static_cast<float>(sceneWidth), static_cast<float>(height));
    checkpointGuardVisual.Render(checkpointGuard,shader,viewCamera,float(sceneWidth),float(height),glm::vec3(1),false);
    raidMap->campProps.Render(viewCamera, float(sceneWidth), float(height), worldSeconds);
    shader.Bind();
    EnvironmentLighting::current = EnvironmentLighting::State{};
    EnvironmentLighting::ClearPoints();
    glViewport(0, 0, width, height);
    const int corpsePromptTarget=corpseLootPanelOpen?-1:
        lootingCorpse>=0?lootingCorpse:corpseTarget;
    if(guardDialogue || EndingActive()){RenderCheckpointDialogue(width,height);return;}
    hud.Render(*player,loot,combat,actions,playerController.IsInventoryOpen(),raid,
        collisionWorld,shader,corpseLootPanelOpen?combat.EditableCorpse(lootingCorpse):nullptr,
        corpsePromptTarget,
        &takeCorpseStack, &takeCorpseWeapon, &closeLootRequested,&rescuePromptOpen,&rescueRequested,firstPerson,&pauseMenuOpen);
}

void RaidScene::HandleEscape()
{
    if(pauseMenuOpen && hud.HandlePauseEscape()) return;
    if(lootingCorpse>=0) {CloseCorpseLoot();return;}
    if(rescuePromptOpen) {rescuePromptOpen=false;Input::SetCursorCaptured(true);return;}
    if(playerController.IsInventoryOpen()) {playerController.CloseInventory();actions.Cancel();Input::SetCursorCaptured(true);return;}
    pauseMenuOpen=!pauseMenuOpen;
    player->StopMovement();player->SetSprinting(false);
    actions.Cancel();combat.CancelInput();
    Input::SetCursorCaptured(!pauseMenuOpen);
}

void RaidScene::FinishRaid(RaidPhase result)
{
    if (raid.phase!=RaidPhase::Active) return;
    CloseCorpseLoot();
    hud.ResetAmmoIndicator();
    hideout.vitals = player->vitals;
    hideout.activeScale = player->scale;
    freeLook = false;
    raid.phase = result;
    raid.extractionState = ExtractionState::Outside;
    raid.returnToHideout = false;
    actions.Cancel();
    combat.CancelInput();
    player->StopMovement();
    Input::SetCursorCaptured(false);
    if(result!=RaidPhase::Extracted&&player->characterId==CharacterId::KoreanSurvivor)
        hideout.trading.OnRaidFailed(hideout);
    bool settlementSaved=false;
    if (result == RaidPhase::Extracted) {
        raid.recovered = player->GetInventory();
        raid.recoveredClothing = player->clothingMask;
        const bool rescueAttempted=combat.HasRecruitedRescue();
        const int unlockedBefore=static_cast<int>(std::count_if(hideout.scavProfiles.begin(),hideout.scavProfiles.end(),[](const auto& p){return p.unlocked;}));
        if (player->characterId==CharacterId::KoreanSurvivor) hideout.trading.OnRaidExtracted(hideout);
        const bool saved=hideout.Recover(raid.recovered,combat.HasRifle(),combat.Magazine(),
            player->clothingMask,rescueAttempted,combat.RescueBody(),combat.RescueAppearance(),
            combat.RescueProfile(),combat.RescueInventory());
        const int unlockedAfter=static_cast<int>(std::count_if(hideout.scavProfiles.begin(),hideout.scavProfiles.end(),[](const auto& p){return p.unlocked;}));
        const bool rescuedFemale=rescueAttempted&&unlockedAfter>unlockedBefore;
        raid.saveMessage = "탈출 성공: 보급품을 은신처로 반입했습니다.";

        summary = RaidSummary{};
        summary.characterId=player->characterId;
        if (combat.RescueProfile()>=0) summary.rescuedCharacterId=ScavCharacterId(combat.RescueProfile());
        summary.settlement=saved ? RaidSummary::Settlement::Saved :
            hideout.recoveryPendingSave ? RaidSummary::Settlement::PendingSave : RaidSummary::Settlement::Rejected;
        if (!saved) summary.saveError=hideout.message;
        summary.outcome = RaidSummary::Outcome::Extracted;
        summary.durationSeconds = static_cast<int>(std::round(RaidConfig::RaidDuration - raid.remaining));
        summary.kills = combat.KillRecords();
        summary.recoveredClothing = player->clothingMask;
        summary.recoveredRifle = combat.HasRifle();
        summary.rescuedFemale=rescuedFemale;
        if(rescuedFemale) {
            summary.rescuedAppearance=combat.RescueAppearance();
            if(const auto* rescuedBody=combat.RescueBody()) {
                summary.rescuedClothing=rescuedBody->clothingMask;
                summary.rescuedScale=rescuedBody->scale;
            }
        }
        if (rescuedFemale) summary.acquiredEquipment.push_back("여캐 (합류함)");
        for (int type = 0; type < ItemTypeCount; ++type) {
            const auto itemType = static_cast<ItemType>(type);
            if (!IsActiveItemType(itemType)) continue;
            const auto bit = CanWear(itemType,player->appearance == PlayerAppearance::Male) ? ClothingBit(itemType) : 0u;
            const int startingWorn = (startingClothingMask & bit) ? 1 : 0;
            const int recoveredWorn = (player->clothingMask & bit) ? 1 : 0;
            const int gained = raid.recovered.Count(itemType) + recoveredWorn
                - startingInventory.Count(itemType) - startingWorn;
            if (gained > 0)
                summary.acquiredEquipment.push_back(std::string(GetItemDefinition(itemType).name) + " x" + std::to_string(gained));
        }

        sceneManager.RequestLoad(std::make_unique<RaidResultScene>(sceneManager, std::move(hideout), summary));
        return;
    }
    else if (result == RaidPhase::Dead) {
        player->GetInventory() = Inventory{};
        settlementSaved=hideout.Recover(Inventory{}, false, 0, 0);
        raid.saveMessage = "전사 처리: 장비와 소지품이 모두 손실되었습니다.";
    }
    else {
        player->GetInventory() = Inventory{};
        settlementSaved=hideout.Recover(Inventory{}, false, 0, 0);
        raid.saveMessage = "타이머 종료: MIA 처리되어 장비를 잃었습니다.";
    }
    summary = RaidSummary{};
    summary.characterId=player->characterId;
    summary.settlement=settlementSaved ? RaidSummary::Settlement::Saved :
        hideout.recoveryPendingSave ? RaidSummary::Settlement::PendingSave : RaidSummary::Settlement::Rejected;
    if (summary.settlement!=RaidSummary::Settlement::Saved) summary.saveError=hideout.message;
    summary.outcome = result == RaidPhase::Dead
        ? RaidSummary::Outcome::Dead : RaidSummary::Outcome::Missing;
    summary.durationSeconds = static_cast<int>(std::round(RaidConfig::RaidDuration - raid.remaining));
    summary.kills = combat.KillRecords();
    summary.recoveredClothing = 0;
    summary.recoveredRifle = false;
    for (const auto& item : startingInventory.Items())
        summary.lostEquipment.push_back(std::string(GetItemDefinition(item.type).name) + " x" + std::to_string(item.quantity));
    for (int type=0; type<ItemTypeCount; ++type) {
        const auto itemType=static_cast<ItemType>(type);
        if (!IsActiveItemType(itemType)) continue;
        if (CanWear(itemType,player->appearance==PlayerAppearance::Male) &&
            (startingClothingMask & ClothingBit(itemType)))
            summary.lostEquipment.push_back(std::string(GetItemDefinition(itemType).name) + " x1 (착용 중)");
    }
    if (!hideout.message.empty())
        raid.saveMessage = hideout.message;
    // Retain the settlement owner and its live UI until the player chooses to
    // return. Saving is already complete/pending; never run Recover again.
    retrySettlementSave = false;
}

void RaidScene::PrepareRaid()
{
    // Generate the actual supply before saving departure. A rejected/failed
    // departure never commits stock, history, cycle number or prices.
    static std::mt19937 randomEngine(std::random_device{}());
    Hideout departing=hideout;
    std::vector<double> spawnWeights;
    for(auto position:IndustrialZone::Spawns()) {
        const auto* region=IndustrialZone::RegionAt(position);
        spawnWeights.push_back(region && region->kind=="military"?1.0:region && region->kind=="forest"?3.0:2.0);
    }
    departing.spawn=std::discrete_distribution<int>(spawnWeights.begin(),spawnWeights.end())(randomEngine);
    LootSystem preparedLoot;
    preparedLoot.Init();
    preparedLoot.PrepareAssets();
    combat.Init(raidMap->collision,IndustrialZone::Spawns()[departing.spawn]);
    if(departing.appearance==PlayerAppearance::Male) {
        for(int i=0;i<static_cast<int>(departing.scavProfiles.size());++i)
            if(!departing.scavProfiles[i].unlocked) {
                combat.SpawnRescueSurvivor(IndustrialZone::Spawns()[departing.spawn],raidMap->collision,i);break;
            }
    }
    Trading::MarketSupply supply{};
    for(const auto& item:preparedLoot.WorldItems()) Trading::AddMarketSupply(supply,item.stack);
    for(const auto& enemy:combat.Enemies()) {
        for(const auto& item:enemy.inventory.Items()) Trading::AddMarketSupply(supply,item);
        for(const auto& item:enemy.wornEquipment.Items()) Trading::AddMarketSupply(supply,item);
        for(int slot=0;slot<ClothingSlotCount;++slot)
            if(enemy.body.clothingMask&(1u<<slot)) Trading::AddMarketSupply(supply,{ClothingType(slot),1});
        if(enemy.rifle) Trading::AddMarketSupply(supply,{ItemType::Rifle,1,0,30,true});
    }
    if(const auto* inventory=combat.SpawnedRescueInventory())
        for(const auto& item:inventory->Items()) Trading::AddMarketSupply(supply,item);
    if(!departing.trading.AdvanceMarketCycle(departing.trading.MarketCycle()+1,static_cast<std::uint32_t>(randomEngine()),supply)) {
        throw std::runtime_error("시세 주기를 갱신할 수 없습니다.");
    }
    departing.deferredWrites=false;
    departureSave=std::make_unique<Hideout>();
    if(!departing.Depart(departureSave.get()))throw std::runtime_error(departing.message);
    hideout=std::move(departing);
    loot=std::move(preparedLoot);
    LoadRaid();
}

void RaidScene::CommitLoad()
{
    if(departureSave) {
        if(!departureSave->Save())throw std::runtime_error(departureSave->message);
        departureSave.reset();
    }
}

void RaidScene::LoadRaid()
{
    LoadingTimer loadingTimer("Start raid");
    cityAmbience.Init();
    if (!raidMap) raidMap = RaidMapResources::Acquire();
    collisionWorld = raidMap->collision;
    const auto& checkpoint=IndustrialZone::MainCheckpoint();
    checkpointGate=collisionWorld.AddGate(IndustrialZone::CollisionBox(checkpoint,{0,1.5f,-3},{20,3,.4f}),!hideout.story.checkpointOpen);
    checkpointGuard.position=IndustrialZone::ToWorld(checkpoint,{2,0,2});
    checkpointGuard.position.y=collisionWorld.GroundHeight(checkpointGuard.position.x,checkpointGuard.position.z);
    checkpointGuard.rotation.y=checkpoint.yaw;
    checkpointGuard.clothingMask=DefaultClothingMask;
    checkpointGuardVisual.Init(PlayerAppearance::Male);
    checkpointGuardVisual.Update(0,checkpointGuard,{false,false,false,false,0,0,false});
    combat.SetScavsFriendly(hideout.story.hasPass);
    talkingScav=-1;
    guardDialogue=false;endingPhase=EndingPhase::None;endingFade=0;endingStalledSeconds=0;
    freeLook = false;
    hud.ResetAmmoIndicator();
    raid = RaidStatus{};
    hud.ResetRaidStatus();
    raid.phase = RaidPhase::Active;
    raid.assignedExit = hideout.spawn % static_cast<int>(IndustrialZone::Exits().size());
    player = std::make_unique<Player>();
    player->appearance = hideout.appearance;
    player->characterId = hideout.ActiveCharacterId();
    player->scale = hideout.activeScale;
    player->SetCollisionWorld(&collisionWorld);
    const auto& spawn=IndustrialZone::SpawnAt(hideout.spawn);
    player->position=spawn.position;player->rotation.y=spawn.yaw;
    player->GetInventory() = hideout.loadout;
    player->clothingMask = hideout.clothingMask;
    player->vitals = hideout.vitals;
    startingInventory = player->GetInventory();
    startingClothingMask = player->clothingMask;
    playerController.Reset();
    camera = Camera{};camera.yaw=90.f-spawn.yaw;camera.UpdateDirection();
    FollowCamera(camera);
    actions.Cancel();
    combat.SetLoadout(player->GetInventory());
    rescuePromptOpen=false;
    rescueRequested=false;
    corpseLootPanelOpen=false;
    lootingCorpse=-1;
    corpseTarget=-1;
    questKillCountSeen=0;
    summary = RaidSummary{};
    playerVisual.Reset();
    playerVisual.Init(hideout.ActiveCharacterId(),hideout.appearance);
    hud.PrepareInventoryPreview(*player,{});
    playerVisual.Update(0, *player, {false, combat.Equipped(), false, false, 0, 0, combat.HasRifle()});
    raid.exitDistance = glm::length(IndustrialZone::Exits()[raid.assignedExit].position - player->position);
    focusGeneration = Input::FocusGeneration();
    Time::Init();
}

void RaidScene::FollowCamera(Camera& target) const
{
    cameraController.Follow(target, *player);
    if (player->IsLooting()) {
        const auto* corpse = combat.Corpse(lootingCorpse);
        if (!corpse) return;
        const float yaw = glm::radians(corpse->body.rotation.y);
        const glm::vec3 forward(std::sin(yaw), 0, std::cos(yaw));
        const glm::vec3 side(forward.z, 0, -forward.x);
        const auto center = (player->position + corpse->body.position) * .5f - forward * .9f + glm::vec3(0, .35f, 0);
        const float direction = glm::dot(player->position - corpse->body.position, side) >= 0 ? 1.f : -1.f;
        target.position = center + side * (3.6f * direction) + forward * .65f + glm::vec3(0, 1.65f, 0);
        target.front = glm::normalize(center - target.position);
        target.up = {0, 1, 0};
        target.fieldOfView = 60.f;
    } else if (firstPerson) {
        target.position = playerVisual.FirstPersonCameraPosition(*player);
    } else {
        target.position.y = (std::max)(target.position.y, 0.25f);
        target.position=collisionWorld.ConstrainCamera(
            player->position+glm::vec3(0,player->GetEyeHeight(),0),target.position);
    }
}

void RaidScene::CloseCorpseLoot()
{
    playerVisual.SetFarmingPresentation(false);
    if (auto* corpse=combat.EditableCorpse(lootingCorpse)) corpse->visual->SetFarmingPresentation(false);
    if (lootingCorpse >= 0 && player) {
        player->SetLooting(false);
        camera = beforeLootCamera;
        if (player->vitals.Alive()) {
            player->position = beforeLootPosition;
            player->rotation.y = beforeLootRotation;
        }
        player->StopMovement();
        Input::SetCursorCaptured(Input::IsFocused() && !playerController.IsInventoryOpen());
    }
    lootingCorpse = -1;
    corpseLootPanelOpen=false;
    closeLootRequested = false;
    takeCorpseStack = 0;
    takeCorpseWeapon = false;
}
bool RaidScene::RequestClose()
{
    if(!raid.Finished() || summary.settlement==RaidSummary::Settlement::Saved)return true;
    summary.closeWarning=true;return false;
}
void RaidScene::LoadFailed(const std::string& error){
    if(EndingActive()){endingPhase=EndingPhase::Blocked;endingFade=0;hideout.message=error;Input::SetCursorCaptured(false);}
    else {summary.saveError=error;summary.closeWarning=true;}
}
void RaidScene::Shutdown()
{
    cityAmbience.Reset();
    actions.Cancel();dialogue.Stop();checkpointGuardVisual.Reset();combat.Reset();loot.Reset();departureSave.reset();
    GameplayScene::Shutdown();
}
