#include "../../Project_Tarkov/src/Game/World/HideoutMap.h"
#include "../../Project_Tarkov/src/Graphics/HideoutModels.h"

#include "../../Project_Tarkov/src/Graphics/WorldMaterials.h"
#include "../../Project_Tarkov/src/Graphics/Sky.h"
#include "../../Project_Tarkov/src/Core/AssetLifetime.h"
#include <filesystem>
#include <iostream>
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include <stb_image_write.h>

int main()
{
    if (!glfwInit()) return 1;
    glfwWindowHint(GLFW_VISIBLE,GLFW_FALSE);
    glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR,3);
    glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR,3);
    glfwWindowHint(GLFW_OPENGL_PROFILE,GLFW_OPENGL_CORE_PROFILE);
    auto* window=glfwCreateWindow(1600,900,"Stair guard runtime review",nullptr,nullptr);
    if (!window) return 2;
    glfwMakeContextCurrent(window);
    if (!gladLoadGLLoader(reinterpret_cast<GLADloadproc>(glfwGetProcAddress))) return 3;
    Renderer::Init();
    int error=0;
    {
        CollisionWorld world;
        std::vector<WorldGeometry::Batch> batches;
        HideoutMap::Build(world,batches,4,3,-1,false);
        if (!HideoutModels::Available()) return 4;
        std::size_t imported=0;for(const auto& batch:batches)imported+=!batch.textureSet.empty();
        if (!imported) return 7;
        std::vector<WorldGeometry::Batch> limited,posed;CollisionWorld probe;
        HideoutMap::Build(probe,limited,2,0,-1,false);
        HideoutMap::Build(probe,posed,4,3,0,false);
        std::size_t limitedImported=0;for(const auto& batch:limited)limitedImported+=!batch.textureSet.empty();
        if (limitedImported>=imported || posed.size()>=batches.size()) return 8;
        if (!world.IsSupported({28,6.4f,2},.3f,1.7f)) return 6;
        Shader shader;
        WorldMaterials materials;
        Sky sky;
        if (!shader.LoadFromFile("Shaders/cube.vs","Shaders/cube.fs") || !materials.Init() || !sky.Init()) return 5;
        materials.Prepare(batches);
        EnvironmentLighting::current=EnvironmentLighting::AtHour(15,5);
        const auto output=RuntimePaths::AssetRoot().parent_path()/".build/apartment-merge-20261130/renders";
        std::filesystem::create_directories(output);
        auto capture=[&](const char* name,glm::vec3 position,glm::vec3 target,float fov) {
            Camera camera; camera.position=position; camera.front=glm::normalize(target-position); camera.fieldOfView=fov;
            glViewport(0,0,1600,900);
            Renderer::BeginFrame(); sky.Render(camera,1600,900);
            Renderer::PrepareFrame(shader,camera,1600,900);
            materials.Render(batches,shader,camera,1600,900);
            glFinish();
            std::vector<unsigned char> pixels(1600*900*3);
            glPixelStorei(GL_PACK_ALIGNMENT,1);
            glReadPixels(0,0,1600,900,GL_RGB,GL_UNSIGNED_BYTE,pixels.data());
            stbi_flip_vertically_on_write(true);
            if (!stbi_write_png((output/name).string().c_str(),1600,900,3,pixels.data(),1600*3)) ++error;
            if (glGetError()!=GL_NO_ERROR) ++error;
        };
        capture("room-day.png",{5.3f,1.7f,-.6f},{2.5f,1.5f,-4.8f},75);
        capture("bed-detail.png",{3.4f,1.25f,-2.6f},{1.1f,.5f,-4.8f},58);
        capture("case-detail.png",{4.9f,.85f,-5.3f},{3.65f,.28f,-6.8f},55);
        capture("exterior-rear.png",{-15,7,-33},{12,-1,-3},65);
        capture("emergency-exit.png",{3,1.65f,2.8f},{-.5f,1.4f,2},62);
        capture("corridor-approach.png",{23.8f,1.7f,2.8f},{29,.6f,1.1f},75);
        capture("landing-outside.png",{33.5f,2.6f,7},{28.5f,.65f,1.3f},65);
        capture("switchback-guards.png",{35.5f,3,-8.5f},{28.8f,.8f,-2.5f},70);
        capture("upper-and-lower-floors.png",{40,5.5f,12},{28,-1.5f,-1},70);
        std::cout<<"Merged imported apartment with emergency exit/guards: "<<batches.size()<<" batches, "<<world.GetBoxes().size()<<" colliders, GL/write errors="<<error<<"\n";
    }
    AssetLifetime::Clear();
    glfwDestroyWindow(window);glfwTerminate();
    return error;
}
