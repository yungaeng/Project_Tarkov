#pragma once
#include "../../Scene/Scene.h"
#include "../../Physics/CollisionWorld.h"
#include "../Character/Player.h"
#include "../Character/PlayerController.h"
#include "../Combat/LootSystem.h"
#include "../UI/RaidHud.h"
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
#include "../Hideout/Hideout.h"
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

enum class HideoutUi { None, Deploy, SwitchChar, Dialogue, Trade, Storage, Inventory, Board, Gallery, ExitMenu, Bed };
#include "../World/GameplayScene.h"
class HideoutScene : public GameplayScene {
public:
    explicit HideoutScene(SceneManager& m):GameplayScene(m){}
    HideoutScene(SceneManager& m,Hideout state):GameplayScene(m,std::move(state)){}
    void Init() override;
    void Update(float dt) override;
    void Render() override;
    void Shutdown() override;
    bool RequestClose() override;
    void LoadFailed(const std::string& error) override;
    bool BlocksQuitKey() const override {return true;}
private:
    friend class GalleryScene;
    friend struct CoastalCityValidation;
    bool deployRequested=false;
    std::vector<WorldGeometry::Batch> mapBatches;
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
    int hideoutFurnitureRoom = 0;
    int HideoutStorageIndex() const {
        return hideoutInteraction.kind==HideoutLayout::Kind::Storage?hideoutInteraction.index:-1;
    }
    std::string hideoutBedPoseMessage;
    bool hideoutBedPoseActive = false;
    bool hideoutBedPoseLooting = false;
    bool hideoutBedCorpseAligned = false;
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
    HideoutUi hideoutUi=HideoutUi::None;
    HideoutUi previousHideoutUi=HideoutUi::None;
    std::vector<std::function<void()>> pendingHideoutActions;
    void QueueHideout(std::function<void()> action) { pendingHideoutActions.push_back(std::move(action)); }
    void SetHideoutUi(HideoutUi next);
    void UpdateHideoutServices(float dt);
    bool RenderHideoutJournal();
    bool newGameConfirmed=false;
    bool newGameRequested=false;
    std::uint64_t syncedInventoryRevision=~std::uint64_t(0);
    double lastHideoutSave=0;
    double lastRelationshipTime=0;
    int observedClockDay=0;
    std::array<double,3> togetherElapsed{};
    bool dialogueReplay=false;
    bool dialogueCancelled=false;
    int replayPerson=-1,replayBit=-1;
    bool BeginMemory(int person,int bit);
    HideoutLayout::Interaction hideoutInteraction;
    std::array<int,4> roomGates{{-1,-1,-1,-1}};
    std::array<bool,4> appliedRoomLocks{};
    std::array<std::vector<WorldGeometry::Batch>,4> bedBlankets;
    HudWidgets::CharacterPreview dialogueModelPreview{};
    Character dialoguePortraitBody;
    CharacterVisual dialoguePortraitVisual;
    int cachedBedRoom=-2;
    void PrepareBedVisual(int room);
    int hideoutPromptRoom = -1;
    int hideoutPromptProfile = -1;
    int hideoutNearbyScav = -1;
    int hideoutZone = 0;
    bool hideoutCameraInRoom = false;
    bool hideoutCameraModelHidden = false;
    float hideoutCameraBlend = 0.f;

    void StartRaid();
    void EnterHideout();
    void LoadHideout();
    void RebuildHideout(int activeBedRoom=-1);
    void ConfigureHideoutSwitchNpc();
    std::vector<int> HideoutBedScavProfiles() const;
    Character* HideoutBedTarget();
    CharacterVisual* HideoutBedTargetVisual();
    void BeginHideoutBedPoseTest(int room,int scavProfile=-1);
    void BeginHideoutBedLooting();
    void EndHideoutBedPoseTest();
    void UpdateHideout(float dt);
    void RenderHideoutMap(int width,int height);
    bool BeginScavDialogue(int profile,bool replay=false,const std::string& entry="entry");
    void UpdateDialogue();
    void FinishScavDialogue(Dialogue::Result result);
    Dialogue::Context BuildDialogueContext(int profile) const;
    bool ApplyDialogueResult(int profile,const Dialogue::Result& result);
    std::map<ItemType,int> reservedGifts;
    Dialogue::Portrait GetDialoguePortrait(int profile,const std::string& face) const;
    Dialogue::Portrait LoadDialoguePortrait(int profile,const std::string& face);
    void ToggleResidentInvite(int profile);
    void ApplyScavQuestAction();
};
