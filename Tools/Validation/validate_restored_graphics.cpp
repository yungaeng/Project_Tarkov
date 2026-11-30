#include "Graphics/WorldMaterials.h"
#include "Graphics/Sky.h"
#include "Graphics/FireEffects.h"
#include "Game/World/RaidMapResources.h"
#include "Game/World/SceneLights.h"
#include "Game/Character/Character.h"
#include "Game/Combat/LootSystem.h"
#include "Core/AssetLifetime.h"
#include <filesystem>
#include <iostream>
#include <stdexcept>
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include <stb_image_write.h>

static void Require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

int main(int argc, char** argv) {
    if (!glfwInit()) return 2;
    glfwWindowHint(GLFW_VISIBLE, GLFW_FALSE);
    glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR, 3);
    glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR, 3);
    glfwWindowHint(GLFW_OPENGL_PROFILE, GLFW_OPENGL_CORE_PROFILE);
    auto* window = glfwCreateWindow(960, 600, "Restored graphics validation", nullptr, nullptr);
    if (!window) return 3;
    glfwMakeContextCurrent(window);
    if (!gladLoadGLLoader(reinterpret_cast<GLADloadproc>(glfwGetProcAddress))) return 4;
    int result = 0;
    try {
        Renderer::Init();
        auto map = RaidMapResources::Acquire();
        Require(map == RaidMapResources::Acquire(), "Raid map cache did not share resources");
        Vegetation imported;
        Require(imported.Init(), "Imported vegetation unavailable; primitive fallback is insufficient");
        WorldMaterials materials;
        Require(materials.Init(), "Environment texture or shader unavailable");
        Sky sky; FireEffects fire; Shader shader;
        Require(sky.Init() && fire.Init(), "Sky or fire shader failed");
        Require(shader.LoadFromFile("Shaders/cube.vs", "Shaders/cube.fs"), "Current character shader failed");
        // Terrain support must remain compatible with the current character movement.
        CollisionWorld slope;
        slope.SetGroundSampler(+[](float x, float) { return x * .3f; });
        Character walker; walker.SetCollisionWorld(&slope); walker.Update(.02f);
        walker.SetMovement({1,0,0}, 3);
        for (int i=0; i<120; ++i) walker.Update(1.f/60);
        Require(std::abs(walker.position.x-6)<.01f && std::abs(walker.position.y-1.8f)<.002f,
            "Current character cannot follow restored terrain");
        walker.StopMovement(); Require(walker.Jump(), "Terrain jump failed");
        for (int i=0; i<180; ++i) walker.Update(1.f/60);
        Require(walker.IsGrounded() && std::abs(walker.position.y-1.8f)<.002f, "Terrain landing failed");
        float hit=0;
        Require(slope.RayGround({3,5,0},{0,-1,0},10,hit) && std::abs(hit-4.1f)<.002f,
            "Terrain ray did not stop at the visible surface");
        Require(!slope.CanOccupy({3,.7f,0},.35f,1.8f) && slope.CanWalkTo({3,.7f,0},.35f,1.8f),
            "AI walking probe cannot step onto a slope");
        LootSystem dropped;
        Require(dropped.DropNear({3,.9f,0},{ItemType::Ammo,1},slope), "Cannot drop items on terrain");
        const auto item=dropped.WorldItems().front().position;
        Require(std::abs(item.y-WorldItem::HalfSize-slope.GroundHeight(item.x,item.z))<.002f,
            "Dropped item is not supported by terrain");
        const std::filesystem::path output = argc>1 ? argv[1] : ".build/recovery-graphics-20261130";
        std::filesystem::create_directories(output);
        Camera camera;
        camera.position = {-185, 8, -177};
        camera.front = glm::normalize(glm::vec3(-174, 2, -145)-camera.position);
        auto capture = [&](const char* name, float hour) {
            EnvironmentLighting::current = EnvironmentLighting::AtHour(hour, 5);
            SceneLights::Camps(5);
            Renderer::BeginFrame(); glViewport(0,0,960,600);
            sky.Render(camera,960,600);
            Renderer::PrepareFrame(shader,camera,960,600);
            materials.Render(map->batches,shader,camera,960,600);
            map->vegetation.Render(camera,960,600);
            fire.Render(camera,960,600,5,CampLocations::Fires());
            glFinish();
            Require(glGetError()==GL_NO_ERROR, "OpenGL error in restored render passes");
            std::vector<unsigned char> pixels(960*600*3);
            glPixelStorei(GL_PACK_ALIGNMENT,1);
            glReadPixels(0,0,960,600,GL_RGB,GL_UNSIGNED_BYTE,pixels.data());
            double luminance=0;
            for (std::size_t i=0; i<pixels.size(); i+=3)
                luminance += pixels[i]*.2126+pixels[i+1]*.7152+pixels[i+2]*.0722;
            luminance /= 960.*600.;
            stbi_flip_vertically_on_write(true);
            Require(stbi_write_png((output/name).string().c_str(),960,600,3,pixels.data(),960*3)!=0,
                "Could not save graphics capture");
            return luminance;
        };
        const auto day = capture("restored-day.png",14);
        const auto night = capture("restored-night.png",0);
        Require(day>night*1.5 && night>0, "Day/night lighting did not change output");
        std::cout << "Graphics passed: actual OpenGL shader compilation, environment textures, "
            "shared raid map, terrain movement/jump, vegetation, sky, fire, day/night. Luminance: "
            << day << " / " << night << '\n';
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n'; result=1;
    }
    AssetLifetime::Clear();
    glfwDestroyWindow(window); glfwTerminate();
    return result;
}
