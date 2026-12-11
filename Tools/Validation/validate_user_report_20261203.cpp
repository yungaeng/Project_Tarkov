// Targeted regressions for the user's gameplay report. Hidden window/test saves only.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <Windows.h>
#include <DbgHelp.h>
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
#include "Core/Window.h"
#include "Core/AssetLifetime.h"
#include "Graphics/Renderer.h"
#include "Game/UI/InventoryUi.h"

static void Require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

static LONG WINAPI FaultTrace(EXCEPTION_POINTERS* exception) {
    std::cerr<<"native exception "<<std::hex<<exception->ExceptionRecord->ExceptionCode
        <<" offset "<<(reinterpret_cast<std::uintptr_t>(exception->ExceptionRecord->ExceptionAddress)-
                      reinterpret_cast<std::uintptr_t>(GetModuleHandleW(nullptr)))<<std::dec<<'\n';
    const auto process=GetCurrentProcess();SymInitialize(process,nullptr,TRUE);
    CONTEXT context=*exception->ContextRecord;
    STACKFRAME64 frame{};
    frame.AddrPC.Offset=context.Rip;frame.AddrPC.Mode=AddrModeFlat;
    frame.AddrStack.Offset=context.Rsp;frame.AddrStack.Mode=AddrModeFlat;
    frame.AddrFrame.Offset=context.Rbp;frame.AddrFrame.Mode=AddrModeFlat;
    for(int i=0;i<16&&StackWalk64(IMAGE_FILE_MACHINE_AMD64,process,GetCurrentThread(),&frame,&context,
        nullptr,SymFunctionTableAccess64,SymGetModuleBase64,nullptr);++i) {
        std::cerr<<"frame "<<std::hex<<(frame.AddrPC.Offset-reinterpret_cast<std::uintptr_t>(GetModuleHandleW(nullptr)))<<std::dec<<'\n';
    }
    return EXCEPTION_EXECUTE_HANDLER;
}

static void ReloadCases() {
    int cases=0;
    for (const auto type : {ItemType::Rifle, ItemType::Pistol})
    for (bool vest : {false,true})
    for (bool prone : {false,true})
    for (bool full : {false,true}) {
        Player player;
        player.clothingMask=vest?ClothingBit(ItemType::Vest):0;
        Require(player.GetInventory().ConfigureGear(player.clothingMask),"gear config");
        const int capacity=MagazineCapacity(type), slot=type==ItemType::Rifle?-1:-3;
        Require(player.GetInventory().TryAdd({type,1,0,full?capacity:0,true,slot}),"weapon setup");
        Require(player.GetInventory().TryAdd({MagazineType(type),1,0,capacity,false,vest?12:0}),"spare setup");
        const auto spare=player.GetInventory().At(vest?12:0)->id;
        CollisionWorld world;
        world.AddBox({{-10,-1,-10},{10,0,10}});
        player.SetCollisionWorld(&world);player.Update(.05f);
        if(prone) Require(player.SetProne(true),"prone setup");
        CombatSystem combat;combat.SetLoadout(player.GetInventory());
        Camera camera;LootSystem loot;
        Require(combat.TryReload(player),"reload command");
        Require(combat.ReloadTime()>0,"reload must start in standing/prone with full spare, even if weapon full");
        combat.Update(2.1f,player,camera,world,loot,true);
        Require(combat.ReloadTime()==0 && combat.Magazine()==capacity,"reload completion");
        Require(player.GetInventory().Find(spare)->rounds==(full?capacity:0),"old rounds preserved");
        ++cases;
    }
    Inventory inventory;
    const auto gear=ClothingBit(ItemType::Backpack);
    Require(inventory.ConfigureGear(gear),"backpack config");
    Require(inventory.TryAdd({ItemType::Magazine,1,0,30,false,18}),"backpack spare");
    Require(inventory.BestMagazine(ItemType::Rifle,gear)==0,"backpack is not a reload source");
    std::cout<<"reload cases: "<<cases<<" passed; backpack exclusion passed\n";
}

static void DragCases() {
    // Exercise real ImGui payload delivery across the same full-screen/floating
    // window arrangement, without native mouse automation or a visible window.
    Inventory inventory;Require(inventory.TryAdd({ItemType::Bandage,1,0,0,false,0}),"drag setup");
    const auto id=inventory.At(0)->id;
    ImGui::CreateContext();
    auto& io=ImGui::GetIO();io.DisplaySize={800,600};io.DeltaTime=1.f/60;io.IniFilename=nullptr;
    unsigned char* pixels=nullptr;int width,height;
    io.Fonts->GetTexDataAsRGBA32(&pixels,&width,&height);
    InventoryCommands::Command delivered;
    auto frame=[&](float x,float y,bool down) {
        io.AddMousePosEvent(x,y);io.AddMouseButtonEvent(0,down);
        ImGui::NewFrame();
        ImGui::SetNextWindowPos({0,0});ImGui::SetNextWindowSize({800,600});
        ImGui::Begin("parent",nullptr,ImGuiWindowFlags_NoBringToFrontOnFocus|ImGuiWindowFlags_NoMove);
        ImGui::SetCursorScreenPos({30,60});
        InventoryCommands::Command command;
        InventoryUi::Cell(inventory.Find(id),0,0,(ImTextureID)0,command,{100,100});
        ImGui::End();
        ImGui::SetNextWindowPos({400,100});ImGui::SetNextWindowSize({300,300});
        ImGui::Begin("bag",nullptr,ImGuiWindowFlags_NoMove);
        ImGui::SetCursorScreenPos({425,155});
        InventoryUi::Cell(nullptr,100,18,(ImTextureID)0,command,{100,100});
        ImGui::End();ImGui::Render();
        if(command.action==InventoryCommands::Action::Move) delivered=command;
    };
    frame(-1,-1,false);frame(-1,-1,false);
    frame(60,90,false);frame(60,90,true);frame(80,110,true);
    frame(455,185,true);frame(455,185,true);frame(455,185,false);frame(455,185,false);
    Require(delivered.action==InventoryCommands::Action::Move && delivered.destination==100 && delivered.item.id==id,
            "drag from parent inventory to floating bag target");
    ImGui::DestroyContext();
    Inventory inside;Require(inside.ConfigureGear(ClothingBit(ItemType::Backpack)),"inside config");
    Require(inventory.TransferTo(id,inside,18),"bag transfer");
    Require(inventory.Count(ItemType::Bandage)==0 && inside.Count(ItemType::Bandage)==1,"bag conservation");
    std::cout<<"floating bag drag delivery and item conservation passed\n";
}

int main() {
    SetUnhandledExceptionFilter(FaultTrace);
    try {
        const auto output=std::filesystem::absolute(".build/user-report-fixes-20261203/validation");
        std::filesystem::create_directories(output);
        auto testSave=output/"isolated-save";
        for(int attempt=1;std::filesystem::exists(testSave);++attempt)
            testSave=output/("isolated-save-"+std::to_string(attempt));
        _putenv_s("TARKOV_SAVE_ROOT",testSave.string().c_str());
        _putenv_s("TARKOV_ASSET_ROOT",std::filesystem::absolute("Assets").string().c_str());
        _putenv_s("TARKOV_RAID_PORTRAIT","0");
        ReloadCases();DragCases();
        Require(glfwInit(),"GLFW init");glfwWindowHint(GLFW_VISIBLE,GLFW_FALSE);
        Window window;Require(window.Create("regression-hidden"),"hidden GL window");
        Require(glfwGetWindowAttrib(window.GetNative(),GLFW_AUTO_ICONIFY)==GLFW_FALSE,"fullscreen auto iconify disabled");
        Renderer::Init();Input::Init(window.GetNative());
        SceneManager manager;
        {
            RaidScene scene(manager);scene.Init();scene.Render();scene.CommitLoad();
            Require(scene.raid.phase==RaidPhase::Active,"raid started");
            scene.player->vitals.Damage(100);scene.Update(.01f);
            Require(scene.raid.phase==RaidPhase::Dead,"death result phase");
            Require(!manager.pendingScene,"death must retain live result UI/settlement owner");
            Require(scene.summary.outcome==RaidSummary::Outcome::Dead,"death summary");
            Require(scene.summary.settlement==RaidSummary::Settlement::Saved,"death saved");
            Require(glfwGetInputMode(window.GetNative(),GLFW_CURSOR)==GLFW_CURSOR_NORMAL,"death cursor visible");
            std::cout<<"death settled; rendering result\n"<<std::flush;
            scene.Render();
            std::cout<<"death result rendered\n"<<std::flush;
            Require(!window.ShouldClose(),"death result must not close window");
            scene.summary.settlement=RaidSummary::Settlement::PendingSave;
            scene.hideout.recoveryPendingSave=true;
            Require(!scene.RequestClose(),"pending death settlement blocks close");
            scene.retrySettlementSave=true;scene.Update(.01f);
            Require(scene.summary.settlement==RaidSummary::Settlement::Saved,"death save-only retry");
            scene.raid.returnToHideout=true;scene.Update(.01f);
            auto* returned=dynamic_cast<HideoutScene*>(manager.pendingScene.get());
            Require(returned!=nullptr,"death return requests separate hideout scene");
            auto healed=returned->hideout.vitals.BodyHealth();healed.fill(100.f);
            returned->hideout.vitals.Restore(healed,100.f,100.f);
            RaidScene repeated(manager,returned->hideout);repeated.Init();repeated.Render();repeated.CommitLoad();
            manager.pendingScene.reset();
            repeated.raid.remaining=0;repeated.Update(.01f);repeated.Render();
            Require(repeated.summary.outcome==RaidSummary::Outcome::Missing&&!window.ShouldClose(),"MIA result");
            repeated.Shutdown();scene.Shutdown();
        }
        AssetLifetime::Clear();Input::Shutdown();window.Destroy();
        std::ofstream(output/"result.json")<<"{\"reload_cases\":16,\"bag_drag\":\"passed\",\"death_result_retry_return\":\"passed\",\"mia_result\":\"passed\",\"fullscreen_policy\":\"passed\",\"native_fullscreen_visual_review\":\"pending\",\"startup_menu_cursor_review\":\"pending\",\"visible_screen_automation\":false}";
        std::cout<<"death/result save retry, return, repeat raid and MIA passed\n";
        return 0;
    } catch(const std::exception& error) {
        std::cerr<<error.what()<<'\n';return 1;
    }
}
