#include "../Inventory/ItemSerialization.h"
#include "TradingSystem.h"
#include "../Hideout/Hideout.h"
#include <algorithm>
#include <istream>
#include <limits>
#include <ostream>
#include <random>
#include <cmath>
#include <sstream>

namespace Trading {
namespace {
constexpr int ItemId(ItemType item) { return static_cast<int>(item); }
int AddCount(int a, int b) { return static_cast<int>((std::min)(std::int64_t(MarketCountLimit), std::int64_t(a) + b)); }
int TraderReference(ItemType type) {
    switch(type) {
    case ItemType::Ammo: return 79;
    case ItemType::Bandage: return 18;
    case ItemType::Water: return 7;
    case ItemType::Food: return 6;
    case ItemType::Magazine: case ItemType::PistolMagazine: return 3;
    default: return 2;
    }
}
int RaidReference(ItemType type) {
    switch(type) {
    case ItemType::Ammo: return 350; // Loose, magazine and enemy rifle rounds.
    case ItemType::Bandage: case ItemType::Water: case ItemType::Rifle: return 6;
    case ItemType::Magazine: return 11;
    case ItemType::Shirt: case ItemType::Trousers: case ItemType::Boots:
    case ItemType::Vest: return 6;
    default: return 1;
    }
}
bool QuestOwnerAvailable(const QuestDef& quest, const Hideout& hideout) {
    return quest.personalOwner < 0 ||
        (quest.personalOwner < static_cast<int>(hideout.scavProfiles.size()) &&
         hideout.scavProfiles[quest.personalOwner].unlocked);
}

}

void AddMarketSupply(MarketSupply& supply, const ItemStack& item) {
    if (!IsActiveItemType(item.type) || item.quantity <= 0) return;
    supply[ItemId(item.type)] = AddCount(supply[ItemId(item.type)], item.quantity);
    if (IsWeapon(item.type) || IsMagazine(item.type)) {
        const int rounds = (std::max)(0, (std::min)(item.rounds, MagazineCapacity(item.type)));
        supply[ItemId(ItemType::Ammo)] = AddCount(supply[ItemId(ItemType::Ammo)], rounds * item.quantity);
        if (IsWeapon(item.type) && item.magazineInserted)
            supply[ItemId(MagazineType(item.type))] = AddCount(supply[ItemId(MagazineType(item.type))], item.quantity);
    }
    for (const auto& child : item.contents) AddMarketSupply(supply, child);
}

TradingSystem::TradingSystem() { InitializeDefaults(); }

void TradingSystem::InitializeDefaults() {
    marketCycle_ = 0; marketSeed_ = 0; market_ = {}; history_ = {};
    traders_[0] = {TraderId::WeaponAmmo, "무기·탄약 상인", "trader_weapon", 1, {}};
    traders_[1] = {TraderId::MedicalFood, "의료·식량 상인", "trader_medical", 1, {}};
    traders_[2] = {TraderId::ClothingGear, "의류·장구 상인", "trader_gear", 1, {}};
    for (auto& trader : traders_) trader.stash.SetSlotCapacity(TraderStashCapacity);

    questDefs_.clear();
    questDefs_.push_back({101, TraderId::WeaponAmmo,-1,"초기 탄약 확보","공용 탄약 30발을 납품하십시오.","탄약이 필요해.","탄약을 가져왔나?","좋아, 이 정도면 버틸 수 있겠어.",Objective::DeliverItem,ItemType::Ammo,30,15000,1,ItemType::Magazine});
    questDefs_.push_back({102, TraderId::WeaponAmmo,-1,"산업단지 소탕","PMC로 적대 인원 3명을 처치하십시오.","산업단지의 위협을 줄여 줘.","계속 소탕해.","깔끔하게 처리했군.",Objective::KillEnemies,ItemType::Ammo,3,25000,1,ItemType::Rifle});
    questDefs_.push_back({201, TraderId::MedicalFood,-1,"비상 의료 물자","붕대 3개를 납품하십시오.","붕대를 구해 줘.","붕대를 기다리고 있어.","고마워. 치료에 도움이 되겠어.",Objective::DeliverItem,ItemType::Bandage,3,12000,2,ItemType::Water});
    questDefs_.push_back({301, TraderId::ClothingGear,-1,"중앙 공장 정찰","PMC로 중앙 공장 주변을 정찰하고 생환하십시오.","공장 주변을 확인하고 돌아와.","정찰은 끝났나?","살아 돌아왔군. 수고했어.",Objective::VisitLocation,ItemType::Ammo,1,20000,1,ItemType::Backpack,0.f,0.f,25.f});

    questDefs_.push_back({401,TraderId::MedicalFood,0,"응급 처치 물자","붕대 2개를 가져다주십시오.","다친 사람을 치료할 붕대가 필요해요.","붕대를 찾았나요?","덕분에 동료를 살릴 수 있겠어요.",Objective::DeliverItem,ItemType::Bandage,2,8000,2,ItemType::Food});
    questDefs_.push_back({402,TraderId::WeaponAmmo,1,"위협 제거","PMC로 적대 인원 2명을 처치하십시오.","복도 밖의 적을 정리해 주세요.","아직 안심할 수 없어요.","이제 조금은 안전하겠네요.",Objective::KillEnemies,ItemType::Ammo,2,10000,1,ItemType::Magazine});
    questDefs_.push_back({403,TraderId::ClothingGear,2,"공장 외곽 정찰","PMC로 중앙 공장 주변을 확인하고 생환하십시오.","공장 외곽의 접근로를 확인해 주세요.","정찰 결과를 기다리고 있어요.","정보가 큰 도움이 되겠어요.",Objective::VisitLocation,ItemType::Ammo,1,12000,1,ItemType::Helmet,0.f,0.f,30.f});
    questDefs_.push_back({501,TraderId::ClothingGear,-1,"통행증 발급","식량 5개를 납품해 동쪽 정문 통행증을 발급받으십시오.","도시를 나가려면 신원 보증이 필요하지.","식량을 준비했나?","약속한 물건이군. 통행증이다. 동쪽 정문 초병에게 보여 줘.",Objective::DeliverItem,ItemType::Food,5,5000,0,ItemType::Food});
    for(auto& def:questDefs_) {
        def.raidLimit=def.id==102?3:(def.id==101||def.id==201||def.id==402?2:1);
        def.failurePenalty=def.raidLimit;
    }
    questProgress_.clear();
    for (const auto& def : questDefs_) questProgress_.push_back({def.id,QuestStatus::Available,0});
    ResetAllTradersRandom(20261113u);
}

void TradingSystem::ResetAllTradersRandom(std::uint32_t seed) {
    std::mt19937 rng(seed);
    struct Stock { ItemType item; int low, high, stacksLow, stacksHigh; };
    const std::array<std::vector<Stock>,TraderCount> pools{{
        {{ItemType::Rifle,1,1,1,2},{ItemType::Magazine,1,1,2,4},{ItemType::Pistol,1,1,1,2},{ItemType::PistolMagazine,1,1,2,4},{ItemType::Ammo,15,30,2,5}},
        {{ItemType::Bandage,1,5,3,6},{ItemType::Water,1,2,3,6},{ItemType::Food,1,2,2,4}},
        {{ItemType::Shirt,1,1,1,2},{ItemType::Trousers,1,1,1,2},{ItemType::Vest,1,1,1,2},{ItemType::Helmet,1,1,1,2},{ItemType::Backpack,1,1,1,2},{ItemType::Boots,1,1,1,2}}
    }};
    for (int t=0;t<TraderCount;++t) {
        auto& stash=traders_[t].stash;
        stash=Inventory{}; stash.SetSlotCapacity(TraderStashCapacity);
        for (const auto& entry:pools[t]) {
            const int stackCount=std::uniform_int_distribution<int>(entry.stacksLow,entry.stacksHigh)(rng);
            for (int i=0;i<stackCount;++i) {
                const int count=std::uniform_int_distribution<int>(entry.low,entry.high)(rng);
                if (!stash.TryAdd({entry.item,count})) break;
            }
        }
    }
}

QuestProgress* TradingSystem::FindProgress(int id) { for (auto& p:questProgress_) if (p.questId==id) return &p; return nullptr; }
const QuestProgress* TradingSystem::FindProgress(int id) const { for (const auto& p:questProgress_) if (p.questId==id) return &p; return nullptr; }
std::int64_t TradingSystem::Price(const ItemStack& item) const {
    MarketSupply units{}; AddMarketSupply(units, item);
    std::int64_t total = 0;
    for(int i=0;i<ItemTypeCount;++i)
        total += std::int64_t(GetItemDefinition(static_cast<ItemType>(i)).price) * market_[i].factorBps / 10000 * units[i];
    return total;
}
int TradingSystem::TrustBenefitBps(TraderId trader) const {
    const int level=TrustLevel(trader);
    if(level<0) return level*500;
    constexpr int benefits[]={0,0,200,500,800,1000};
    return benefits[level];
}
int TradingSystem::TrustLevel(TraderId trader) const {
    const int score=(std::clamp)(GetTrader(trader).loyalty,-10,10);
    if(score<=-6) return -3;
    if(score<=-3) return -2;
    if(score<0) return -1;
    if(score>=10) return 5;
    if(score>=7) return 4;
    if(score>=4) return 3;
    if(score>=2) return 2;
    return 1;
}
const char* TradingSystem::TrustName(TraderId trader) const {
    switch(TrustLevel(trader)) {
    case -3:return "적대";case -2:return "불신";case -1:return "경계";
    case 2:return "안면";case 3:return "단골";case 4:return "신뢰";case 5:return "동맹";
    default:return "초면";
    }
}
int TradingSystem::NextTrustThreshold(TraderId trader) const {
    switch(TrustLevel(trader)) {
    case -3:return -5;case -2:return -2;case -1:return 0;
    case 1:return 2;case 2:return 4;case 3:return 7;default:return 10;
    }
}
std::int64_t TradingSystem::Quote(const ItemStack& item, TraderId trader, bool buying) const {
    // Round each physical unit, so splitting stacks cannot change the quote.
    MarketSupply units{}; AddMarketSupply(units, item);
    const int benefit = TrustBenefitBps(trader);
    const int rate = buying ? 11000 * (10000-benefit) / 10000 : 7000 * (10000+benefit) / 10000;
    std::int64_t total = 0;
    for(int i=0;i<ItemTypeCount;++i) {
        const auto numerator = std::int64_t(GetItemDefinition(static_cast<ItemType>(i)).price) * market_[i].factorBps * rate;
        const auto unit = buying ? (numerator + 99999999) / 100000000 : numerator / 100000000;
        total += unit * units[i];
    }
    return total;
}
std::int64_t TradingSystem::BuyTotal(const TradeSession& s) const { std::int64_t total=0;for(const auto& i:s.buy) total+=Quote(i.stack,s.trader,true);return total; }
std::int64_t TradingSystem::SellTotal(const TradeSession& s) const { std::int64_t total=0;for(const auto& i:s.sell) total+=Quote(i.stack,s.trader,false);return total; }

bool TradingSystem::AdvanceMarketCycle(std::uint64_t cycle, std::uint32_t seed, const MarketSupply& raidSupply) {
    if(cycle == marketCycle_) return true;
    if(marketCycle_ == (std::numeric_limits<std::uint64_t>::max)() || cycle != marketCycle_ + 1) return false;
    for(int count : raidSupply) if(count < 0 || count > MarketCountLimit) return false;
    MarketSupply closing{}, opening{};
    for(const auto& trader : traders_) for(const auto& item : trader.stash.Items()) AddMarketSupply(closing,item);
    ResetAllTradersRandom(seed);
    for(const auto& trader : traders_) for(const auto& item : trader.stash.Items()) AddMarketSupply(opening,item);
    for(int i=0;i<ItemTypeCount;++i) {
        int bought=0, sold=0;
        for(auto& trader : history_) {
            auto& h=trader[i];
            h.recentBought=AddCount(h.recentBought/2,h.bought);
            h.recentSold=AddCount(h.recentSold/2,h.sold);
            h.bought=h.sold=0;
            bought=AddCount(bought,h.recentBought); sold=AddCount(sold,h.recentSold);
        }
        const auto type=static_cast<ItemType>(i);
        const double stockRatio=std::clamp((.75*opening[i]+.25*closing[i])/TraderReference(type),0.,3.);
        const double raidRatio=std::clamp(double(raidSupply[i])/RaidReference(type),0.,3.);
        const int flow=static_cast<int>(std::lround(1000.*std::clamp(double(bought-sold)/TraderReference(type),-1.,1.)));
        const int factor=std::clamp(static_cast<int>(std::lround(10000.+6000.*(.65*(1.-stockRatio)+.35*(1.-raidRatio))))+flow,6000,18000);
        market_[i]={factor,market_[i].factorBps,closing[i],opening[i],raidSupply[i],flow};
    }
    marketCycle_=cycle; marketSeed_=seed;
    return true;
}

bool TradingSystem::CanPlace(const std::vector<StagedItem>& stage,int x,int y,int w,int h) {
    if(x<0||y<0||w<1||h<1||x+w>StageColumns||y+h>StageRows)return false;
    for(const auto& item:stage) {
        const auto size=ItemFootprint(item.stack.type);
        if(x<item.stageX+size.width&&x+w>item.stageX&&y<item.stageY+size.height&&y+h>item.stageY)return false;
    }
    return true;
}

bool TradingSystem::StageFromTrader(TradeSession& s,int index,int x,int y) {
    auto& items=GetTrader(s.trader).stash;
    if(index<0||index>=static_cast<int>(items.Items().size()))return false;
    const ItemStack source=items.Items()[index];const auto size=ItemFootprint(source.type);
    if(!CanPlace(s.buy,x,y,size.width,size.height)||!CanPlace(s.sell,x,y,size.width,size.height))return false;
    StagedItem staged{source,x,y,source.slot};
    if(!items.Remove(source.id,source.quantity))return false;
    s.buy.push_back(staged);return true;
}
Inventory* TradingSystem::PlayerInventory(Hideout& h,int source) {
    if(source==1)return &h.storage;
    if(source==2)return h.appearance==PlayerAppearance::Male ? &h.loadout : &h.pmcProfile.inventory;
    const int person=source-3;
    if(person<0||person>=static_cast<int>(h.scavProfiles.size())||!h.scavProfiles[person].unlocked)return nullptr;
    return h.appearance==PlayerAppearance::Female && h.activeScav==person ? &h.loadout : &h.scavProfiles[person].inventory;
}
bool TradingSystem::StageFromPlayer(TradeSession& s,Hideout& hideout,int index,int x,int y,int owner) {
    auto* inventory=PlayerInventory(hideout,owner);
    if(!inventory)return false;
    auto& stash=*inventory;
    if(index<0||index>=static_cast<int>(stash.Items().size()))return false;
    const ItemStack source=stash.Items()[index];const auto size=ItemFootprint(source.type);
    if(!source.contents.empty()) {
        s.message="내용물을 먼저 꺼낸 뒤 판매하세요.";
        return false;
    }
    if(!CanPlace(s.sell,x,y,size.width,size.height)||!CanPlace(s.buy,x,y,size.width,size.height))return false;
    StagedItem staged{source,x,y,source.slot,owner};
    if(!stash.Remove(source.id,source.quantity))return false;
    s.sell.push_back(staged);return true;
}
bool TradingSystem::UnstageBuy(TradeSession& s,int i) {
    if(i<0||i>=static_cast<int>(s.buy.size()))return false;
    auto& stash=GetTrader(s.trader).stash;auto item=s.buy[i];item.stack.slot=item.originSlot;
    if(!stash.TryAdd(item.stack)){item.stack.slot=-100;if(!stash.TryAdd(item.stack))return false;}
    s.buy.erase(s.buy.begin()+i);return true;
}
bool TradingSystem::UnstageSell(TradeSession& s,Hideout& hideout,int i) {
    if(i<0||i>=static_cast<int>(s.sell.size()))return false;
    auto* inventory=PlayerInventory(hideout,s.sell[i].originSource);
    if(!inventory)return false;
    auto& stash=*inventory;
    auto item=s.sell[i];item.stack.slot=item.originSlot;
    if(!stash.TryAdd(item.stack)){item.stack.slot=-100;if(!stash.TryAdd(item.stack))return false;}
    s.sell.erase(s.sell.begin()+i);return true;
}
void TradingSystem::Rollback(TradeSession& s,Hideout& hideout) {
    while(!s.buy.empty()) if(!UnstageBuy(s,static_cast<int>(s.buy.size())-1))break;
    while(!s.sell.empty()) if(!UnstageSell(s,hideout,static_cast<int>(s.sell.size())-1))break;
}

bool TradingSystem::Commit(TradeSession& s,Hideout& hideout) {
    if(s.buy.empty()&&s.sell.empty())return false;
    const auto net=static_cast<std::int64_t>(BuyTotal(s))-SellTotal(s);
    if(net>hideout.rubles){s.message="루블이 부족합니다.";return false;}
    if(net<0&&hideout.rubles>(std::numeric_limits<std::int64_t>::max)()+net){s.message="정산 금액 범위를 초과했습니다.";return false;}
    Hideout updated=hideout;
    for(auto item:s.buy){item.stack.slot=-100;if(!updated.storage.TryAdd(item.stack)){s.message="창고에 구매 물품을 넣을 공간이 없습니다.";return false;}}
    auto& trader=updated.trading.GetTrader(s.trader).stash;
    for(auto item:s.sell){item.stack.slot=-100;if(!trader.TryAdd(item.stack)){s.message="상인 창고에 판매 물품을 넣을 공간이 없습니다.";return false;}}
    updated.rubles-=net;
    // Reservation and rollback never touch history. Persist it with the money/items.
    auto record=[&](const std::vector<StagedItem>& stage,bool buying) {
        MarketSupply units{}; for(const auto& item:stage) AddMarketSupply(units,item.stack);
        for(int i=0;i<ItemTypeCount;++i) {
            auto& h=updated.trading.history_[static_cast<int>(s.trader)][i];
            if(buying) h.bought=AddCount(h.bought,units[i]);
            else h.sold=AddCount(h.sold,units[i]);
        }
    };
    record(s.buy,true); record(s.sell,false);
    if(!updated.Save()){s.message=updated.message;return false;}
    hideout=std::move(updated);s.buy.clear();s.sell.clear();s.message="거래를 완료했습니다.";return true;
}

bool TradingSystem::AcceptQuest(int id,Hideout& h) {
    const auto definition=std::find_if(questDefs_.begin(),questDefs_.end(),[&](const auto& q){return q.id==id;});
    if (definition==questDefs_.end() || !QuestOwnerAvailable(*definition,h)) return false;
    auto* progress=FindProgress(id);if(!progress||(progress->status!=QuestStatus::Available&&progress->status!=QuestStatus::Failed))return false;
    Hideout updated=h;auto* p=updated.trading.FindProgress(id);p->status=QuestStatus::Active;p->count=0;p->raidsUsed=0;
    if(!updated.Save())return false;h=std::move(updated);return true;
}
bool TradingSystem::DeliverQuest(int id,Hideout& h) {
    const auto it=std::find_if(questDefs_.begin(),questDefs_.end(),[&](const auto& q){return q.id==id;});
    const auto* p=FindProgress(id);if(it==questDefs_.end()||!p||!QuestOwnerAvailable(*it,h)||p->status!=QuestStatus::Active||it->objective!=Objective::DeliverItem)return false;
    Hideout updated=h;if(updated.storage.Count(it->targetItem)<it->required)return false;
    if(updated.storage.Take(it->targetItem,it->required)!=it->required)return false;
    auto* progress=updated.trading.FindProgress(id);progress->count=it->required;progress->status=QuestStatus::ReadyToComplete;
    if(!updated.Save())return false;h=std::move(updated);return true;
}
bool TradingSystem::CompleteQuest(int id,Hideout& h) {
    const auto it=std::find_if(questDefs_.begin(),questDefs_.end(),[&](const auto& q){return q.id==id;});
    const auto* p=FindProgress(id);if(it==questDefs_.end()||!p||!QuestOwnerAvailable(*it,h)||p->status!=QuestStatus::ReadyToComplete)return false;
    Hideout updated=h;if(updated.rubles>(std::numeric_limits<std::int64_t>::max)()-it->rewardRubles)return false;
    updated.rubles+=it->rewardRubles;
    if(it->rewardItemCount>0&&!updated.storage.TryAdd({it->rewardItem,it->rewardItemCount})){h.message="보상 아이템을 넣을 창고 공간이 없습니다.";return false;}
    auto* progress=updated.trading.FindProgress(id);progress->status=QuestStatus::Completed;
    auto& trader=updated.trading.GetTrader(it->trader);trader.loyalty=(std::clamp)(trader.loyalty+1,-10,10);
    if(id==501)updated.story.hasPass=true;
    if(!updated.Save())return false;h=std::move(updated);return true;
}

void TradingSystem::Advance(Objective objective,int amount,const Hideout& hideout) {
    for(auto& p:questProgress_) {
        if(p.status!=QuestStatus::Active)continue;
        const auto it=std::find_if(questDefs_.begin(),questDefs_.end(),[&](const auto& q){return q.id==p.questId;});
        if(it==questDefs_.end()||!QuestOwnerAvailable(*it,hideout)||it->objective!=objective)continue;
        p.count=(std::min)(it->required,p.count+amount);
        if(p.count>=it->required)p.status=QuestStatus::ReadyToComplete;
    }
}
void TradingSystem::OnRaidEnemyKilled(const Hideout& hideout){Advance(Objective::KillEnemies,1,hideout);}
void TradingSystem::OnRaidPosition(float x,float z,const Hideout& hideout) {
    for(auto& p:questProgress_) {
        if(p.status!=QuestStatus::Active)continue;
        const auto it=std::find_if(questDefs_.begin(),questDefs_.end(),[&](const auto& q){return q.id==p.questId;});
        if(it==questDefs_.end()||!QuestOwnerAvailable(*it,hideout)||it->objective!=Objective::VisitLocation||p.count)continue;
        const float dx=x-it->targetX,dz=z-it->targetZ;if(dx*dx+dz*dz<=it->targetRadius*it->targetRadius)p.count=1;
    }
}
void TradingSystem::OnRaidExtracted(const Hideout& hideout){
    Advance(Objective::ExtractSuccess,1,hideout);
    for(auto& p:questProgress_) {
        if(p.status!=QuestStatus::Active||p.count==0)continue;
        const auto it=std::find_if(questDefs_.begin(),questDefs_.end(),[&](const auto& q){return q.id==p.questId;});
        if(it!=questDefs_.end()&&QuestOwnerAvailable(*it,hideout)&&it->objective==Objective::VisitLocation)p.status=QuestStatus::ReadyToComplete;
    }
}
void TradingSystem::OnRaidFailed(const Hideout& hideout){
    for(auto& p:questProgress_) {
        if(p.status!=QuestStatus::Active||p.count==0)continue;
        const auto it=std::find_if(questDefs_.begin(),questDefs_.end(),[&](const auto& q){return q.id==p.questId;});
        if(it!=questDefs_.end()&&QuestOwnerAvailable(*it,hideout)&&it->objective==Objective::VisitLocation)p.count=0;
    }
}

std::vector<const QuestDef*> TradingSystem::ExpiringQuests(const Hideout& hideout) const {
    std::vector<const QuestDef*> result;
    for(const auto& p:questProgress_) {
        if(p.status!=QuestStatus::Active) continue;
        const auto def=std::find_if(questDefs_.begin(),questDefs_.end(),[&](const auto& q){return q.id==p.questId;});
        if(def!=questDefs_.end()&&QuestOwnerAvailable(*def,hideout)&&p.raidsUsed>=def->raidLimit) result.push_back(&*def);
    }
    return result;
}

void TradingSystem::OnQuestDeparture(const Hideout& hideout) {
    // The last return still allows delivery/reporting. Only committing the next
    // eligible (PMC) departure expires an unfinished objective.
    for(auto& p:questProgress_) {
        if(p.status!=QuestStatus::Active) continue;
        const auto def=std::find_if(questDefs_.begin(),questDefs_.end(),[&](const auto& q){return q.id==p.questId;});
        if(def==questDefs_.end()||!QuestOwnerAvailable(*def,hideout)) continue;
        if(p.raidsUsed>=def->raidLimit) {
            p.status=QuestStatus::Failed;
            auto& trader=GetTrader(def->trader);
            trader.loyalty=(std::clamp)(trader.loyalty-def->failurePenalty,-10,10);
        } else ++p.raidsUsed;
    }
}

void TradingSystem::ResetOwnerQuests(int person) {
    for (auto& progress : questProgress_) {
        const auto definition=std::find_if(questDefs_.begin(),questDefs_.end(),
            [&](const auto& quest){return quest.id==progress.questId;});
        if (definition==questDefs_.end() || definition->personalOwner!=person) continue;
        progress.status=QuestStatus::Available;
        progress.count=0;
        progress.raidsUsed=0;
    }
}

void TradingSystem::CompleteRaidQuests(Hideout& hideout) {
    for(auto& p:questProgress_) {
        if(p.status!=QuestStatus::ReadyToComplete) continue;
        const auto def=std::find_if(questDefs_.begin(),questDefs_.end(),[&](const auto& q){return q.id==p.questId;});
        if(def==questDefs_.end() || !QuestOwnerAvailable(*def,hideout) || def->objective==Objective::DeliverItem) continue;
        if(hideout.rubles>(std::numeric_limits<std::int64_t>::max)()-def->rewardRubles) continue;
        if(def->rewardItemCount>0 && !hideout.storage.TryAdd({def->rewardItem,def->rewardItemCount}))
            hideout.floorLoot.Spawn({3.f,.2f,2.f},{def->rewardItem,def->rewardItemCount});
        hideout.rubles+=def->rewardRubles;
        auto& trader=GetTrader(def->trader);trader.loyalty=(std::clamp)(trader.loyalty+1,-10,10);
        p.status=QuestStatus::Completed;
        if(def->id==501)hideout.story.hasPass=true;
    }
}

bool TradingSystem::Write(std::ostream& out) const {
    auto writeInventory=[&](const Inventory& inv){out<<inv.SlotCapacity()<<' '<<inv.Items().size()<<'\n';for(const auto& i:inv.Items()){out<<ItemId(i.type)<<' '<<i.quantity<<' '<<i.slot<<' '<<i.rounds<<' '<<i.magazineInserted<<' '<<static_cast<int>(i.fireMode)<<'\n';WriteItemContents(out,i);}};
    out<<"TRADING 4\n";
    out<<"TRADERS "<<traders_.size()<<'\n';
    for(const auto& t:traders_){out<<t.loyalty<<'\n';writeInventory(t.stash);}
    out<<"QUESTS "<<questProgress_.size()<<'\n';
    for(const auto& p:questProgress_)out<<p.questId<<' '<<static_cast<int>(p.status)<<' '<<p.count<<' '<<p.raidsUsed<<'\n';
    out<<"MARKET 2 "<<marketCycle_<<' '<<marketSeed_<<' '<<market_.size()<<'\n';
    for(const auto& m:market_) out<<m.factorBps<<' '<<m.previousBps<<' '<<m.closingStock<<' '<<m.openingStock<<' '<<m.raidSupply<<' '<<m.flowBps<<'\n';
    out<<"HISTORY "<<history_.size()<<' '<<history_[0].size()<<'\n';
    for(const auto& trader:history_) for(const auto& h:trader) out<<h.bought<<' '<<h.sold<<' '<<h.recentBought<<' '<<h.recentSold<<'\n';
    return static_cast<bool>(out);
}
bool TradingSystem::Read(std::istream& in) {
    std::string marker;int version=0;if(!(in>>marker>>version)||marker!="TRADING"||(version<1||version>4))return false;
    TradingSystem next;
    auto readInventory=[&](Inventory& inv){
        int capacity=0,count=0;
        if(!(in>>capacity>>count)||capacity<LegacyTraderStashCapacity||count<0||count>10000)return false;
        inv=Inventory{};
        if(!inv.SetSlotCapacity(capacity))return false;
        for(int n=0;n<count;++n){
            int type,slot,inserted,mode;
            ItemStack item{ItemType::Bandage,0};
            if(!(in>>type>>item.quantity>>slot>>item.rounds>>inserted>>mode)||type<0||
                item.quantity<1||(type<ItemTypeCount && item.quantity>GetItemDefinition(static_cast<ItemType>(type)).maxStack)||
                inserted<0||inserted>1||mode<0||mode>2)return false;
            if(type>=ItemTypeCount){if(version>=2 && !SkipItemContents(in))return false;continue;}
            item.type=static_cast<ItemType>(type);item.slot=slot;item.magazineInserted=inserted!=0;
            item.fireMode=static_cast<FireMode>(mode);
            if((version>=2&&!ReadItemContents(in,item))||inv.Covering(slot)||!inv.TryAdd(item))return false;
        }
        return inv.SetSlotCapacity((std::max)(capacity,TraderStashCapacity));
    };
    auto validCount=[](int value){return value>=0&&value<=MarketCountLimit;};

    if(version>=4) {
        int traderCount=0;
        if(!(in>>marker>>traderCount)||marker!="TRADERS"||traderCount<0||traderCount>64)return false;
        for(int i=0;i<traderCount;++i) {
            int loyalty=0;
            Inventory stash;
            if(!(in>>loyalty)||!readInventory(stash))return false;
            if(i<TraderCount) {
                next.traders_[i].loyalty=(std::clamp)(loyalty,-10,10);
                next.traders_[i].stash=std::move(stash);
            }
        }

        int questCount=0;
        if(!(in>>marker>>questCount)||marker!="QUESTS"||questCount<0||questCount>10000)return false;
        next.questProgress_.clear();
        for(const auto& def:next.questDefs_) next.questProgress_.push_back({def.id,QuestStatus::Available,0,0});
        std::vector<int> seenQuestIds;
        for(int i=0;i<questCount;++i) {
            int id=0,status=0,value=0,raids=0;
            if(!(in>>id>>status>>value>>raids)||status<0||status>static_cast<int>(QuestStatus::Failed)||
                value<0||raids<0||std::find(seenQuestIds.begin(),seenQuestIds.end(),id)!=seenQuestIds.end())return false;
            seenQuestIds.push_back(id);
            const auto def=std::find_if(next.questDefs_.begin(),next.questDefs_.end(),[&](const auto& q){return q.id==id;});
            if(def==next.questDefs_.end())continue;
            auto progress=std::find_if(next.questProgress_.begin(),next.questProgress_.end(),[&](const auto& p){return p.questId==id;});
            progress->status=static_cast<QuestStatus>(status);
            progress->count=(std::min)(value,def->required);
            progress->raidsUsed=(std::min)(raids,def->raidLimit);
        }

        int marketVersion=0,itemCount=0;
        if(!(in>>marker>>marketVersion>>next.marketCycle_>>next.marketSeed_>>itemCount)||
            marker!="MARKET"||marketVersion!=2||itemCount<0||itemCount>10000)return false;
        next.market_={};
        for(int i=0;i<itemCount;++i) {
            MarketItemState state;
            if(!(in>>state.factorBps>>state.previousBps>>state.closingStock>>state.openingStock>>state.raidSupply>>state.flowBps)||
                state.factorBps<6000||state.factorBps>18000||state.previousBps<6000||state.previousBps>18000||
                !validCount(state.closingStock)||!validCount(state.openingStock)||!validCount(state.raidSupply)||
                state.flowBps< -1000||state.flowBps>1000)return false;
            if(i<ItemTypeCount)next.market_[i]=state;
        }

        int historyTraders=0,historyItems=0;
        if(!(in>>marker>>historyTraders>>historyItems)||marker!="HISTORY"||
            historyTraders<0||historyTraders>64||historyItems<0||historyItems>10000)return false;
        next.history_={};
        for(int trader=0;trader<historyTraders;++trader)
            for(int item=0;item<historyItems;++item) {
                MarketTradeHistory state;
                if(!(in>>state.bought>>state.sold>>state.recentBought>>state.recentSold)||
                    !validCount(state.bought)||!validCount(state.sold)||
                    !validCount(state.recentBought)||!validCount(state.recentSold))return false;
                if(trader<TraderCount&&item<ItemTypeCount)next.history_[trader][item]=state;
            }
    } else {
        for(auto& t:next.traders_){
            if(!(in>>t.loyalty)||t.loyalty<(version>=3?-1000:1)||t.loyalty>1000||!readInventory(t.stash))return false;
            t.loyalty=(std::clamp)(t.loyalty,-10,10);
        }
        int count=0;
        if(!(in>>count)||count<0||count>10000)return false;
        std::vector<int> seenQuestIds;
        for(int n=0;n<count;++n){
            int id,status,value;
            if(!(in>>id>>status>>value)||status<0||status>static_cast<int>(version>=3?QuestStatus::Failed:QuestStatus::Completed)||value<0)return false;
            if(std::find(seenQuestIds.begin(),seenQuestIds.end(),id)!=seenQuestIds.end())return false;
            seenQuestIds.push_back(id);
            const auto def=std::find_if(next.questDefs_.begin(),next.questDefs_.end(),[&](const auto& q){return q.id==id;});
            int raids=0;
            if(version>=3&&(!(in>>raids)||raids<0))return false;
            if(def==next.questDefs_.end())continue;
            if(value>def->required||(version>=3&&raids>def->raidLimit))return false;
            auto progress=std::find_if(next.questProgress_.begin(),next.questProgress_.end(),
                [&](const auto& p){return p.questId==id;});
            if(progress!=next.questProgress_.end()) {
                progress->status=static_cast<QuestStatus>(status);
                progress->count=value;
                progress->raidsUsed=raids;
            }
        }
        next.marketCycle_=0;next.marketSeed_=0;next.market_={};next.history_={};
        if(version>=3) {
            int marketVersion=0;
            if(!(in>>marker>>marketVersion>>next.marketCycle_>>next.marketSeed_)||marker!="MARKET"||marketVersion!=1)return false;
            std::string line;
            std::getline(in,line);
            bool readingHistory=false;
            int marketRows=0,historyRows=0;
            while(true) {
                const auto lineStart=in.tellg();
                if(!std::getline(in,line))return false;
                std::istringstream row(line);
                std::vector<int> values;
                for(int value=0;row>>value;)values.push_back(value);
                if(!row.eof())return false;
                if(values.empty())continue;
                if(values.size()==1) {
                    in.clear();
                    in.seekg(lineStart);
                    if(!in)return false;
                    break;
                }
                if(values.size()==6&&!readingHistory) {
                    MarketItemState state{values[0],values[1],values[2],values[3],values[4],values[5]};
                    if(state.factorBps<6000||state.factorBps>18000||state.previousBps<6000||
                        state.previousBps>18000||!validCount(state.closingStock)||!validCount(state.openingStock)||
                        !validCount(state.raidSupply)||state.flowBps< -1000||state.flowBps>1000)return false;
                    if(marketRows<ItemTypeCount)next.market_[marketRows]=state;
                    ++marketRows;
                    if(marketRows>10000)return false;
                    continue;
                }
                if(values.size()==4) {
                    if(marketRows==0)return false;
                    readingHistory=true;
                    MarketTradeHistory state{values[0],values[1],values[2],values[3]};
                    if(!validCount(state.bought)||!validCount(state.sold)||
                        !validCount(state.recentBought)||!validCount(state.recentSold))return false;
                    const int trader=historyRows/marketRows;
                    const int item=historyRows%marketRows;
                    if(trader<TraderCount&&item<ItemTypeCount)next.history_[trader][item]=state;
                    ++historyRows;
                    if(historyRows>64*marketRows)return false;
                    continue;
                }
                return false;
            }
            if(marketRows==0)return false;
        }
    }
    *this=std::move(next);
    return true;
}
}
