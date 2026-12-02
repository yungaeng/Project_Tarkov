// Uses production rendering/animation objects, with diagnostic access confined here.
#include "Animation/SkeletalAnimation.h"
#include "Animation/WeaponVisual.h"
#include "Animation/FarmingContact.h"
#include "Game/Character/PlayerAppearance.h"
#include "Game/Hideout/Hideout.h"
#include <array>
#include <functional>
#include <memory>
#include <string>
#include <vector>
#define private public
#include "Animation/CharacterVisual.h"
#undef private
#include "Core/AssetLifetime.h"
#include "Game/Character/Player.h"
#include "Physics/CollisionWorld.h"
#include "Graphics/Renderer.h"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <cmath>
#include <stdexcept>
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include <stb_image_write.h>

constexpr int W=960,H=720;
static void Require(bool ok,const char* message) { if(!ok)throw std::runtime_error(message); }
int main(int argc,char** argv) {
 const int selectedRole=argc>1?std::stoi(argv[1]):-1;
 const bool extendedOnly=argc>3&&std::string(argv[3])=="extended";
 const bool wardrobeOnly=argc>3&&std::string(argv[3])=="wardrobe";
 const bool merchantOnly=argc>3&&std::string(argv[3])=="merchant";
 Require(selectedRole>=-1&&selectedRole<4,"Role must be -1 (all) or 0..3");
 const std::filesystem::path output=argc>2?argv[2]:".build/character-compatibility-20261201/runtime";
 std::filesystem::create_directories(output);
 _putenv_s("TARKOV_SAVE_ROOT",std::filesystem::absolute(output/"isolated-save").string().c_str());
 Require(glfwInit(),"GLFW initialization failed");
 glfwWindowHint(GLFW_VISIBLE,GLFW_FALSE);
 glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR,3);glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR,3);
 glfwWindowHint(GLFW_OPENGL_PROFILE,GLFW_OPENGL_CORE_PROFILE);
 auto* window=glfwCreateWindow(W,H,"Six-head weapon validation",nullptr,nullptr);
 Require(window!=nullptr,"OpenGL window failed");glfwMakeContextCurrent(window);
 Require(gladLoadGLLoader((GLADloadproc)glfwGetProcAddress),"GL loader failed");
 {
  std::ofstream graphics(output/"graphics.txt");
  graphics<<"vendor="<<glGetString(GL_VENDOR)<<"\nrenderer="<<glGetString(GL_RENDERER)
          <<"\nversion="<<glGetString(GL_VERSION)<<"\nresolution="<<W<<"x"<<H<<'\n';
 }
 int failures=0,count=0;
 try {
  Renderer::Init();Shader shader;Require(shader.LoadFromFile("Shaders/cube.vs","Shaders/cube.fs"),"shader failed");
  Mesh ground;ground.CreateCube();
  CollisionWorld floor;floor.AddBox({{-100,-1,-100},{100,0,100}});
  std::ofstream metrics(output/"metrics.csv");
  metrics<<"role,weapon,scenario,right_grip_error_m,left_grip_error_m,sight_line_error_m,min_y_m,max_y_m,gl_error\n";
  const char* roles[]={"KoreanSurvivor","CombatMedic","FacilitiesEngineer","FitnessTrainer"};
  if(merchantOnly)roles[0]="GoldenMerchant";
  MotionClip merchantSearch;
  if(merchantOnly) {merchantSearch.Load("Animations/Characters/CorpseLoot.anim");Require(merchantSearch.Tracks().count("Root")!=0,"merchant search clip missing");}
  if(wardrobeOnly) {
   Hideout profiles;profiles.Load();
   profiles.rescuedRoomMask=3;profiles.rescuedSurvivors=2;
   const std::array<std::uint32_t,4> masks{{ClothingBit(ItemType::Shirt)|ClothingBit(ItemType::Boots),
    ClothingBit(ItemType::UnderShirt)|ClothingBit(ItemType::Underpants),
    WearClothingMask(ClothingBit(ItemType::Helmet),ItemType::Hotpants),
    ClothingBit(ItemType::Vest)|ClothingBit(ItemType::Backpack)}};
   for(int role=0;role<4;++role) {
    profiles.appearance=AppearanceFor(static_cast<CharacterId>(role));profiles.activeScav=(std::max)(0,role-1);
    profiles.clothingMask=masks[role];profiles.loadout=Inventory{};
    Require(profiles.loadout.ConfigureGear(masks[role]),"profile gear capacity rejected");
    if(role>0) {profiles.scavProfiles[role-1].unlocked=true;profiles.scavProfiles[role-1].assignedRoom=role;}
    profiles.CaptureActiveProfile();
   }
   Require(profiles.Save(),"wardrobe profile save failed");
   Hideout loaded;loaded.Load();Require(loaded.ready,"wardrobe fixture failed to load");
   for(int role=0;role<4;++role) {
    loaded.appearance=AppearanceFor(static_cast<CharacterId>(role));loaded.activeScav=(std::max)(0,role-1);loaded.RestoreActiveProfile();
    Require(loaded.ActiveCharacterId()==static_cast<CharacterId>(role)&&loaded.clothingMask==masks[role],"character wardrobe leaked or failed to reload");
   }
  }
  for(int role=0;role<4;++role) {
   if(merchantOnly&&role!=0)continue;
   if(selectedRole>=0&&role!=selectedRole)continue;
   Player body;body.characterId=static_cast<CharacterId>(role);
   body.appearance=role==0?PlayerAppearance::Male:PlayerAppearance::Female;
   body.SetCollisionWorld(&floor);body.rotation.y=0;body.Update(1.f/60);
   CharacterVisual visual;
   if(merchantOnly)visual.Init(PlayerAppearance::Male,"Models/Player/GoldenMerchant/");
   else visual.Init(body.characterId,body.appearance);
   CharacterVisualState state;state.equipped=true;
   if(wardrobeOnly) {
    state.equipped=state.hasWeapon=false;visual.Update(1.f/60,body,state);
    Camera camera;camera.position={0,1.0f,3.2f};camera.front=glm::normalize(glm::vec3(0,.95f,0)-camera.position);camera.fieldOfView=50;
    auto renderMask=[&](std::uint32_t mask,const std::string& name) {
     body.clothingMask=mask;Renderer::BeginFrame();glViewport(0,0,W,H);Renderer::PrepareFrame(shader,camera,W,H);
     visual.Render(body,shader,camera,W,H,{1,1,1},false);glFinish();Require(glGetError()==GL_NO_ERROR,"wardrobe OpenGL error");
     std::vector<unsigned char> pixels(W*H*3);glReadPixels(0,0,W,H,GL_RGB,GL_UNSIGNED_BYTE,pixels.data());
     stbi_flip_vertically_on_write(1);Require(stbi_write_png((output/(std::string(roles[role])+"-wardrobe-"+name+".png")).string().c_str(),W,H,3,pixels.data(),W*3)!=0,"wardrobe capture failed");
     ++count;return pixels;
    };
    const auto base=renderMask(0,"base");
    auto differences=[](const auto& a,const auto& b) {int changed=0;for(size_t i=0;i<a.size();i+=3)if(std::abs(int(a[i])-int(b[i]))+std::abs(int(a[i+1])-int(b[i+1]))+std::abs(int(a[i+2])-int(b[i+2]))>20)++changed;return changed;};
    for(const auto type:{ItemType::Shirt,ItemType::Trousers,ItemType::UnderShirt,ItemType::Underpants,ItemType::Trunks,ItemType::Vest,ItemType::Helmet,ItemType::Backpack,ItemType::Boots,ItemType::Hotpants}) {
     if(!CanWear(type,role==0))continue;
     const auto mask=WearClothingMask(0,type);const auto result=renderMask(mask,std::to_string(static_cast<int>(type)));
     const int changed=differences(base,result);Require(changed>30,"equipped garment did not visibly render");
     metrics<<roles[role]<<",wardrobe,"<<static_cast<int>(type)<<","<<changed<<",0,0,0,0,0\n";
     if(type==ItemType::UnderShirt&&role>0) {
      const auto savedCamera=camera;
      for(int side=0;side<3;++side) {
       camera.position=side==0?glm::vec3(3,1,0):side==1?glm::vec3(-3,1,0):glm::vec3(2.2f,1.1f,2.4f);
       camera.front=glm::normalize(glm::vec3(0,.95f,0)-camera.position);
       renderMask(mask,"inner-top-view-"+std::to_string(side));
      }
      camera=savedCamera;
     }
    }
    const auto trousers=renderMask(ClothingBit(ItemType::Trousers),"trousers");
    const auto shorts=renderMask(WearClothingMask(0,ItemType::Hotpants),"shorts");
    Require(differences(trousers,shorts)>300,"hotpants and trousers use the same visible mesh");
    const auto outer=renderMask(ClothingBit(ItemType::Shirt)|ClothingBit(ItemType::Trousers),"outer");
    const auto layers=renderMask(ClothingBit(ItemType::Shirt)|ClothingBit(ItemType::Trousers)|ClothingBit(ItemType::UnderShirt)|ClothingBit(ItemType::Underpants),"layers");
    Require(differences(outer,layers)==0,"inner garments intersect visible outer layers");
    renderMask(DefaultClothingMask,"all");
    std::cout<<roles[role]<<" wardrobe visibility, hotpants swap and layer suppression passed\n";
    continue;
   }
   std::string prefix;
   auto tick=[&](int frames) {for(int f=0;f<frames;++f){body.position={0,0,0};body.Update(1.f/60);visual.Update(1.f/60,body,state);}};
   auto capture=[&](const std::string& scenario,bool fp=false,bool checkGrip=false,bool checkSight=false) {
    const auto scale=body.scale*body.GetSettings().modelScale;
    const auto right=visual.animation.NodePosition("RightHand")*scale;
    const auto left=visual.animation.NodePosition("LeftHand")*scale;
    const float rerr=glm::length(right-glm::vec3(visual.weaponModel*glm::vec4(visual.weapon.FiringGrip(),1)));
    const float lerr=glm::length(left-glm::vec3(visual.weaponModel*glm::vec4(visual.weapon.SupportGrip(),1)));
    const auto eye=visual.FirstPersonCameraPosition(body);
    const auto actor=glm::translate(glm::mat4(1),body.position)*glm::rotate(glm::mat4(1),glm::radians(body.rotation.y),glm::vec3(0,1,0));
    const auto direction=glm::vec3(0,std::sin(glm::radians(state.aimPitch)),std::cos(glm::radians(state.aimPitch)));
    float sightError=0;
    if(checkSight)for(const auto point:{WeaponVisual::RearSightPoint(state.pistol),
                                      WeaponVisual::FrontSightPoint(state.pistol)})
     sightError=(std::max)(sightError,glm::length(glm::cross(glm::vec3(actor*visual.weaponModel*glm::vec4(point,1))-eye,direction)));
    float low=10000,high=-10000;
    for(const auto& v:visual.animation.Vertices()) {
     const auto raw=glm::vec3(v.position.x,v.position.y,v.position.z)*scale;
     const auto p=merchantOnly?(visual.roomTwoLootRole!=0?glm::vec3(visual.roomTwoLootRoot*glm::vec4(raw,1)):
         glm::vec3(merchantSearch.Sample("Root",0).Matrix()*glm::vec4(raw,1))+glm::vec3(0,visual.lootGroundLift,0)):raw;
     Require(std::isfinite(p.x)&&std::isfinite(p.y)&&std::isfinite(p.z),"nonfinite skinned vertex");
     low=(std::min)(low,p.y);high=(std::max)(high,p.y);
    }
    Camera camera;
    if(fp){camera.position=eye;camera.front=direction;camera.fieldOfView=state.aiming?50.f:75.f;}
    else{camera.position={2.2f,1.5f,2.7f};camera.front=glm::normalize(glm::vec3(0,body.IsProne()?.35f:.95f,0)-camera.position);}
    Renderer::BeginFrame();glViewport(0,0,W,H);Renderer::PrepareFrame(shader,camera,W,H);
    Renderer::Draw(shader,ground,camera,glm::scale(glm::translate(glm::mat4(1),glm::vec3(0,-.03f,0)),glm::vec3(8,.06f,8)),W,H,{.3f,.34f,.32f});
    visual.Render(body,shader,camera,W,H,{1,1,1},fp);
    glFinish();const auto error=glGetError();
    const bool ok=error==GL_NO_ERROR&&high-low<3.f&&low>-.02f&&
     (!checkGrip||(rerr<.03f&&lerr<.03f))&&(!checkSight||sightError<.002f);
    if(!ok)++failures;
    const std::string gun=state.pistol?"pistol":"rifle";
    metrics<<roles[role]<<','<<gun<<','<<prefix+scenario<<','<<rerr<<','<<lerr<<','<<sightError<<','<<low<<','<<high<<','<<error<<'\n';
    std::vector<unsigned char> pixels(W*H*3);glReadPixels(0,0,W,H,GL_RGB,GL_UNSIGNED_BYTE,pixels.data());
    stbi_flip_vertically_on_write(1);
    const auto file=output/(std::string(roles[role])+"-"+gun+"-"+prefix+scenario+".png");
    Require(stbi_write_png(file.string().c_str(),W,H,3,pixels.data(),W*3)!=0,"capture failed");
    ++count;std::cout<<roles[role]<<' '<<gun<<' '<<scenario<<" right="<<rerr<<" left="<<lerr<<" sight="<<sightError<<" ok="<<ok<<std::endl;
    if(scenario=="ads-45")for(const std::string side:{"Right","Left"}) {
     const auto shoulder=visual.animation.NodePosition(side+"Arm")*scale;
     const auto target=glm::vec3(visual.weaponModel*glm::vec4(side=="Right"?visual.weapon.FiringGrip():visual.weapon.SupportGrip(),1));
     std::cout<<"reach "<<side<<" shoulder="<<shoulder.x<<","<<shoulder.y<<","<<shoulder.z<<" target="<<target.x<<","<<target.y<<","<<target.z<<" eye="<<eye.x<<","<<eye.y<<","<<eye.z<<std::endl;
    }
   };
   if(merchantOnly) {
    body.clothingMask=ClothingBit(ItemType::Shirt)|ClothingBit(ItemType::Trousers)|ClothingBit(ItemType::Boots);
    state.hasWeapon=state.equipped=false;body.SetLooting(true);
    for(int room=0;room<4;++room) {
     visual.SetLootPreview(room==0);
     visual.SetRoomTwoLootPose(room==0?0:room+1);
     for(int phase=0;phase<3;++phase) {tick(20);capture("merchant-farming-room-"+std::to_string(room)+"-"+std::to_string(phase));}
    }
    continue;
   }
   if(!extendedOnly) {
   for(int pass=0;pass<3;++pass) {
    const bool pistol=pass==1;
    if(pass>0) {
     // Observe stance recovery separately; do not confuse a prone-to-kneel
     // transition with the new weapon's equip socket.
     prefix="";body.StopMovement();body.SetProne(false);body.SetCrouching(false);
     tick(8);capture("stand-transition");
     tick(static_cast<int>(60*(visual.animation.ClipDuration(visual.postureClip)+2)));
    }
    prefix=pass==2?"return-":"";
    // The third pass captures return to rifle while already equipped.
    state.pistol=pistol;state.aiming=state.firstPerson=false;state.aimPitch=0;state.reloadRemaining=0;
    body.StopMovement();body.SetProne(false);body.SetCrouching(false);
    tick(8);capture(pistol?"switch-early":"equip-early");
    tick(static_cast<int>(60*(visual.animation.ClipDuration(visual.postureClip)+2)));capture("hold",false,true);
    if(pass==2)continue;
    state.reloadRemaining=2.f;
    for(int f=0;f<120;++f){state.reloadRemaining=2.f-f/60.f;tick(1);if(f==24||f==60||f==90)capture("reload-"+std::to_string(f),false,true);}
    state.reloadRemaining=0;tick(60);
    for(float pitch:{0.f,-45.f,45.f,-65.f,65.f}) {
     state.firstPerson=state.aiming=true;state.aimPitch=pitch;tick(60);
     capture("ads-"+std::to_string(static_cast<int>(pitch)),true,true,true);
     if(std::abs(pitch)==45.f)capture("ads-side-"+std::to_string(static_cast<int>(pitch)),false,true,true);
    }
    state.firstPerson=state.aiming=false;state.aimPitch=0;
    Require(body.SetProne(true),"prone rejected");tick(120);capture("prone",false,true);
    body.SetMovement({0,0,1},.8f);tick(60);capture("crawl");body.StopMovement();
    state.firstPerson=state.aiming=true;tick(60);capture("prone-ads",true,true,true);
    state.firstPerson=state.aiming=false;
    for(int f=0;f<120;++f){state.reloadRemaining=2.f-f/60.f;tick(1);if(f==24||f==60||f==90)capture("prone-reload-"+std::to_string(f),false,true);}
    state.reloadRemaining=0;
   }
   prefix="";state.firstPerson=state.aiming=false;state.aimPitch=0;
   for(bool prone:{true,false}) {
    Require(body.SetProne(prone),"compound stance rejected");state.pistol=!state.pistol;
    for(int frame=0;frame<240;++frame) {
     tick(1);
     if(frame==8||frame==30||frame==90||frame==239)
      capture(std::string("compound-")+(prone?"prone-":"stand-")+std::to_string(frame));
    }
   }
   } else {
    // Probe previously deferred moving/crouched aiming, body proportions and
    // the game's full pitch limit. Keep the same grip/sight tolerances.
    for(const auto proportions:{glm::vec3(.9f),glm::vec3(1.1f),glm::vec3(.9f,1.1f,1.f)}) {
     body.scale=proportions;
     for(bool pistol:{false,true})for(int mode=0;mode<3;++mode) {
      body.SetProne(false);body.SetCrouching(mode>0);
      state.pistol=pistol;state.equipped=true;state.firstPerson=state.aiming=true;state.reloadRemaining=0;
      if(mode!=1)body.SetMovement({0,0,1},mode==0?3.f:2.5f);else body.StopMovement();
      for(float pitch:{-89.f,0.f,89.f}) {
       state.aimPitch=pitch;tick(150);
       prefix="scale-"+std::to_string(proportions.x)+"-"+std::to_string(proportions.y)+"-mode-"+std::to_string(mode)+"-";
       capture("ads-"+std::to_string(static_cast<int>(pitch)),true,true,true);
      }
     }
    }
   }
  }
  metrics.close();
  std::ofstream summary(output/"result.json");
  summary<<"{\"captures\":"<<count<<",\"numerical_failures\":"<<failures<<",\"visual_review\":\"pending\",\"profile\":\""
         <<(wardrobeOnly?"isolated; four character wardrobes saved and reloaded":"isolated; no save load or write calls")<<"\"}\n";
 } catch(const std::exception& e){std::cerr<<e.what()<<std::endl;++failures;}
 AssetLifetime::Clear();glfwDestroyWindow(window);glfwTerminate();
 return failures?1:0;
}
