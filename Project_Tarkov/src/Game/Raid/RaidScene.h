#pragma once
#include "../../Scene/Scene.h"
#include "../../Physics/CollisionWorld.h"
#include "../Character/Player.h"
#include "../Character/PlayerController.h"
#include "../Combat/LootSystem.h"
#include "../UI/RaidHud.h"
#include "../Inventory/InventoryActions.h"
#include "../Combat/CombatSystem.h"
#include "../../Graphics/ThirdPersonCameraController.h"
#include "../../Animation/CharacterVisual.h"
#include "../../Graphics/Shader.h"
#include "../../Graphics/Mesh.h"
#include "../../Graphics/Camera.h"
#include <memory>
#include "../../Graphics/WorldGeometry.h"
#include "../World/RaidMapResources.h"
#include "../../Graphics/WorldMaterials.h"
#include "../../Graphics/Sky.h"
#include "../Raid/RaidStatus.h"
#include "../Hideout/Hideout.h"
#include "../Raid/RaidSummary.h"
#include "../Trading/TradingTypes.h"
#include "../Dialogue/DialogueSession.h"
#include "../World/HideoutLayout.h"
#include <functional>
#include "../UI/HudWidgets.h"
#include "../Dialogue/DialogueView.h"
#include "../../Graphics/Texture.h"
#include <map>
#include <string>
#include <vector>

#include "../World/GameplayScene.h"
#include "EndingPath.h"
#include "../../Core/CityAmbience.h"
class RaidScene final : public GameplayScene {
    friend struct CoastalCityValidation;
public:
    explicit RaidScene(SceneManager& m):GameplayScene(m){}
    RaidScene(SceneManager& m,Hideout state):GameplayScene(m,std::move(state)){}
    void Init() override;
    void Update(float dt) override;
    void Render() override;
    void Shutdown() override;
    void CommitLoad() override;
    void LoadFailed(const std::string& error) override;
    bool RequestClose() override;
    bool BlocksQuitKey() const override {return true;}
private:
    std::unique_ptr<Hideout> departureSave;
    Camera previewCamera;
    bool raidPortrait=false,freeLook=false,firstPerson=false;
    LootSystem loot;
    InventoryActions actions;
    CombatSystem combat;
    unsigned focusGeneration=0;
    RaidStatus raid;
    Inventory startingInventory;
    std::uint32_t startingClothingMask=0;
    RaidSummary summary;
    bool retrySettlementSave=false;
    std::size_t questKillCountSeen = 0;
    int lootingCorpse = -1, corpseTarget = -1;
    bool corpseLootPanelOpen = false;
    bool closeLootRequested = false;
    bool rescuePromptOpen = false;
    bool rescueRequested = false;
    bool pauseMenuOpen = false;
    void HandleEscape();
    StackId takeCorpseStack = 0;
    bool takeCorpseWeapon = false;
    glm::vec3 beforeLootPosition{0};
    float beforeLootRotation = 0;
    Camera beforeLootCamera;
    Character checkpointGuard;
    CharacterVisual checkpointGuardVisual;
    bool guardDialogue=false;
    int talkingScav=-1;
    Character scavDialogueBody;
    enum class EndingPhase { None,Walking,Blocked,Fading,Loading };
    EndingPhase endingPhase=EndingPhase::None;
    EndingPath endingPath;
    CityAmbience cityAmbience;
    float endingStalledSeconds=0,endingFade=0;
    bool endingRetryRequested=false,endingCancelRequested=false;
    bool EndingActive() const{return endingPhase!=EndingPhase::None;}
    bool BeginEndingWalk();
    int checkpointGate=-1;
    bool UpdateCheckpoint(float dt);
    void RenderCheckpointDialogue(int width,int height);

    std::map<int,Dialogue::Script> dialogueScripts;
    Dialogue::Session dialogue;
    Dialogue::View dialogueView;
    Dialogue::ViewInput pendingDialogueInput;
    HudWidgets::CharacterPreview dialogueModelPreview{};
    void PrepareRaid();
    void LoadRaid();
    void FinishRaid(RaidPhase result);
    void FollowCamera(Camera& camera) const;
    void CloseCorpseLoot();
};
