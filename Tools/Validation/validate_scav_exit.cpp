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
 auto out=std::filesystem::absolute(".build/scav-exit-validation");std::filesystem::create_directories(out);
 auto save=out/"save";for(int i=1;std::filesystem::exists(save);++i)save=out/("save-"+std::to_string(i));
 _putenv_s("TARKOV_SAVE_ROOT",save.string().c_str());
 _putenv_s("TARKOV_ASSET_ROOT",std::filesystem::absolute("Project_Tarkov/x64/Release/Assets").string().c_str());
 Check(glfwInit(),"glfw");glfwWindowHint(GLFW_VISIBLE,GLFW_FALSE);
 Window window;Check(window.Create("scav-exit-validation"),"window");Renderer::Init();Input::Init(window.GetNative());
 int result=0;
 try {
  SceneManager manager;Hideout fresh;Check(fresh.StartNewGame(),"new profile");fresh.story.hasPass=true;
  RaidScene scene(manager,std::move(fresh));scene.Init();
  Check(scene.combat.ScavsFriendly(),"pass did not pacify scavs");
  const auto& enemy=scene.combat.Enemies().front();scene.player->position=enemy.body.position+glm::vec3(0,0,1);
  Check(scene.combat.FindTalkableScav(*scene.player,scene.collisionWorld)>=0,"near scav not talkable");
  const auto health=scene.player->vitals.BodyHealth();
  for(int i=0;i<600;++i)scene.combat.Update(1.f/60,*scene.player,scene.camera,scene.collisionWorld,scene.loot,false);
  Check(scene.player->vitals.BodyHealth()==health,"friendly scav damaged player");
  for(const auto& scav:scene.combat.Enemies())Check(!scav.fired && scav.state==EnemyState::Patrol,"friendly scav entered combat");
  scene.combat.SetScavsFriendly(false);Check(scene.combat.FindTalkableScav(*scene.player,scene.collisionWorld)<0,"hostile scav talkable");
  scene.combat.SetScavsFriendly(true);
  const auto exit=IndustrialZone::Exits().back().position;
  Check(glm::length(exit-glm::vec3(39.813f,.18f,152.349f))<.01f,"indoor exit placement");
  Check(scene.collisionWorld.CanOccupy(exit,.35f,1.8f),"indoor exit blocked");
  scene.player->position=exit;scene.player->StopMovement();scene.raid.remaining=500;
  scene.Update(.01f);Check(scene.raid.extractionState==ExtractionState::CountingDown,"indoor extraction did not start");
  scene.Render();Check(glGetError()==GL_NO_ERROR,"render error");
  // Exercise the exact direction-only script format used by the conversation host.
  Dialogue::Script script;std::string error;Check(script.LoadFromString("character scav\nname scav\nnode entry\n  say checkpoint east 100m\n  goto @end\n",error),error.c_str());
  Dialogue::Session session;Check(session.Start(script,{},"entry"),"direction dialogue start");session.Advance();
  Check(!session.Active(),"direction dialogue did not end");const auto answer=session.TakeResult();
  Check(answer.setFlags.empty() && answer.followUp==Dialogue::FollowUp::None,"direction dialogue changed story");
  scene.Shutdown();std::cout<<"PASS friendly AI, talk range, direction dialogue, indoor exit collision/countdown and render\n";
 }catch(const std::exception& e){result=1;std::cerr<<e.what()<<'\n';}
 Input::Shutdown();AssetLifetime::Clear();window.Destroy();return result;
}};
int main(){return CoastalCityValidation::Run();}
