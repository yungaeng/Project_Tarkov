// Visual regression: underwear must never delete the body's visible silhouette.
#include "Animation/CharacterVisual.h"
#include "Core/AssetLifetime.h"
#include "Game/Character/Character.h"
#include "Graphics/Renderer.h"
#include "Graphics/EnvironmentLighting.h"
#include "Physics/CollisionWorld.h"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include <stb_image_write.h>

static void Require(bool ok,const char* msg){if(!ok)throw std::runtime_error(msg);}
int main(){
 const auto out=std::filesystem::absolute(".build/medic-underwear-20261207/after");
 std::filesystem::create_directories(out);
 _putenv_s("TARKOV_SAVE_ROOT",(out/"isolated-save").string().c_str());
 Require(glfwInit()!=0,"GLFW failed");glfwWindowHint(GLFW_VISIBLE,GLFW_FALSE);
 glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR,3);glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR,3);
 glfwWindowHint(GLFW_OPENGL_PROFILE,GLFW_OPENGL_CORE_PROFILE);
 auto* window=glfwCreateWindow(960,1100,"Medic underwear regression",nullptr,nullptr);
 Require(window!=nullptr,"Context failed");glfwMakeContextCurrent(window);
 Require(gladLoadGLLoader(reinterpret_cast<GLADloadproc>(glfwGetProcAddress))!=0,"GLAD failed");
 int result=0;
 try{
  Renderer::Init();Shader shader;Require(shader.LoadFromFile("Shaders/cube.vs","Shaders/cube.fs"),"Shader failed");
  Character body;body.rotation.y=0;CollisionWorld floor;floor.AddBox({{-100,-1,-100},{100,0,100}});body.SetCollisionWorld(&floor);
  CharacterVisual visual;visual.Init(CharacterId::CombatMedic,PlayerAppearance::Female);
  CharacterVisualState state;state.hasWeapon=false;
  auto tick=[&](){for(int f=0;f<90;++f){body.Update(1.f/60);body.position={0,0,0};visual.Update(1.f/60,body,state);}};
  tick();
  auto capture=[&](const std::string& name,int side,bool detail){
   Camera camera;const glm::vec3 full[]={{0,1,2.7f},{2.7f,1,0},{0,1,-2.7f},{-2.7f,1,0}};
   const glm::vec3 close[]={{0,1.36f,1.35f},{1.35f,1.36f,0},{0,1.36f,-1.35f},{-1.35f,1.36f,0}};
   camera.position=detail?close[side]:full[side];camera.front=glm::normalize(glm::vec3(0,detail?1.34f:.92f,0)-camera.position);camera.fieldOfView=43;
   EnvironmentLighting::current=EnvironmentLighting::State{};EnvironmentLighting::ClearPoints();
   Renderer::BeginFrame();glViewport(0,0,960,1100);Renderer::PrepareFrame(shader,camera,960,1100);
   visual.Render(body,shader,camera,960,1100,glm::vec3(1),false);glFinish();Require(glGetError()==GL_NO_ERROR,"GL render error");
   std::vector<unsigned char> p(960*1100*3);glPixelStorei(GL_PACK_ALIGNMENT,1);glReadPixels(0,0,960,1100,GL_RGB,GL_UNSIGNED_BYTE,p.data());
   stbi_flip_vertically_on_write(1);Require(stbi_write_png((out/(name+".png")).string().c_str(),960,1100,3,p.data(),960*3)!=0,"Capture failed");
   std::vector<float> depth(960*1100);glReadPixels(0,0,960,1100,GL_DEPTH_COMPONENT,GL_FLOAT,depth.data());return depth;
  };
  std::ofstream metrics(out/"silhouette.csv");metrics<<"view,lost_body_pixels\n";
  const char* sides[]={"front","left","rear","right"};int totalLost=0;
  for(int side=0;side<4;++side){
   body.clothingMask=0;const auto base=capture(std::string("base-")+sides[side],side,false);
   body.clothingMask=ClothingBit(ItemType::UnderShirt)|ClothingBit(ItemType::Underpants);
   const auto dressed=capture(std::string("underwear-")+sides[side],side,false);
   int lost=0;
   for(size_t i=0;i<base.size();++i){
    if(base[i]<.999999f&&dressed[i]>=.999999f)++lost;
   }
   metrics<<sides[side]<<','<<lost<<'\n';totalLost+=lost;
   Require(lost<=12,"Underwear deleted part of the body silhouette");
   capture(std::string("shoulder-")+sides[side],side,true);
  }
  body.SetMovement({0,0,1},2.5f);tick();capture("walk-front",0,false);capture("walk-side",1,false);
  body.StopMovement();body.SetCrouching(true);tick();capture("crouch-front",0,false);capture("crouch-side",1,false);
  std::ofstream report(out/"result.json");report<<"{\"four_views\":true,\"lost_body_pixels\":"<<totalLost<<",\"gl_errors\":0,\"user_saves_modified\":false}\n";
  std::cout<<"Medic underwear: all four silhouettes retained; lost pixels="<<totalLost<<'\n';
 }catch(const std::exception& e){std::cerr<<e.what()<<'\n';result=1;}
 AssetLifetime::Clear();glfwDestroyWindow(window);glfwTerminate();return result;
}
