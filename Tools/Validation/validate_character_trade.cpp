#include "Game/Hideout/Hideout.h"
#include "Core/RuntimePaths.h"
#include "Core/AssetLifetime.h"
#include "Graphics/Renderer.h"
#include "Game/UI/RaidHud.h"
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include <stb_image_write.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
static int checks=0;
static void Check(bool ok,const char* message){++checks;if(!ok)throw std::runtime_error(message);}
static std::string ReadSave(){std::ifstream in(RuntimePaths::Save("hideout.txt"),std::ios::binary);return {std::istreambuf_iterator<char>(in),{}};}
static Hideout Fresh(){Hideout h;h.ready=true;h.rubles=1000000;Check(h.storage.SetSlotCapacity(80),"storage capacity");for(auto& f:h.furnitureStorage)Check(f.SetSlotCapacity(80),"furniture capacity");Check(h.Save(),"fixture save");return h;}
static void ClearStock(Trading::TradingSystem& t){for(int i=0;i<Trading::TraderCount;++i){auto& stash=t.GetTrader(static_cast<Trading::TraderId>(i)).stash;stash=Inventory{};Check(stash.SetSlotCapacity(800),"trader capacity");}}
using namespace Trading;
static void CharacterTradeCases() {
    for(bool activePmc:{true,false}) {
        auto h=Fresh();ClearStock(h.trading);
        h.appearance=activePmc?PlayerAppearance::Male:PlayerAppearance::Female;h.activeScav=1;
        h.clothingMask=0;h.loadout=Inventory{};h.pmcProfile.inventory=Inventory{};
        h.rescuedSurvivors=2;h.rescuedRoomMask=3;
        for(int i=0;i<3;++i){auto& p=h.scavProfiles[i];p.unlocked=true;p.assignedRoom=i+1;p.inventory=Inventory{};p.clothingMask=0;}
        for(int source=1;source<=5;++source) {
            auto* inventory=TradingSystem::PlayerInventory(h,source);
            *inventory=Inventory{};
            if(source==1)Check(inventory->SetSlotCapacity(80),"storage capacity");
            ItemStack item{ItemType::Bandage,source};item.slot=0;
            Check(inventory->TryAdd(item),"character trade fixture");
        }
        Check(TradingSystem::PlayerInventory(h,activePmc?2:4)==&h.loadout,"active profile alias");
        Check(!TradingSystem::PlayerInventory(h,0)&&!TradingSystem::PlayerInventory(h,6),"reject invalid owners");
        TradeSession s;
        for(int source=1;source<=5;++source)
            Check(h.trading.StageFromPlayer(s,h,0,source-1,0,source),"mixed owner stage");
        Check(s.sell.size()==5,"all owners staged together");
        h.trading.Rollback(s,h);
        Check(s.sell.empty(),"mixed owner rollback complete");
        for(int source=1;source<=5;++source) {
            auto* inventory=TradingSystem::PlayerInventory(h,source);
            Check(inventory->Count(ItemType::Bandage)==source&&inventory->At(0),"restore original owner and slot");
            Check(h.trading.StageFromPlayer(s,h,0,source-1,0,source),"mixed owner restage");
        }
        const auto money=h.rubles,quoted=h.trading.SellTotal(s);
        const auto disk=ReadSave();
        const auto blocker=RuntimePaths::Save("hideout.tmp");
        Check(std::filesystem::create_directory(blocker),"character save blocker");
        Check(!h.trading.Commit(s,h)&&h.rubles==money&&s.sell.size()==5&&ReadSave()==disk,"failed character sale is retryable");
        Check(std::filesystem::remove(blocker),"remove character save blocker");
        Check(h.trading.Commit(s,h)&&h.rubles==money+quoted&&s.sell.empty(),"mixed owner sale settlement");
        Hideout loaded;loaded.Load();Check(loaded.ready,"reload character sale");
        for(int source=1;source<=5;++source)
            Check(TradingSystem::PlayerInventory(loaded,source)->Count(ItemType::Bandage)==0,"sold items stay removed after reload");
        Check(loaded.trading.GetTrader(s.trader).stash.Count(ItemType::Bandage)==15,"all sold items reach trader once");
        // Equipped weapons use negative slots and must return to the same slot.
        auto* owner=TradingSystem::PlayerInventory(h,2);
        ItemStack rifle{ItemType::Rifle,1};rifle.slot=-1;
        Check(owner->TryAdd(rifle),"equipped weapon fixture");
        Check(h.trading.StageFromPlayer(s,h,0,0,0,2)&&h.trading.UnstageSell(s,h,0)&&owner->At(-1),"equipped weapon rollback");
        h.scavProfiles[2].unlocked=false;
        Check(!h.trading.StageFromPlayer(s,h,0,0,0,5),"locked character inaccessible");
    }
    std::cout<<"all character inventory trades, rollback, failed save and reload passed\n";
}

static void RenderTradeOwners(const std::filesystem::path& out){
 Check(glfwInit()!=0,"UI GLFW init");glfwWindowHint(GLFW_VISIBLE,GLFW_FALSE);
 glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR,3);glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR,3);glfwWindowHint(GLFW_OPENGL_PROFILE,GLFW_OPENGL_CORE_PROFILE);
 auto* window=glfwCreateWindow(1427,900,"Character trade validation",nullptr,nullptr);Check(window!=nullptr,"UI window");glfwMakeContextCurrent(window);
 Check(gladLoadGLLoader(reinterpret_cast<GLADloadproc>(glfwGetProcAddress))!=0,"UI GL loader");Renderer::Init();
 {
  RaidHud hud;hud.Init(window);auto h=Fresh();TradeSession session;bool open=true;
  for(auto& profile:h.scavProfiles)profile.unlocked=true;
  for(int source=1;source<=5;++source){
   auto* inventory=TradingSystem::PlayerInventory(h,source);*inventory=Inventory{};
   if(source==1)Check(inventory->SetSlotCapacity(80),"UI storage");
   Check(inventory->TryAdd({ItemType::Bandage,3}),"UI item");
   ItemStack rifle{ItemType::Rifle,1};rifle.slot=source==1?10:-1;Check(inventory->TryAdd(rifle),"UI equipped weapon");
   session.sellSource=source;
   for(int frame=0;frame<2;++frame){Renderer::BeginFrame();glViewport(0,0,1427,900);hud.RenderTrading(h,session,open);}
   glFinish();Check(glGetError()==GL_NO_ERROR,"trade owner UI GL errors");
   std::vector<unsigned char> pixels(1427*900*3);glPixelStorei(GL_PACK_ALIGNMENT,1);glReadPixels(0,0,1427,900,GL_RGB,GL_UNSIGNED_BYTE,pixels.data());stbi_flip_vertically_on_write(1);
   Check(stbi_write_png((out/("owner-"+std::to_string(source)+".png")).string().c_str(),1427,900,3,pixels.data(),1427*3)!=0,"trade owner capture");
  }
 }
 AssetLifetime::Clear();glfwDestroyWindow(window);glfwTerminate();
}
int main(){
 const auto out=std::filesystem::absolute(".build/character-trade-20261212");std::filesystem::create_directories(out);
 auto save=out/"isolated-save";for(int i=1;std::filesystem::exists(save);++i)save=out/("isolated-save-"+std::to_string(i));
 _putenv_s("TARKOV_SAVE_ROOT",save.string().c_str());_putenv_s("TARKOV_ASSET_ROOT",std::filesystem::absolute("Assets").string().c_str());
 try{CharacterTradeCases();RenderTradeOwners(out);std::cout<<"PASS: "<<checks<<" character trade checks; isolated save "<<save<<'\n';return 0;}
 catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<" checks: "<<e.what()<<'\n';return 1;}
}
