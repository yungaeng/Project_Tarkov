#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <Windows.h>
#include <filesystem>
#include <iostream>
#include <stdexcept>
#include "Game/Raid/RaidScene.h"
#include "Scene/SceneManager.h"
#include "Core/Window.h"
#include "Core/Input.h"
#include "Core/AssetLifetime.h"
#include "Graphics/Renderer.h"
#include "Game/World/CoastalCity.h"
#include "Game/World/IndustrialZone.h"
static void Check(bool ok,const char* error){if(!ok)throw std::runtime_error(error);}
struct CoastalCityValidation {
static int Run(){
 auto out=std::filesystem::absolute(".build/melee-validation");std::filesystem::create_directories(out);
 auto save=out/"save";for(int i=1;std::filesystem::exists(save);++i)save=out/("save-"+std::to_string(i));
 _putenv_s("TARKOV_SAVE_ROOT",save.string().c_str());
 _putenv_s("TARKOV_ASSET_ROOT",std::filesystem::absolute("Project_Tarkov/x64/Release/Assets").string().c_str());
 Check(glfwInit(),"glfw");glfwWindowHint(GLFW_VISIBLE,GLFW_FALSE);
 Window window;Check(window.Create("melee-validation"),"window");Renderer::Init();Input::Init(window.GetNative());
 int result=0;
 try {
  SceneManager manager;Hideout fresh;Check(fresh.StartNewGame(),"new profile");fresh.story.hasPass=true;
  RaidScene scene(manager,std::move(fresh));scene.Init();
  auto& player=*scene.player;
  player.GetInventory()=Inventory{};scene.combat.SetLoadout(player.GetInventory());
  Check(scene.combat.TryMelee(player,scene.camera),"barehand attack rejected");
  Check(!scene.combat.TryMelee(player,scene.camera),"attack restarted before completion");
  glm::vec3 firstFist(0);bool sampled=false;float motion=0;
  for(int i=0;i<45;++i){
   scene.combat.Update(1.f/60,player,scene.camera,scene.collisionWorld,scene.loot,true);
   CharacterVisualState pose{};pose.equipped=scene.combat.Equipped();pose.hasWeapon=scene.combat.HasWeapon();pose.meleeRemaining=scene.combat.MeleeTime();
   scene.playerVisual.Update(1.f/60,player,pose);
   glm::vec3 torso,fist;float radius=0;
   if(scene.playerVisual.MeleeStrikeSegment(player,torso,fist,radius)){
    const auto relative=fist-torso;
    if(!sampled){firstFist=relative;sampled=true;}
    motion=(std::max)(motion,glm::length(relative-firstFist));
   }
   scene.combat.ResolveMelee(player,scene.playerVisual,scene.collisionWorld);
   if(i==12){scene.Render();Check(glGetError()==GL_NO_ERROR,"punch render error");}
  }
  Check(sampled && motion>.03f,"punch animation did not move fist");
  Check(scene.combat.MeleeTime()==0,"punch did not complete");
  Check(scene.combat.TryMelee(player,scene.camera),"second punch rejected");scene.combat.CancelInput();
  player.SetLooting(true);Check(!scene.combat.TryMelee(player,scene.camera),"punch allowed while looting");player.SetLooting(false);
  for(int i=0;i<120 && !player.IsGrounded();++i)player.Update(1.f/60);
  Check(player.SetProne(true),"prone setup failed");Check(!scene.combat.TryMelee(player,scene.camera),"punch allowed while prone");player.SetProne(false);
  for(auto type:{ItemType::Rifle,ItemType::Pistol}){
   player.GetInventory()=Inventory{};
   Check(player.GetInventory().TryAdd({type,1,0,0,false,type==ItemType::Rifle?-1:-3}),"weapon setup");
   scene.combat.SetLoadout(player.GetInventory());Check(scene.combat.Equipped(),"gun not equipped");
   Check(!scene.combat.TryMelee(player,scene.camera),"equipped firearm punched");
  }
  std::cout<<"PASS punch animation fist displacement "<<motion<<"m\n";
  scene.Shutdown();std::cout<<"PASS barehand attack, repeat/cooldown, prone/loot guards, firearm exclusion and animated render\n";
 }catch(const std::exception& e){result=1;std::cerr<<e.what()<<'\n';}
 Input::Shutdown();AssetLifetime::Clear();window.Destroy();return result;
}};
int main(){return CoastalCityValidation::Run();}

