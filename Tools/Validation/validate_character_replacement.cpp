// Render installed character packages with the production renderer and animation.
#include "Animation/CharacterVisual.h"
#include "Core/AssetLifetime.h"
#include "Core/RuntimePaths.h"
#include "Game/Character/Character.h"
#include "Physics/CollisionWorld.h"
#include "Graphics/Renderer.h"
#include "Graphics/EnvironmentLighting.h"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include <stb_image_write.h>

static void Require(bool ok,const char* message) {if(!ok)throw std::runtime_error(message);}
int main() {
 const auto out=std::filesystem::absolute(".build/character-replacement-20261207/runtime");
 std::filesystem::create_directories(out);
 _putenv_s("TARKOV_SAVE_ROOT",(out/"isolated-save").string().c_str());
 Require(glfwInit()!=0,"GLFW failed");
 glfwWindowHint(GLFW_VISIBLE,GLFW_FALSE);
 glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR,3);glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR,3);
 glfwWindowHint(GLFW_OPENGL_PROFILE,GLFW_OPENGL_CORE_PROFILE);
 auto* window=glfwCreateWindow(960,960,"Character replacement check",nullptr,nullptr);
 Require(window!=nullptr,"Context failed");glfwMakeContextCurrent(window);
 Require(gladLoadGLLoader(reinterpret_cast<GLADloadproc>(glfwGetProcAddress))!=0,"GLAD failed");
 int result=0,captures=0;
 try {
  Renderer::Init();Shader shader;
  Require(shader.LoadFromFile("Shaders/cube.vs","Shaders/cube.fs"),"Shader failed");
  CollisionWorld floor;floor.AddBox({{-100,-1,-100},{100,0,100}});
  const char* names[]={"KoreanSurvivor","CombatMedic","FacilitiesEngineer","FitnessTrainer","GoldenMerchant"};
  for(int index=0;index<5;++index) {
   Character actor;actor.rotation.y=0;actor.SetCollisionWorld(&floor);
   actor.clothingMask=ClothingBit(ItemType::Shirt)|ClothingBit(ItemType::Trousers)|ClothingBit(ItemType::Boots);
   CharacterVisual visual;
   if(index<4)visual.Init(static_cast<CharacterId>(index),AppearanceFor(static_cast<CharacterId>(index)));
   else visual.Init(PlayerAppearance::Male,"Models/Player/GoldenMerchant/");
   CharacterVisualState state;state.hasWeapon=false;
   auto tick=[&](){for(int f=0;f<90;++f){actor.Update(1.f/60);actor.position={0,0,0};visual.Update(1.f/60,actor,state);}};
   auto capture=[&](const std::string& suffix,int side) {
    Camera camera;const glm::vec3 positions[]={{0,1.f,3.0f},{3,1.f,0},{0,1.f,-3},{-3,1.f,0}};
    camera.position=positions[side];camera.front=glm::normalize(glm::vec3(0,.92f,0)-camera.position);camera.fieldOfView=43;
    EnvironmentLighting::current=EnvironmentLighting::State{};EnvironmentLighting::ClearPoints();
    Renderer::BeginFrame();glViewport(0,0,960,960);Renderer::PrepareFrame(shader,camera,960,960);
    visual.Render(actor,shader,camera,960,960,glm::vec3(1),false);
    glFinish();Require(glGetError()==GL_NO_ERROR,"OpenGL render failure");
    std::vector<unsigned char> pixels(960*960*3);glPixelStorei(GL_PACK_ALIGNMENT,1);
    glReadPixels(0,0,960,960,GL_RGB,GL_UNSIGNED_BYTE,pixels.data());stbi_flip_vertically_on_write(1);
    Require(stbi_write_png((out/(std::string(names[index])+"-"+suffix+".png")).string().c_str(),960,960,3,pixels.data(),960*3)!=0,"Capture failed");
    ++captures;
   };
   tick();const char* sides[]={"front","left","rear","right"};
   for(int side=0;side<4;++side)capture(std::string("idle-")+sides[side],side);
   actor.SetMovement({0,0,1},2.5f);tick();capture("walk",1);
   actor.SetMovement({0,0,1},5.5f);actor.SetSprinting(true);tick();capture("run",1);
   actor.StopMovement();actor.SetSprinting(false);actor.SetCrouching(true);tick();capture("crouch",1);
   actor.SetCrouching(false);actor.clothingMask|=ClothingBit(ItemType::Helmet);tick();capture("helmet",0);
   std::cout<<"Production renderer loaded role "<<names[index]<<" from "<<RuntimePaths::AssetRoot()<<'\n';
  }
  std::ofstream report(out/"result.json");
  report<<"{\"roles\":5,\"captures\":"<<captures<<",\"gl_errors\":0,\"player_saves_modified\":false,\"continuous_gameplay_acceptance\":false}\n";
 }catch(const std::exception& e){std::cerr<<e.what()<<'\n';result=1;}
 AssetLifetime::Clear();glfwDestroyWindow(window);glfwTerminate();return result;
}
