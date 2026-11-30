// Uses production rendering/animation objects, with diagnostic access confined here.
#include "Animation/SkeletalAnimation.h"
#include "Animation/WeaponVisual.h"
#include "Animation/FarmingContact.h"
#include "Game/Character/PlayerAppearance.h"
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
 const std::filesystem::path output=".build/character-compatibility-20261201/runtime";
 std::filesystem::create_directories(output);
 _putenv_s("TARKOV_SAVE_ROOT",std::filesystem::absolute(output/"isolated-save").string().c_str());
 Require(glfwInit(),"GLFW initialization failed");
 glfwWindowHint(GLFW_VISIBLE,GLFW_FALSE);
 glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR,3);glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR,3);
 glfwWindowHint(GLFW_OPENGL_PROFILE,GLFW_OPENGL_CORE_PROFILE);
 auto* window=glfwCreateWindow(W,H,"Six-head weapon validation",nullptr,nullptr);
 Require(window!=nullptr,"OpenGL window failed");glfwMakeContextCurrent(window);
 Require(gladLoadGLLoader((GLADloadproc)glfwGetProcAddress),"GL loader failed");
 int failures=0,count=0;
 try {
  Renderer::Init();Shader shader;Require(shader.LoadFromFile("Shaders/cube.vs","Shaders/cube.fs"),"shader failed");
  Mesh ground;ground.CreateCube();
  CollisionWorld floor;floor.AddBox({{-100,-1,-100},{100,0,100}});
  std::ofstream metrics(output/"metrics.csv");
  metrics<<"role,weapon,scenario,right_grip_error_m,left_grip_error_m,sight_line_error_m,min_y_m,max_y_m,gl_error\n";
  const char* roles[]={"KoreanSurvivor","CombatMedic","FacilitiesEngineer","FitnessTrainer"};
  for(int role=0;role<4;++role) {
   if(argc>1&&role!=std::stoi(argv[1]))continue;
   Player body;body.characterId=static_cast<CharacterId>(role);
   body.appearance=role==0?PlayerAppearance::Male:PlayerAppearance::Female;
   body.SetCollisionWorld(&floor);body.rotation.y=0;body.Update(1.f/60);
   CharacterVisual visual;visual.Init(body.characterId,body.appearance);
   CharacterVisualState state;state.equipped=true;
   std::string prefix;
   auto tick=[&](int frames) {for(int f=0;f<frames;++f){body.position={0,0,0};body.Update(1.f/60);visual.Update(1.f/60,body,state);}};
   auto capture=[&](const std::string& scenario,bool fp=false,bool checkGrip=false,bool checkSight=false) {
    const auto scale=body.scale*body.GetSettings().modelScale;
    const auto right=visual.animation.NodePosition("RightHand")*scale;
    const auto left=visual.animation.NodePosition("LeftHand")*scale;
    const float rerr=glm::length(right-glm::vec3(visual.weaponModel*glm::vec4(visual.weapon.FiringGrip(),1)));
    const float lerr=glm::length(left-glm::vec3(visual.weaponModel*glm::vec4(visual.weapon.SupportGrip(),1)));
    const auto eye=visual.FirstPersonCameraPosition(body);
    const auto direction=glm::vec3(0,std::sin(glm::radians(state.aimPitch)),std::cos(glm::radians(state.aimPitch)));
    float sightError=0;
    if(checkSight)for(const auto point:{state.pistol?glm::vec3(0,.095f,-.024f):WeaponVisual::RearSightPoint(),
                                      state.pistol?glm::vec3(0,.094f,.157f):WeaponVisual::FrontSightPoint()})
     sightError=(std::max)(sightError,glm::length(glm::cross(glm::vec3(visual.weaponModel*glm::vec4(point,1))-eye,direction)));
    float low=10000,high=-10000;
    for(const auto& v:visual.animation.Vertices()) {
     const auto p=glm::vec3(v.position.x,v.position.y,v.position.z)*scale;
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
    for(float pitch:{0.f,-45.f,45.f}) {
     state.firstPerson=state.aiming=true;state.aimPitch=pitch;tick(60);
     capture("ads-"+std::to_string(static_cast<int>(pitch)),true,true,true);
    }
    state.firstPerson=state.aiming=false;state.aimPitch=0;
    Require(body.SetProne(true),"prone rejected");tick(120);capture("prone",false,true);
    body.SetMovement({0,0,1},.8f);tick(60);capture("crawl");body.StopMovement();
    state.firstPerson=state.aiming=true;tick(60);capture("prone-ads",true,true,true);
    state.firstPerson=state.aiming=false;state.reloadRemaining=1.f;tick(30);capture("prone-reload");state.reloadRemaining=0;
   }
  }
  metrics.close();
  std::ofstream summary(output/"result.json");
  summary<<"{\"captures\":"<<count<<",\"numerical_failures\":"<<failures<<",\"visual_review\":\"pending\",\"profile\":\"isolated; no save load or write calls\"}\n";
 } catch(const std::exception& e){std::cerr<<e.what()<<std::endl;++failures;}
 AssetLifetime::Clear();glfwDestroyWindow(window);glfwTerminate();
 return failures?1:0;
}
