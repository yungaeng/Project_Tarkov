#include "Game/World/HideoutMap.h"
#include "Game/World/HideoutLayout.h"
#include "Game/Character/Character.h"
#include "Animation/CharacterVisual.h"
#include "Graphics/ThirdPersonCameraController.h"
#include "Graphics/WorldMaterials.h"
#include "Core/AssetLifetime.h"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include <stb_image_write.h>
static void Require(bool b,const char* text){if(!b)throw std::runtime_error(text);}
static bool Intersects(const glm::vec3& p,const StaticBox& b,float r){
 return p.x+r>b.min.x&&p.x-r<b.max.x&&p.y+r>b.min.y&&p.y-r<b.max.y&&p.z+r>b.min.z&&p.z-r<b.max.z;
}
int main(int argc,char** argv){
 const bool before=argc>1&&std::string(argv[1])=="before";
 const auto out=std::filesystem::absolute(before?".build/hideout-camera-crown-20261207/runtime-before":".build/hideout-camera-crown-20261207/runtime");std::filesystem::create_directories(out);
 _putenv_s("TARKOV_SAVE_ROOT",(out/"isolated-save").string().c_str());
 Require(glfwInit()!=0,"GLFW failed");glfwWindowHint(GLFW_VISIBLE,GLFW_FALSE);
 glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR,3);glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR,3);glfwWindowHint(GLFW_OPENGL_PROFILE,GLFW_OPENGL_CORE_PROFILE);
 auto* window=glfwCreateWindow(1280,900,"Hideout camera and crown check",nullptr,nullptr);Require(window!=nullptr,"GL context failed");glfwMakeContextCurrent(window);
 Require(gladLoadGLLoader(reinterpret_cast<GLADloadproc>(glfwGetProcAddress))!=0,"GL loader failed");int status=0;
 try{
  Renderer::Init();Shader shader;Require(shader.LoadFromFile("Shaders/cube.vs","Shaders/cube.fs"),"Shader failed");
  CollisionWorld world;std::vector<WorldGeometry::Batch> batches;HideoutMap::Build(world,batches,4,3,-1,false);
  Require(!world.GetCameraBoxes().empty(),"Rendered upper floors missing camera collision");
  CollisionWorld legacy;for(const auto& b:world.GetBoxes())legacy.AddBox(b);
  const glm::vec3 focus(3,1.7f,2),above(3,4.15f,2);
  Require(legacy.ConstrainCamera(focus,above).y>3.05f,"Regression setup no longer reproduces missing ceiling");
  Require(world.ConstrainCamera(focus,above).y<2.8f,"Camera crossed upper-floor ceiling");
  const glm::vec3 exchangeFocus(28.5f,1.7f,2.7f),exchangeAbove(28.5f,4.15f,2.7f);
  Require(legacy.ConstrainCamera(exchangeFocus,exchangeAbove).y>3.05f,"Exchange regression no longer reproduces missing ceiling");
  Require(world.ConstrainCamera(exchangeFocus,exchangeAbove).y<2.8f,"Exchange camera crossed landing ceiling");
  Character actor;ThirdPersonCameraController controller;int sweeps=0;
  const glm::vec3 places[]={{3,0,2},{9,0,2},{15,0,2},{21,0,2},{25,0,2},{3,0,.5f},{3,0,-.5f},{3,0,-3},{9,0,-3},{15,0,-3},{21,0,-3},{26.5f,0,2},{28.5f,0,2.7f},{30,0,3.4f}};
  for(const auto& feet:places)for(bool crouch:{false,true})for(int yaw=0;yaw<360;yaw+=15)for(float pitch:{-89.f,-75.f,-45.f,0.f,45.f,75.f,89.f}){
   actor.position=feet;actor.SetCrouching(crouch);Camera camera;camera.yaw=float(yaw);camera.pitch=pitch;camera.UpdateDirection();controller.Follow(camera,actor);
   const auto anchor=feet+glm::vec3(0,actor.GetEyeHeight(),0);camera.position=world.ConstrainCamera(anchor,camera.position);
   for(const auto& b:world.GetCameraBoxes())Require(!Intersects(camera.position,b,.249f),"Camera padded volume intersects rendered upper floor");
   for(const auto& b:world.GetBoxes())if(!Intersects(anchor,b,.25f))Require(!Intersects(camera.position,b,.249f),"Camera intersects solid geometry");
   ++sweeps;
  }
  // Camera-only geometry must not alter character occupancy, and rebuilding
  // the world must clear camera-only boxes as well as ordinary colliders.
  Require(world.CanOccupy({3,3.4f,2},.2f,.5f)==legacy.CanOccupy({3,3.4f,2},.2f,.5f),"Camera geometry changed player collision");
  CollisionWorld reset;reset.AddCameraBox({{-1,2,-1},{1,3,1}});reset.Clear();Require(reset.GetCameraBoxes().empty(),"Camera colliders survived world clear");
  CharacterVisual visual;
  if(before)visual.Init(PlayerAppearance::Female,std::filesystem::absolute(".build/hideout-camera-crown-20261207/before-package").u8string()+"/");
  else visual.Init(CharacterId::CombatMedic,PlayerAppearance::Female);
  CharacterVisualState state;state.hasWeapon=false;
  actor.position={0,0,0};actor.rotation.y=0;actor.SetCrouching(false);actor.clothingMask=ClothingBit(ItemType::UnderShirt)|ClothingBit(ItemType::Underpants);
  for(int i=0;i<60;++i)visual.Update(1.f/60,actor,state);
  auto save=[&](const std::string& name){
   glFinish();Require(glGetError()==GL_NO_ERROR,"OpenGL error");std::vector<unsigned char> p(1280*900*3);glPixelStorei(GL_PACK_ALIGNMENT,1);glReadPixels(0,0,1280,900,GL_RGB,GL_UNSIGNED_BYTE,p.data());stbi_flip_vertically_on_write(1);
   Require(stbi_write_png((out/(name+".png")).string().c_str(),1280,900,3,p.data(),1280*3)!=0,"Capture failed");
  };
  for(int view=0;view<6;++view){
   Camera camera;const glm::vec3 locations[]={{0,2.25f,.85f},{.85f,2.25f,0},{0,2.25f,-.85f},{-.85f,2.25f,0},{0,2.6f,.001f},{.6f,1.8f,.8f}};
   camera.position=locations[view];camera.front=glm::normalize(glm::vec3(0,1.68f,0)-camera.position);camera.fieldOfView=36;
   if(view==4)camera.up={0,0,-1};
   EnvironmentLighting::current=EnvironmentLighting::State{};EnvironmentLighting::ClearPoints();Renderer::BeginFrame();glViewport(0,0,1280,900);Renderer::PrepareFrame(shader,camera,1280,900);
   visual.Render(actor,shader,camera,1280,900,glm::vec3(1),false);save("crown-"+std::to_string(view));
  }
  WorldMaterials materials;Require(materials.Init(),"Materials failed");materials.Prepare(batches);
  actor.position={3,0,2};visual.Update(0,actor,state);
  for(int view=0;view<3;++view){
   Camera camera;camera.yaw=-90;camera.pitch=view==0?-89.f:view==1?-55.f:-30.f;camera.UpdateDirection();controller.Follow(camera,actor);
   camera.position=world.ConstrainCamera(actor.position+glm::vec3(0,1.7f,0),camera.position);
   EnvironmentLighting::current=EnvironmentLighting::AtHour(16,5);Renderer::BeginFrame();glViewport(0,0,1280,900);Renderer::PrepareFrame(shader,camera,1280,900);
   materials.Render(batches,shader,camera,1280,900);visual.Render(actor,shader,camera,1280,900,glm::vec3(1),false);save("ceiling-"+std::to_string(view));
  }
  std::ofstream report(out/"result.json");report<<"{\"camera_sweeps\":"<<sweeps<<",\"ceiling_collision\":true,\"original_missing_ceiling_reproduced\":true,\"camera_only_boxes\":"<<world.GetCameraBoxes().size()<<",\"user_saves_modified\":false}\n";
  std::cout<<"Hideout ceiling camera sweeps passed: "<<sweeps<<"; high-angle crown captures saved\n";
 }catch(const std::exception& e){std::cerr<<e.what()<<'\n';status=1;}
 AssetLifetime::Clear();glfwDestroyWindow(window);glfwTerminate();return status;
}
