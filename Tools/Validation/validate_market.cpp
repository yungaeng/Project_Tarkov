// Production economy, persistence and hidden OpenGL scene regressions.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <Windows.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>
#include "Animation/SkeletalAnimation.h"
#include "Core/Input.h"
#define private public
#define protected public
#include "Game/Hideout/HideoutScene.h"
#include "Game/Raid/RaidScene.h"
#include "Scene/SceneManager.h"
#undef private
#undef protected
#include "Core/AssetLifetime.h"
#include "Core/RuntimePaths.h"
#include "Graphics/Renderer.h"
#include <imgui_internal.h>
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include <stb_image_write.h>

using namespace Trading;
static int checks=0;
// Preserve Input's original MSVC symbol visibility; redefining private on its
// inline static fields would create a separate flag from the production one.
struct FocusFlag { using type=bool*; friend type TestFocusFlag(FocusFlag); };
template<bool* Flag> struct FocusAccess { friend bool* TestFocusFlag(FocusFlag) { return Flag; } };
template struct FocusAccess<&Input::focused>;
static void Check(bool ok,const char* message) { ++checks; if(!ok) throw std::runtime_error(message); }
static std::string Serialized(const TradingSystem& trading) { std::ostringstream out;Check(trading.Write(out),"serialize");return out.str(); }
static std::string ReadSave() { std::ifstream in(RuntimePaths::Save("hideout.txt"),std::ios::binary);return {std::istreambuf_iterator<char>(in),{}}; }
static Hideout Fresh() {
    Hideout h;h.ready=true;h.clothingMask=0;h.rubles=1000000000;
    for(auto& furniture:h.furnitureStorage)Check(furniture.SetSlotCapacity(80),"furniture capacity");
    Check(h.storage.SetSlotCapacity(800),"stash capacity");Check(h.Save(),"fresh profile save");return h;
}
static void ClearStock(TradingSystem& t) {
    for(int i=0;i<TraderCount;++i) {auto& stock=t.GetTrader(static_cast<TraderId>(i)).stash;stock=Inventory{};Check(stock.SetSlotCapacity(800),"stock capacity");}
}
static int Index(const Inventory& inventory,ItemType type) {
    for(int i=0;i<static_cast<int>(inventory.Items().size());++i) if(inventory.Items()[i].type==type) return i;
    throw std::runtime_error("item missing");
}
static void MarketCases() {
    TradingSystem low,high;ClearStock(low);ClearStock(high);
    Check(high.GetTrader(TraderId::MedicalFood).stash.TryAdd({ItemType::Bandage,5}),"closing stock fixture");
    MarketSupply empty{},abundant{};abundant.fill(1000);
    auto scarce=low,plentiful=low;
    Check(scarce.AdvanceMarketCycle(1,42,empty)&&plentiful.AdvanceMarketCycle(1,42,abundant),"supply cycle");
    Check(scarce.Market(ItemType::Bandage).factorBps>plentiful.Market(ItemType::Bandage).factorBps,"raid supply price direction");
    Check(low.AdvanceMarketCycle(1,42,empty)&&high.AdvanceMarketCycle(1,42,empty),"closing stock cycle");
    Check(low.Market(ItemType::Bandage).factorBps>high.Market(ItemType::Bandage).factorBps,"closing stock price direction");
    const auto same=Serialized(low);
    Check(low.AdvanceMarketCycle(1,999,abundant)&&Serialized(low)==same,"duplicate cycle must not redraw");
    Check(!low.AdvanceMarketCycle(3,4,empty)&&!low.AdvanceMarketCycle(0,4,empty),"gaps/stale cycles rejected");
    auto invalid=empty;invalid[0]=-1;Check(!low.AdvanceMarketCycle(2,4,invalid)&&Serialized(low)==same,"invalid supply atomic");
    for(int cycle=2;cycle<=80;++cycle) {
        Check(low.AdvanceMarketCycle(cycle,cycle,cycle%2?empty:abundant),"repeated cycle");
        for(int i=0;i<ItemTypeCount;++i) Check(low.Market(static_cast<ItemType>(i)).factorBps>=6000&&low.Market(static_cast<ItemType>(i)).factorBps<=18000,"price bounds");
    }
    MarketSupply counted{};ItemStack bag{ItemType::Backpack,1};
    bag.contents.push_back({ItemType::Rifle,1,0,30,true});bag.contents.push_back({ItemType::Ammo,20});
    AddMarketSupply(counted,bag);
    Check(counted[int(ItemType::Backpack)]==1&&counted[int(ItemType::Rifle)]==1&&counted[int(ItemType::Magazine)]==1&&counted[int(ItemType::Ammo)]==50,"nested/loaded supply accounting");
    std::cout<<"market supply, closing stock, cycle idempotency, bounds and nested units passed\n";
}
static void TradeCases() {
    auto h=Fresh();ClearStock(h.trading);
    Check(h.trading.GetTrader(TraderId::MedicalFood).stash.TryAdd({ItemType::Bandage,5}),"buy fixture");
    TradeSession s;s.trader=TraderId::MedicalFood;
    const auto initial=h.trading.Price({ItemType::Bandage,1});
    Check(h.trading.StageFromTrader(s,0,0,0),"stage purchase");
    Check(h.trading.Price({ItemType::Bandage,1})==initial&&h.trading.History(s.trader,ItemType::Bandage).bought==0,"reservation has no market impact");
    h.trading.Rollback(s,h);
    Check(h.trading.History(s.trader,ItemType::Bandage).bought==0,"rollback has no history");
    Check(h.trading.StageFromTrader(s,0,0,0),"restage purchase");
    auto money=h.rubles;auto quote=h.trading.BuyTotal(s);
    Check(h.trading.Commit(s,h)&&h.rubles==money-quote,"purchase quote settlement");
    Check(h.trading.History(s.trader,ItemType::Bandage).bought==5&&h.trading.Price({ItemType::Bandage,1})==initial,"confirmed history and frozen market");
    Hideout reloaded;reloaded.Load();Check(reloaded.ready&&reloaded.trading.History(s.trader,ItemType::Bandage).bought==5,"pending history persists");
    auto bought=h.trading;
    Check(h.trading.StageFromPlayer(s,h,Index(h.storage,ItemType::Bandage),0,0),"stage resale");
    const auto sell=h.trading.SellTotal(s);Check(sell<quote,"round trip spread");money=h.rubles;
    Check(h.trading.Commit(s,h)&&h.rubles==money+sell,"sale quote settlement");
    Check(h.trading.History(s.trader,ItemType::Bandage).sold==5,"sale history");
    auto neutral=h.trading;
    Check(bought.AdvanceMarketCycle(1,42,{})&&neutral.AdvanceMarketCycle(1,42,{}),"flow update");
    Check(bought.Market(ItemType::Bandage).flowBps>neutral.Market(ItemType::Bandage).flowBps,"buy pressure direction");
    const int recent=bought.History(s.trader,ItemType::Bandage).recentBought;
    Check(bought.AdvanceMarketCycle(2,42,{})&&bought.History(s.trader,ItemType::Bandage).recentBought==recent/2,"history decay");
    Check(h.trading.StageFromTrader(s,0,0,0),"failed transaction stage");
    const auto history=Serialized(h.trading),disk=ReadSave();money=h.rubles;
    const auto blocker=RuntimePaths::Save("hideout.tmp");Check(std::filesystem::create_directory(blocker),"save blocker");
    Check(!h.trading.Commit(s,h)&&h.rubles==money&&Serialized(h.trading)==history&&ReadSave()==disk,"failed trade leaves money history and disk unchanged");
    Check(std::filesystem::remove(blocker),"remove empty test blocker");h.trading.Rollback(s,h);
    for(int i=0;i<ItemTypeCount;++i) {
        const auto type=static_cast<ItemType>(i);ItemStack one{type,1},two{type,2};
        h.trading.GetTrader(TraderId::WeaponAmmo).loyalty=11;h.trading.GetTrader(TraderId::MedicalFood).loyalty=-1000;
        Check(h.trading.Quote(one,TraderId::WeaponAmmo,false)<h.trading.Quote(one,TraderId::WeaponAmmo,true),"best trust spread");
        Check(h.trading.Quote(two,TraderId::WeaponAmmo,true)==2*h.trading.Quote(one,TraderId::WeaponAmmo,true),"stack splitting quote equality");
        Check(h.trading.Quote(one,TraderId::MedicalFood,true)>h.trading.Quote(one,TraderId::WeaponAmmo,true),"negative trust purchase penalty");
        Check(h.trading.Quote(one,TraderId::MedicalFood,false)<h.trading.Quote(one,TraderId::WeaponAmmo,false),"negative trust sale penalty");
    }
    for(const auto pair:std::vector<std::pair<int,int>>{{-1000,-3},{-6,-3},{-5,-2},{-3,-2},{-2,-1},{-1,-1},{0,1},{2,1},{3,2},{5,3},{8,4},{11,5},{1000,5}}) {
        h.trading.GetTrader(s.trader).loyalty=pair.first;Check(h.trading.TrustLevel(s.trader)==pair.second,"trust tier boundary");
    }
    std::istringstream current(Serialized(h.trading));TradingSystem restored;
    Check(restored.Read(current)&&Serialized(restored)==Serialized(h.trading),"negative trust/current market round trip");
    auto corrupt=Serialized(h.trading);corrupt.replace(corrupt.find("MARKET 1"),8,"MARKET 9");std::istringstream bad(corrupt);
    Check(!restored.Read(bad),"unknown economy version rejected");
    for(int version:{1,2}) {
        std::ostringstream legacy;legacy<<"TRADING "<<version<<'\n';for(int i=0;i<TraderCount;++i) legacy<<"1\n80 0\n";
        legacy<<h.trading.QuestDefs().size()<<'\n';for(const auto& q:h.trading.QuestDefs())legacy<<q.id<<" 0 0\n";
        std::istringstream input(legacy.str());TradingSystem migrated;Check(migrated.Read(input)&&migrated.MarketCycle()==0,"legacy trading migration");
    }
    std::cout<<"trade quotes, rollback, failed writes, history persistence/decay, spread, trust and legacy formats passed\n";
}
static void QuestCases() {
    auto h=Fresh();h.scavProfiles[0].unlocked=true;h.scavProfiles[0].assignedRoom=1;
    Check(h.trading.AcceptQuest(401,h),"accept one-raid delivery");
    Check(h.Depart(),"first delivery departure");
    Check(h.trading.FindProgress(401)->raidsUsed==1&&h.trading.FindProgress(401)->status==QuestStatus::Active,"last raid remains reportable");
    Check(h.Recover({},false,0,0),"delivery return");
    Hideout returned;returned.Load();Check(returned.ready&&returned.trading.FindProgress(401)->status==QuestStatus::Active,"return/reload cannot expire delivery");
    auto reported=returned;Check(reported.storage.TryAdd({ItemType::Bandage,2}),"delivery supplies");
    Check(reported.trading.DeliverQuest(401,reported)&&reported.trading.CompleteQuest(401,reported),"report after final allowed return");
    Check(reported.trading.FindProgress(401)->status==QuestStatus::Completed,"reported mission completed");
    const int loyalty=returned.trading.GetTrader(TraderId::MedicalFood).loyalty;
    Check(returned.Depart()&&returned.trading.FindProgress(401)->status==QuestStatus::Failed,"second entry fails one-raid delivery");
    Check(returned.trading.GetTrader(TraderId::MedicalFood).loyalty==loyalty-1,"deadline trust penalty");
    Check(returned.trading.AcceptQuest(401,returned)&&returned.trading.FindProgress(401)->raidsUsed==0,"failed mission retry");
    Check(returned.Depart()&&returned.Depart(),"repeat missed deadline");
    Check(returned.trading.TrustLevel(TraderId::MedicalFood)==-1,"mission failures reach negative trust");
    auto multiple=Fresh();Check(multiple.trading.AcceptQuest(101,multiple),"two-raid mission");
    Check(multiple.Depart()&&multiple.Depart()&&multiple.trading.FindProgress(101)->status==QuestStatus::Active,"two allowed departures");
    const auto before=Serialized(multiple.trading),disk=ReadSave();const auto blocker=RuntimePaths::Save("hideout.tmp");
    Check(std::filesystem::create_directory(blocker),"deadline blocker");
    Check(!multiple.Depart()&&Serialized(multiple.trading)==before&&ReadSave()==disk,"failed departure cannot expire quest");
    Check(std::filesystem::remove(blocker),"remove deadline blocker");
    Check(multiple.Depart()&&multiple.trading.FindProgress(101)->status==QuestStatus::Failed,"third entry fails two-raid mission");
    auto combat=Fresh();Check(combat.trading.AcceptQuest(102,combat)&&combat.Depart(),"combat mission start");
    for(int i=0;i<3;++i)combat.trading.OnRaidEnemyKilled();
    const auto money=combat.rubles;
    Check(combat.Recover({},false,0,0)&&combat.trading.FindProgress(102)->status==QuestStatus::Completed,"combat mission auto completion on death return");
    Check(combat.rubles==money+25000,"automatic mission reward");
    const auto once=combat.rubles;Check(combat.Save()&&combat.rubles==once,"save retry cannot duplicate reward");
    auto visit=Fresh();Check(visit.trading.AcceptQuest(301,visit)&&visit.Depart(),"visit start");
    visit.trading.OnRaidPosition(0,0);visit.trading.OnRaidFailed();
    Check(visit.Recover({},false,0,0)&&visit.trading.FindProgress(301)->status==QuestStatus::Active,"survival requirement preserved");
    auto extraction=Fresh();Check(extraction.trading.AcceptQuest(301,extraction)&&extraction.Depart(),"visit success start");
    extraction.trading.OnRaidPosition(0,0);extraction.trading.OnRaidExtracted();
    Check(extraction.Recover({},false,0,0)&&extraction.trading.FindProgress(301)->status==QuestStatus::Completed,"visit automatically rewarded on extraction");
    std::cout<<"quest final-return report, next-entry failure, negative trust, retry, atomic departure and automatic rewards passed\n";
}
static void Capture(GLFWwindow* window,const std::filesystem::path& file) {
    glFinish();Check(glGetError()==GL_NO_ERROR,"OpenGL error");int w=0,h=0;glfwGetFramebufferSize(window,&w,&h);
    std::vector<unsigned char> pixels(w*h*3);glPixelStorei(GL_PACK_ALIGNMENT,1);glReadPixels(0,0,w,h,GL_RGB,GL_UNSIGNED_BYTE,pixels.data());
    stbi_flip_vertically_on_write(1);Check(stbi_write_png(file.string().c_str(),w,h,3,pixels.data(),w*3)!=0,"capture");
}
static void SceneCases(GLFWwindow* window,const std::filesystem::path& out) {
    auto initial=Fresh();SceneManager manager;
    {
        HideoutScene scene(manager,initial);scene.Init();
        Check(scene.hideout.trading.MarketCycle()==0,"scene initialization cannot update economy");
        const auto saved=ReadSave(),original=Serialized(scene.hideout.trading);
        const auto blocker=RuntimePaths::Save("hideout.tmp");Check(std::filesystem::create_directory(blocker),"scene save blocker");
        scene.StartRaid();
        Check(Serialized(scene.hideout.trading)==original&&ReadSave()==saved,"failed entry preserves hideout economy");
        Check(std::filesystem::remove(blocker),"remove scene blocker");
        manager.pendingScene.reset();
        RaidScene raidScene(manager,scene.hideout);raidScene.Init();raidScene.Render();raidScene.CommitLoad();
        Check(raidScene.raid.phase==RaidPhase::Active&&raidScene.hideout.trading.MarketCycle()==1,"actual entry updates economy once");
        MarketSupply actual{};
        for(const auto& item:raidScene.loot.WorldItems())AddMarketSupply(actual,item.stack);
        for(const auto& enemy:raidScene.combat.Enemies()) {
            for(const auto& item:enemy.inventory.Items())AddMarketSupply(actual,item);
            for(const auto& item:enemy.wornEquipment.Items())AddMarketSupply(actual,item);
            for(int slot=0;slot<ClothingSlotCount;++slot)if(enemy.body.clothingMask&(1u<<slot))AddMarketSupply(actual,{ClothingType(slot),1});
            if(enemy.rifle)AddMarketSupply(actual,{ItemType::Rifle,1,0,30,true});
        }
        if(const auto* inventory=raidScene.combat.SpawnedRescueInventory())
            for(const auto& item:inventory->Items())AddMarketSupply(actual,item);
        for(int i=0;i<ItemTypeCount;++i)Check(raidScene.hideout.trading.Market(static_cast<ItemType>(i)).raidSupply==actual[i],"market uses actual spawned units");
        Hideout disk;disk.Load();Check(disk.ready&&disk.trading.MarketCycle()==1,"entry persists cycle before gameplay");
        raidScene.player->vitals.Damage(1000);raidScene.Update(.01f);Check(raidScene.summary.settlement==RaidSummary::Settlement::Saved,"death settlement saved");
        raidScene.raid.returnToHideout=true;raidScene.Update(.01f);
        Check(dynamic_cast<HideoutScene*>(manager.pendingScene.get())&&raidScene.hideout.trading.MarketCycle()==1,"return requests hideout without redrawing market");
        scene.hideout=raidScene.hideout;manager.pendingScene.reset();raidScene.Shutdown();
        scene.SetHideoutUi(HideoutUi::Trade);scene.tradeSession.trader=TraderId::MedicalFood;scene.Render();
        Capture(window,out/"market-positive.png");
        scene.hideout.trading.GetTrader(TraderId::MedicalFood).loyalty=-6;scene.Render();Capture(window,out/"market-negative.png");
        scene.tradeSession.tab=Tab::Quests;scene.Render();Capture(window,out/"quest-deadlines.png");
        scene.SetHideoutUi(HideoutUi::None);scene.hideoutPrompt=1;
        auto* expired=scene.hideout.trading.FindProgress(101);expired->status=QuestStatus::Active;expired->raidsUsed=2;
        auto* another=scene.hideout.trading.FindProgress(301);another->status=QuestStatus::Active;another->raidsUsed=1;
        const auto pending=Serialized(scene.hideout.trading);
        Check(scene.hideout.trading.ExpiringQuests().size()==2,"departure warning lists all expiring quests");
        // Feed focus/mouse events to the hidden window's production UI. Never
        // show/focus a native window or move the user's desktop cursor.
        const auto focusCallback=glfwSetWindowFocusCallback(window,nullptr);
        glfwSetWindowFocusCallback(window,focusCallback);
        if(focusCallback)focusCallback(window,GLFW_TRUE);
        *TestFocusFlag(FocusFlag{})=true;
        scene.Render();scene.Render();Capture(window,out/"departure-expiring-missions.png");
        Check(Serialized(scene.hideout.trading)==pending,"viewing confirmation has no quest or price side effects");
        auto clickConfirmation=[&](bool depart) {
            auto* dialog=ImGui::FindWindowByName("은신처 상호작용");Check(dialog!=nullptr,"confirmation window exists");
            const ImVec2 button(dialog->Pos.x+dialog->WindowPadding.x+(depart?60.f:188.f),dialog->DC.CursorMaxPos.y-18.f);
            auto& io=ImGui::GetIO();io.AddMousePosEvent(button.x,button.y);scene.Render();
            io.AddMouseButtonEvent(0,true);scene.Render();
            scene.Render();io.AddMouseButtonEvent(0,false);scene.Render();scene.Render();
        };
        clickConfirmation(false);
        Check(scene.hideoutPrompt==0&&!scene.deployRequested&&Serialized(scene.hideout.trading)==pending,"actual cancel button preserves quests and market");
        scene.hideoutPrompt=1;scene.Render();scene.Render();clickConfirmation(true);
        Check(scene.hideoutPrompt==0&&scene.deployRequested&&Serialized(scene.hideout.trading)==pending,"actual departure button schedules entry without premature penalties");
        scene.deployRequested=false;
        if(focusCallback)focusCallback(window,GLFW_FALSE);
        scene.hideout.trading.GetTrader(TraderId::MedicalFood).loyalty=1;
        auto healthy=scene.hideout.vitals.BodyHealth();healthy.fill(100.f);
        Check(scene.hideout.vitals.Restore(healthy,100.f,100.f),"heal death fixture before redeparture");
        Check(scene.hideout.Save(),"save after UI test");scene.Shutdown();
    }
    {
        RaidScene reloaded(manager);reloaded.Init();reloaded.Render();reloaded.CommitLoad();Check(reloaded.hideout.trading.MarketCycle()==2,"second actual entry updates once");
        reloaded.raid.remaining=0;reloaded.Update(.01f);Check(reloaded.hideout.trading.MarketCycle()==2,"MIA keeps updated market");
        reloaded.Shutdown();
    }
    manager.Shutdown();
    std::cout<<"hidden production scene: failed entry, actual spawn supply, death/return, UI renders, restart and next entry passed\n";
}
int main() {
    const auto out=std::filesystem::absolute(".build/market-20261207");std::filesystem::create_directories(out);
    auto save=out/"isolated-save";for(int i=1;std::filesystem::exists(save);++i)save=out/("isolated-save-"+std::to_string(i));
    _putenv_s("TARKOV_SAVE_ROOT",save.string().c_str());_putenv_s("TARKOV_ASSET_ROOT",std::filesystem::absolute("Assets").string().c_str());_putenv_s("TARKOV_RAID_PORTRAIT","0");
    GLFWwindow* window=nullptr;int result=0;
    try {
        MarketCases();TradeCases();QuestCases();
        Check(glfwInit()!=0,"GLFW init");glfwWindowHint(GLFW_VISIBLE,GLFW_FALSE);glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR,3);glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR,3);glfwWindowHint(GLFW_OPENGL_PROFILE,GLFW_OPENGL_CORE_PROFILE);
        window=glfwCreateWindow(1600,1000,"market validation hidden",nullptr,nullptr);Check(window!=nullptr,"hidden window");glfwMakeContextCurrent(window);
        Check(gladLoadGLLoader(reinterpret_cast<GLADloadproc>(glfwGetProcAddress))!=0,"GLAD init");Renderer::Init();Input::Init(window);
        SceneCases(window,out);
        std::ofstream(out/"result.json")<<"{\"checks\":"<<checks<<",\"failures\":0,\"hidden_production_scene\":true,\"captures\":4,\"player_save_modified\":false,\"manual_gameplay_acceptance\":false}\n";
        std::cout<<"PASS: "<<checks<<" checks; isolated profile "<<save<<'\n';
    }catch(const std::exception& e) {std::cerr<<"FAIL after "<<checks<<" checks: "<<e.what()<<'\n';result=1;}
    AssetLifetime::Clear();Input::Shutdown();if(window)glfwDestroyWindow(window);glfwTerminate();return result;
}
