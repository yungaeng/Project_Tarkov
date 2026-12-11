#pragma once

#include "../Inventory/Inventory.h"
#include "../Character/PlayerAppearance.h"
#include "../Character/PlayerVitals.h"
#include <glm/vec3.hpp>
#include <array>
#include <string>
#include <vector>

namespace Trading {
constexpr int TraderCount = 3;
constexpr int LegacyTraderStashCapacity = 80;
constexpr int TraderStashCapacity = 800;
constexpr int StageColumns = 6;
constexpr int StageRows = 8;

enum class TraderId : int { WeaponAmmo, MedicalFood, ClothingGear };
enum class Tab : int { Trade, Quests };
enum class Objective : int { DeliverItem, KillEnemies, VisitLocation, ExtractSuccess };
enum class QuestStatus : int { Available, Active, ReadyToComplete, Completed, Failed };

using MarketSupply = std::array<int, ItemTypeCount>;
inline constexpr int MarketCountLimit = 1000000;
struct MarketItemState {
    int factorBps = 10000, previousBps = 10000;
    int closingStock = 0, openingStock = 0, raidSupply = 0, flowBps = 0;
};
struct MarketTradeHistory {
    int bought = 0, sold = 0; // Confirmed player purchases/sales this cycle.
    int recentBought = 0, recentSold = 0; // Decay by half at each departure.
};

// Counts physical units, including nested contents and loaded ammunition.
void AddMarketSupply(MarketSupply& supply, const ItemStack& item);

struct TraderState {
    TraderId id = TraderId::WeaponAmmo;
    std::string name;
    std::string portraitAssetKey;
    int loyalty = 1;
    Inventory stash;
};

struct QuestDef {
    int id = 0;
    TraderId trader = TraderId::WeaponAmmo;
    int personalOwner = -1; // -1 is a shared trader quest, 0..2 are rescued SCAVs.
    std::string title, description, intro, active, complete;
    Objective objective = Objective::DeliverItem;
    ItemType targetItem = ItemType::Bandage;
    int required = 1, rewardRubles = 0, rewardItemCount = 0;
    ItemType rewardItem = ItemType::Bandage;
    float targetX = 0.f, targetZ = 0.f, targetRadius = 10.f;
    int raidLimit = 1, failurePenalty = 1;
};

struct QuestProgress {
    int questId = 0;
    QuestStatus status = QuestStatus::Available;
    int count = 0;
    int raidsUsed = 0;
};

struct StagedItem {
    ItemStack stack{ItemType::Bandage, 0};
    int stageX = 0, stageY = 0;
    int originSlot = -100;
    int originSource = 1; // 1: storage, 2: PMC, 3..5: SCAV profiles.
};

struct TradeSession {
    bool open = false;
    TraderId trader = TraderId::WeaponAmmo;
    Tab tab = Tab::Trade;
    int sellSource = 1;
    std::vector<StagedItem> buy, sell;
    std::string message;
};

struct ScavProfile {
    const char* name = "";
    bool unlocked = false;
    bool deployLocked = false;
    int assignedRoom = -1;
    PlayerAppearance appearance = PlayerAppearance::Female;
    std::uint32_t clothingMask = DefaultClothingMask;
    glm::vec3 scale{1.f};
    Inventory inventory;
    PlayerVitals vitals;
};

struct PmcProfile {
    Inventory inventory;
    PlayerVitals vitals;
    std::uint32_t clothingMask = 0;
    glm::vec3 scale{1.f};
};
}
