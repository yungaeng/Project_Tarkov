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
#include "RaidStatus.h"
#include "../Hideout/Hideout.h"
#include "RaidSummary.h"
#include "../Trading/TradingTypes.h"
#include "../Dialogue/DialogueSession.h"
#include "../Dialogue/DialogueView.h"
#include "../../Graphics/Texture.h"
#include <map>
#include <string>
#include <vector>

class SceneManager;
class RaidScene : public Scene
{
public:
    explicit RaidScene(SceneManager& manager);
    RaidScene(SceneManager& manager, Hideout carriedHideout);
    void Init() override;
    void Update(float dt) override;
    void Render() override;
    void Shutdown() override;
    bool RequestClose() override;
    bool BlocksQuitKey() const override {
        return rescuePromptOpen || hideoutPrompt != 0 || hideoutExitMenu ||
            hideoutPanel || hideoutStoragePanel || hideoutTradingPanel || lootingCorpse >= 0 ||
            dialogue.Active() || scavQuestPanelOpen || !hideout.ready;
    }

private:
    // Declared before the player so the collision world outlives it.
    CollisionWorld collisionWorld;
    std::unique_ptr<Player> player;
    PlayerController playerController;
    ThirdPersonCameraController cameraController;
    CharacterVisual playerVisual;
    Character hideoutSwitchNpc;
    CharacterVisual hideoutSwitchNpcVisual;
    Character hideoutMerchant;
    CharacterVisual hideoutMerchantVisual;
    std::vector<std::unique_ptr<Character>> hideoutResidentNpcs;
    std::vector<std::unique_ptr<CharacterVisual>> hideoutResidentVisuals;
    std::vector<int> hideoutResidentRooms;
    std::vector<int> hideoutResidentProfiles;
    struct ResidentWalk {
        glm::vec3 target{};
        float wait = 1.f;
        bool walking = false;
    };
    std::vector<ResidentWalk> residentWalks;
    std::vector<bool> invitedResidents;
    PlayerAppearance hideoutSwitchNpcAppearance = PlayerAppearance::Male;
    PlayerAppearance hideoutPromptAppearance = PlayerAppearance::Male;
    Shader shader;
    Mesh cubeMesh;
    Camera camera;
    // Free look changes only the rendered view; gameplay keeps using camera.
    Camera previewCamera;
    bool raidPortrait = false;
    bool freeLook = false;
    bool firstPerson = false;
    LootSystem loot;
    RaidHud hud;
    InventoryActions actions;
    CombatSystem combat;
    unsigned focusGeneration = 0;
    std::vector<WorldGeometry::Batch> mapBatches; // Current hideout geometry.
    std::shared_ptr<RaidMapResources> raidMap;
    WorldMaterials worldMaterials;
    Sky sky;
    RaidStatus raid;
    Hideout hideout;
    bool deployRequested = false;
    SceneManager& sceneManager;
    bool hasProvidedHideout = false;
    Inventory startingInventory;
    std::uint32_t startingClothingMask = 0;
    RaidSummary summary;
    bool retrySettlementSave = false;
    Trading::TradeSession tradeSession;
    std::map<int, Dialogue::Script> dialogueScripts;
    Dialogue::Session dialogue;
    Dialogue::View dialogueView;
    Dialogue::ViewInput pendingDialogueInput;
    Dialogue::GiftInput pendingGiftInput;
    std::map<std::string, std::unique_ptr<Texture>> dialoguePortraits;
    RaidHud::ScavQuestAction pendingScavQuestAction = RaidHud::ScavQuestAction::None;
    bool scavQuestPanelOpen = false;
    bool sleepRequested = false;
    int dialoguePerson = -1;
    int pendingRecoveryBackup = -1;
    std::size_t questKillCountSeen = 0;
    int lootingCorpse = -1, corpseTarget = -1;
    bool corpseLootPanelOpen = false;
    bool closeLootRequested = false;
    bool rescuePromptOpen = false;
    bool rescueRequested = false;
    StackId takeCorpseStack = 0;
    bool takeCorpseWeapon = false;
    glm::vec3 beforeLootPosition{0};
    float beforeLootRotation = 0;
    Camera beforeLootCamera;
    void CloseCorpseLoot();
    void StartRaid();
    void LoadRaid();
    void EnterHideout();
    void LoadHideout();
    void RebuildHideout(int activeBedRoom=-1);
    void ConfigureHideoutSwitchNpc();
    std::vector<int> HideoutBedScavProfiles() const;
    Character* HideoutBedTarget();
    CharacterVisual* HideoutBedTargetVisual();
    void BeginHideoutBedPoseTest(int room, int scavProfile = -1);
    void BeginHideoutBedLooting();
    void EndHideoutBedPoseTest();
    void UpdateHideout(float dt);
    void RenderHideoutMap(int width, int height);
    bool BeginScavDialogue(int profile);
    void UpdateDialogue();
    void FinishScavDialogue(Dialogue::FollowUp followUp);
    Dialogue::Context BuildDialogueContext(int profile) const;
    void ApplyDialogueEffect(int profile, const Dialogue::Effect& effect);
    Dialogue::Portrait GetDialoguePortrait(int profile, const std::string& face);
    void ToggleResidentInvite(int profile);
    void ApplyScavQuestAction();
    bool hideoutPanel = false;
    bool hideoutStoragePanel = false;
    bool hideoutTradingPanel = false;
    int hideoutFurnitureRoom = 0;
    int hideoutFurniture = -1;
    bool hideoutExitMenu = false;
    std::string hideoutBedPoseMessage;
    bool hideoutBedPoseActive = false;
    bool hideoutBedPoseLooting = false;
    bool hideoutBedCorpseAligned = false;
    bool hideoutBedScavSelectionOpen = false;
    bool hideoutBedScavMoved = false;
    float hideoutBedPoseElapsed = 0.f;
    bool hideoutBedTestPrompt = false;
    int hideoutBedTestRoom = -1;
    int hideoutBedSelectionRoom = -1;
    int hideoutBedScavProfile = -1;
    bool hideoutBedNpcMoved = false;
    glm::vec3 hideoutBedBeforePlayerPosition{0};
    float hideoutBedBeforePlayerRotation = 0.f;
    glm::vec3 hideoutBedBeforeNpcPosition{0};
    float hideoutBedBeforeNpcRotation = 0.f;
    glm::vec3 hideoutBedBeforeScavPosition{0};
    float hideoutBedBeforeScavRotation = 0.f;
    Camera hideoutBedBeforeCamera;
    std::string raidDoorMessage;
    int hideoutPrompt = 0;
    int hideoutPromptRoom = -1;
    int hideoutPromptProfile = -1;
    int hideoutNearbyScav = -1;
    int hideoutZone = 0;
    bool hideoutCameraInRoom = false;
    bool hideoutCameraModelHidden = false;
    float hideoutCameraBlend = 0.f;
    void FinishRaid(RaidPhase result);
    void FollowCamera(Camera& camera) const;
};
