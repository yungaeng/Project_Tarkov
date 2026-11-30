#include "Animation/CharacterVisual.h"
#include "Core/AssetLifetime.h"
#include "Game/Character/Character.h"
#include "Game/World/HideoutMap.h"
#include "Game/World/SceneLights.h"
#include "Game/World/RaidMapResources.h"
#include "Graphics/WorldMaterials.h"
#include "Graphics/Sky.h"
#include <filesystem>
#include <iostream>
#include <stdexcept>
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include <stb_image_write.h>

static void Require(bool value,const char* error) { if(!value) throw std::runtime_error(error); }
int main() {
    Require(glfwInit()!=0,"GLFW init failed");
    glfwWindowHint(GLFW_VISIBLE,GLFW_FALSE);
    glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR,3);glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR,3);
    glfwWindowHint(GLFW_OPENGL_PROFILE,GLFW_OPENGL_CORE_PROFILE);
    auto* window=glfwCreateWindow(960,600,"Character and hideout restoration validation",nullptr,nullptr);
    Require(window!=nullptr,"GLFW window failed");glfwMakeContextCurrent(window);
    Require(gladLoadGLLoader(reinterpret_cast<GLADloadproc>(glfwGetProcAddress))!=0,"GLAD init failed");
    int result=0;
    try {
        Renderer::Init();Shader shader;Require(shader.LoadFromFile("Shaders/cube.vs","Shaders/cube.fs"),"Character shader failed");
        const std::filesystem::path output=".build/recovery-graphics-20261130/fix-missing";
        std::filesystem::create_directories(output);
        auto capture=[&](const std::string& name) {
            glFinish();Require(glGetError()==GL_NO_ERROR,"OpenGL error during restoration rendering");
            std::vector<unsigned char> pixels(960*600*3);
            glPixelStorei(GL_PACK_ALIGNMENT,1);glReadPixels(0,0,960,600,GL_RGB,GL_UNSIGNED_BYTE,pixels.data());
            stbi_flip_vertically_on_write(true);
            Require(stbi_write_png((output/name).string().c_str(),960,600,3,pixels.data(),960*3)!=0,"Capture write failed");
        };
        const char* names[]={"male","medic","engineer","trainer","merchant"};
        for(int index=0;index<5;++index) {
            Character actor;CharacterVisual visual;
            actor.clothingMask=ClothingBit(ItemType::Shirt)|ClothingBit(ItemType::Trousers)|ClothingBit(ItemType::Boots)|
                ClothingBit(ItemType::UnderShirt)|ClothingBit(ItemType::Underpants);
            actor.scale=glm::vec3(1.03f);
            if(index<4) visual.Init(static_cast<CharacterId>(index),AppearanceFor(static_cast<CharacterId>(index)));
            else visual.Init(PlayerAppearance::Male,"Models/Player/GoldenMerchant/");
            CharacterVisualState state;state.hasWeapon=false;
            for(int frame=0;frame<30;++frame) visual.Update(1.f/60,actor,state);
            Camera camera;camera.position={0,1.15f,2.8f};camera.front=glm::normalize(glm::vec3(0,1,0)-camera.position);camera.fieldOfView=48;
            EnvironmentLighting::current=EnvironmentLighting::State{};EnvironmentLighting::ClearPoints();
            Renderer::BeginFrame();glViewport(0,0,960,600);Renderer::PrepareFrame(shader,camera,960,600);
            visual.Render(actor,shader,camera,960,600,glm::vec3(1),false);
            capture(std::string("character-")+names[index]+".png");
            std::cout<<"Loaded and rendered restored character: "<<names[index]<<'\n';
        }
        auto map=RaidMapResources::Acquire();
        CollisionWorld hideout;std::vector<WorldGeometry::Batch> rooms;
        HideoutMap::Build(hideout,rooms,4,3,-1,false);
        Require(!rooms.empty() && !hideout.GetBoxes().empty(),"Current hideout shell/collision unavailable");
        WorldMaterials materials;Sky sky;
        Require(materials.Init() && sky.Init(),"Environment materials failed");
        Camera camera;camera.position={12,1.7f,3.4f};camera.front=glm::normalize(glm::vec3(10,-8,55)-camera.position);
        EnvironmentLighting::current=EnvironmentLighting::AtHour(15,5);SceneLights::Hideout(3,4);
        Renderer::BeginFrame();glViewport(0,0,960,600);sky.Render(camera,960,600);
        Renderer::PrepareFrame(shader,camera,960,600);
        materials.Render(map->batches,shader,camera,960,600,CampLocations::raidToHideout);
        materials.Render(rooms,shader,camera,960,600);
        GLuint query=0;glGenQueries(1,&query);glBeginQuery(GL_SAMPLES_PASSED,query);
        map->vegetation.Render(camera,960,600,CampLocations::raidToHideout);
        glEndQuery(GL_SAMPLES_PASSED);GLuint samples=0;glGetQueryObjectuiv(query,GL_QUERY_RESULT,&samples);glDeleteQueries(1,&query);
        Require(samples>1000,"Imported trees are not visible from the actual hideout coordinates");
        capture("hideout-restored-vegetation.png");
        std::cout<<"Visible imported hideout vegetation samples: "<<samples<<"; all five character packages passed.\n";
    } catch(const std::exception& error) {std::cerr<<error.what()<<'\n';result=1;}
    AssetLifetime::Clear();glfwDestroyWindow(window);glfwTerminate();return result;
}
