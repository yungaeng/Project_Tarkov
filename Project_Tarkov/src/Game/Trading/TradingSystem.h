#pragma once
#include "TradingTypes.h"
#include <array>
#include <cstdint>
#include <iosfwd>

class Hideout;

namespace Trading {
class TradingSystem {
public:
    TradingSystem();
    void InitializeDefaults();
    void ResetAllTradersRandom(std::uint32_t seed);
    TraderState& GetTrader(TraderId id) { return traders_[static_cast<int>(id)]; }
    const TraderState& GetTrader(TraderId id) const { return traders_[static_cast<int>(id)]; }
    const std::vector<QuestDef>& QuestDefs() const { return questDefs_; }
    const std::vector<QuestProgress>& QuestProgresses() const { return questProgress_; }
    QuestProgress* FindProgress(int id);
    const QuestProgress* FindProgress(int id) const;
    std::int64_t Price(const ItemStack& item) const;
    std::int64_t Quote(const ItemStack& item, TraderId trader, bool buying) const;
    std::int64_t BuyTotal(const TradeSession& session) const;
    std::int64_t SellTotal(const TradeSession& session) const;
    int TrustBenefitBps(TraderId trader) const;
    int TrustLevel(TraderId trader) const;
    const char* TrustName(TraderId trader) const;
    int NextTrustThreshold(TraderId trader) const;
    std::uint64_t MarketCycle() const { return marketCycle_; }
    std::uint32_t MarketSeed() const { return marketSeed_; }
    const MarketItemState& Market(ItemType item) const { return market_[static_cast<int>(item)]; }
    const MarketTradeHistory& History(TraderId trader, ItemType item) const { return history_[static_cast<int>(trader)][static_cast<int>(item)]; }
    // Same cycle is idempotent; gaps and stale cycles are rejected.
    bool AdvanceMarketCycle(std::uint64_t cycle, std::uint32_t seed, const MarketSupply& raidSupply);
    bool StageFromTrader(TradeSession& session, int itemIndex, int x, int y);
    bool StageFromPlayer(TradeSession& session, Hideout& hideout, int itemIndex, int x, int y, int source = 1);
    // Resolve the active character to loadout, and inactive characters to profiles.
    static Inventory* PlayerInventory(Hideout& hideout, int source);
    bool UnstageBuy(TradeSession& session, int index);
    bool UnstageSell(TradeSession& session, Hideout& hideout, int index);
    void Rollback(TradeSession& session, Hideout& hideout);
    bool Commit(TradeSession& session, Hideout& hideout);
    bool AcceptQuest(int id, Hideout& hideout);
    bool DeliverQuest(int id, Hideout& hideout);
    bool CompleteQuest(int id, Hideout& hideout);
    void OnQuestDeparture(const Hideout& hideout);
    void ResetOwnerQuests(int person);
    std::vector<const QuestDef*> ExpiringQuests(const Hideout& hideout) const;
    void CompleteRaidQuests(Hideout& hideout);
    void OnRaidEnemyKilled(const Hideout& hideout);
    void OnRaidPosition(float x, float z, const Hideout& hideout);
    void OnRaidExtracted(const Hideout& hideout);
    void OnRaidFailed(const Hideout& hideout);
    bool Write(std::ostream& out) const;
    bool Read(std::istream& in);
private:
    static bool CanPlace(const std::vector<StagedItem>& stage, int x, int y, int w, int h);
    void Advance(Objective objective, int amount, const Hideout& hideout);
    std::array<TraderState, TraderCount> traders_;
    std::vector<QuestDef> questDefs_;
    std::vector<QuestProgress> questProgress_;
    std::uint64_t marketCycle_ = 0;
    std::uint32_t marketSeed_ = 0;
    std::array<MarketItemState, ItemTypeCount> market_{};
    std::array<std::array<MarketTradeHistory, ItemTypeCount>, TraderCount> history_{};
};
}
