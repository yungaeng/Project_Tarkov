#pragma once
#include "../Inventory/Inventory.h"
#include "../Trading/TradingTypes.h"
#include <array>
#include <memory>
#include <functional>
#include <vector>
#include "../../Graphics/Texture.h"
struct GLFWwindow;
class Player;
class Character;
class CombatSystem;
class InventoryActions;
class LootSystem;
struct RaidStatus;
struct RaidSummary;
class Hideout;
class CharacterVisual;
class Shader;
class Camera;
class CollisionWorld;
struct Enemy;
namespace HudWidgets { struct CharacterPreview; }
namespace InventoryCommands { struct Command; }

class RaidHud
{
public:
    std::string interactionHint;
    // Render records commands; the owning scene drains them at the next Update.
    void ApplyPending() { auto actions=std::move(pending);pending.clear();for(auto& action:actions)action(); }
    void DiscardPending() { pending.clear(); }
    enum class ScavQuestAction { None, Accept, Deliver, Complete, Close };
    RaidHud();
    ~RaidHud();
    RaidHud(const RaidHud&) = delete;
    RaidHud& operator=(const RaidHud&) = delete;
    void Init(GLFWwindow* window);
    void PrepareInventoryPreview(const Player& player, const std::string& modelFolder);
    void Render(Player& player, LootSystem& loot, CombatSystem& combat, InventoryActions& actions, bool inventoryOpen, RaidStatus& raid,
        const CollisionWorld& world, Shader& shader, Enemy* corpse = nullptr, int corpseTarget = -1, StackId* takeStack = nullptr,
        bool* takeWeapon = nullptr, bool* closeLoot = nullptr, bool* rescuePromptOpen = nullptr,
        bool* rescueRequested = nullptr, bool firstPerson = false, bool* pauseMenu = nullptr);
    void ResetAmmoIndicator();
    void ResetRaidStatus() { raidStatusVisible = false; raidStatusUntil = 0; }
    static float LootPanelWidth(float screenWidth) { return screenWidth * .42f < 520.f ? screenWidth * .42f : 520.f; }
    void RenderHideout(Hideout& hideout, Player& character, CharacterVisual& visual, Shader& shader,
        bool mapPanel = false, bool* exitMenuOpen = nullptr, int storageRoom = -1, int storageFurniture = -1,
        const CollisionWorld* world = nullptr);
    void RenderHideoutStorage(Hideout& hideout, int room, int furniture, Player& character,
        CharacterVisual& visual, Shader& shader, bool& panelOpen, bool& exitMenuOpen, const CollisionWorld& world);
    void RenderHideoutPauseMenu(bool& exitMenuOpen);
    bool HandlePauseEscape();
    void RenderTrading(Hideout& hideout, Trading::TradeSession& session, bool& panelOpen);
    ScavQuestAction RenderScavDialogue(const Hideout& hideout, int profileIndex);
    void SetHideoutHealthTab(bool health) { hideoutHealthTab = health; }
    void CloseStoredContainer() { storedContainerOpen = false; }
    bool RenderExtractionSummary(const RaidSummary& summary, Player& character, CharacterVisual& visual, Shader& shader,
        Character* rescuedCharacter = nullptr, CharacterVisual* rescuedVisual = nullptr, bool* retrySave = nullptr,
        bool showCharacterPreview = true);
    void Shutdown();
private:
    std::vector<std::function<void()>> pending;
    void Queue(std::function<void()> action) { pending.push_back(std::move(action)); }
    void RenderRaidStatus(const Player&, const CombatSystem&, const RaidStatus&);
    bool raidStatusVisible = false;
    double raidStatusUntil = 0;
    void RenderStoredContainer(Hideout& hideout, bool enabled, InventoryCommands::Command& command);
    Inventory storedContainerInventory;
    bool storedContainerInitialized = false;
    bool storedContainerOpen = false;
    int storedContainerSource = 1;
    StackId storedContainerId = 0;
    int storedContainerOwner = -1;
    void RenderInventoryPanel(Player&, LootSystem&, InventoryActions&, const CollisionWorld&, Enemy*,
        HudWidgets::CharacterPreview&, HudWidgets::CharacterPreview&, bool* takeWeapon, bool* closeLoot);
    Texture itemImages;
    std::array<Texture, Trading::TraderCount> traderPortraits;
    std::unique_ptr<CharacterVisual> inventoryPreviewVisual;
    int inventoryPreviewCharacter = -1;
    float inventoryPreviewRotation = 0.f;
    float enemyPreviewRotation = 0.f;
    bool contextReady = false;
    bool windowReady = false;
    bool rendererReady = false;
    bool hideoutHealthTab = false;
    char hideoutStashSearch[128]{};
    int hideoutStashCategory = 0;
    float hideoutPreviewRotation = 0.f;
    float reloadHoldSeconds = 0.f;
    float ammoDisplaySeconds = 0.f;
    bool reloadHoldTriggered = false;
    bool reloadingPreviousFrame = false;
};
