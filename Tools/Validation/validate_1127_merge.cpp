#include "Animation/CharacterVisual.h"
#include "Core/AssetLifetime.h"
#include "Game/Character/Player.h"
#include "Game/Combat/CombatSystem.h"
#include "Game/Combat/LootSystem.h"
#include "Game/Combat/LootGeometry.h"
#include "Game/Inventory/InventoryActions.h"
#include "Game/Raid/RaidStatus.h"
#include "Game/UI/RaidHud.h"
#include "Game/World/RaidMapResources.h"
#include "Game/World/IndustrialZone.h"
#include "Graphics/Renderer.h"
#include <cassert>
#include <crtdbg.h>
#include <cmath>
#include <filesystem>
#include <iostream>
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include <stb_image_write.h>

static void Capture(const char* name) {
    glFinish();assert(glGetError()==GL_NO_ERROR);
    std::vector<unsigned char> pixels(960*600*3);
    glPixelStorei(GL_PACK_ALIGNMENT,1);glReadPixels(0,0,960,600,GL_RGB,GL_UNSIGNED_BYTE,pixels.data());
    stbi_flip_vertically_on_write(true);
    auto path=std::filesystem::path(".build/remaining-merge-20261130/renders")/name;
    assert(stbi_write_png(path.string().c_str(),960,600,3,pixels.data(),960*3));
}
int main() {
    _CrtSetReportMode(_CRT_ASSERT,_CRTDBG_MODE_FILE);_CrtSetReportFile(_CRT_ASSERT,_CRTDBG_FILE_STDERR);
    _set_abort_behavior(0,_WRITE_ABORT_MSG|_CALL_REPORTFAULT);
    assert(glfwInit());glfwWindowHint(GLFW_VISIBLE,GLFW_FALSE);
    glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR,3);glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR,3);
    glfwWindowHint(GLFW_OPENGL_PROFILE,GLFW_OPENGL_CORE_PROFILE);
    auto* window=glfwCreateWindow(960,600,"Merged runtime validation",nullptr,nullptr);assert(window);
    glfwMakeContextCurrent(window);assert(gladLoadGLLoader((GLADloadproc)glfwGetProcAddress));
    std::filesystem::create_directories(".build/remaining-merge-20261130/renders");
    {
        Renderer::Init();Shader shader;assert(shader.LoadFromFile("Shaders/cube.vs","Shaders/cube.fs"));
        Camera camera;camera.position={0,.9f,2.7f};camera.front=glm::normalize(glm::vec3(0,.35f,0)-camera.position);
        Mesh cube;cube.CreateCube();LootSystem loot;loot.PrepareAssets();
        CollisionWorld floor;floor.AddBox({{-100,-1,-100},{100,0,100}});
        const ItemType types[]={ItemType::Rifle,ItemType::Pistol,ItemType::Magazine,ItemType::PistolMagazine,ItemType::Water,ItemType::Bandage,ItemType::Ammo};
        for(int i=0;i<7;++i) {
            ItemStack item{types[i],1};if(IsWeapon(item.type)){item.magazineInserted=true;item.rounds=7;}
            const auto bounds=LootGeometry::For(item.type);
            loot.Spawn({(i-3)*.43f,-bounds.min.y+.001f,0},item);
        }
        Renderer::BeginFrame();glViewport(0,0,960,600);Renderer::PrepareFrame(shader,camera,960,600);
        loot.Render(shader,cube,camera,960,600);Capture("world-items.png");
        Player player;player.characterId=CharacterId::KoreanSurvivor;player.appearance=PlayerAppearance::Male;
        player.rotation.y=0;
        CharacterVisual visual;visual.Init(player.characterId,player.appearance);
        for(bool pistol:{false,true}) {
            WeaponVisual weapon;weapon.Init();weapon.SetPistol(pistol);
            const auto rear=pistol?glm::vec3(0,.095f,-.024f):WeaponVisual::RearSightPoint();
            const auto front=pistol?glm::vec3(0,.094f,.157f):WeaponVisual::FrontSightPoint();
            for(float pitch:{-65.f,0.f,65.f}) {
                const glm::vec3 eye(0,1.7f,0),direction(0,std::sin(glm::radians(pitch)),std::cos(glm::radians(pitch)));
                const auto model=weapon.IronSightMatrix(eye,pitch);
                for(auto sight:{rear,front}) {
                    const auto delta=glm::vec3(model*glm::vec4(sight,1))-eye;
                    assert(glm::length(glm::cross(delta,direction))<.00001f && glm::dot(delta,direction)>.1f);
                }
            }
            CharacterVisualState state;state.equipped=true;state.aiming=true;state.firstPerson=true;state.pistol=pistol;
            for(int frame=0;frame<90;++frame)visual.Update(1.f/60,player,state);
            Camera ads;ads.position=visual.FirstPersonCameraPosition(player);ads.front={0,0,1};ads.fieldOfView=60;
            Renderer::BeginFrame();Renderer::PrepareFrame(shader,ads,960,600);
            GLuint query=0;glGenQueries(1,&query);glBeginQuery(GL_SAMPLES_PASSED,query);
            visual.Render(player,shader,ads,960,600,glm::vec3(1),true);
            glEndQuery(GL_SAMPLES_PASSED);GLuint samples=0;glGetQueryObjectuiv(query,GL_QUERY_RESULT,&samples);glDeleteQueries(1,&query);
            assert(samples>1000);
            Capture(pistol?"pistol-ads.png":"k2-ads.png");
            state.reloadRemaining=1.f;state.fired=true;visual.Update(.016f,player,state);
            Renderer::BeginFrame();visual.Render(player,shader,camera,960,600);assert(glGetError()==GL_NO_ERROR);
        }
        for(int room=0;room<4;++room) {
            Character target,searcher;CharacterVisual targetVisual,searchVisual;
            targetVisual.Init(CharacterId::CombatMedic,PlayerAppearance::Female);
            searchVisual.Init(CharacterId::KoreanSurvivor,PlayerAppearance::Male);
            CharacterVisualState targetState;targetState.hasWeapon=false;targetState.dead=room!=1;targetState.scriptedCorpsePose=room!=1;
            targetVisual.SetRoomTwoLootPose(room==1?1:room>=2?room+3:0);
            targetVisual.Update(room==0?10.f:0.f,target,targetState);
            searcher.SetLooting(true);searcher.rotation.y=180;searcher.position={0,.7f,0};
            searchVisual.SetRoomTwoLootPose(room==1?2:room>=2?room+1:0);
            CharacterVisualState searchState;searchState.hasWeapon=false;searchVisual.Update(0,searcher,searchState);
            const auto originalMask=searcher.clothingMask,targetMask=target.clothingMask;
            assert(searchVisual.BeginFarmingPair(searcher,target,targetVisual,[](const glm::vec3&){return true;}));
            const auto anchor=searcher.position;
            for(int frame=0;frame<20;++frame){searchVisual.Update(.016f,searcher,searchState);assert(searchVisual.UpdateFarmingPair(searcher,target,targetVisual));}
            assert(searcher.position==anchor && searcher.clothingMask==originalMask && target.clothingMask==targetMask);
            searchVisual.SetFarmingPresentation(false);targetVisual.SetFarmingPresentation(false);
        }
        auto map=RaidMapResources::Acquire();CombatSystem combat;
        for(const auto& spawn:IndustrialZone::Spawns()) {
            combat.Init(map->collision,spawn);assert(combat.LivingEnemies()>=5&&combat.LivingEnemies()<=10);
            for(const auto& enemy:combat.Enemies()) {
                assert(glm::length(glm::vec2(enemy.body.position.x-spawn.x,enemy.body.position.z-spawn.z))>=45.f);
                assert(map->collision.CanOccupy(enemy.body.position,enemy.body.GetSettings().bodyRadius,enemy.body.GetBodyHeight()));
            }
        }
        InventoryActions actions;RaidHud hud;hud.Init(window);RaidStatus raid;raid.phase=RaidPhase::Active;
        for(auto state:{ExtractionState::WaitingForRescue,ExtractionState::Searching,ExtractionState::CountingDown}) {
            raid.extractionState=state;raid.extraction=2;
            Renderer::BeginFrame();hud.Render(player,loot,combat,actions,false,raid,map->collision,shader);
            Capture(state==ExtractionState::CountingDown?"extraction-countdown.png":state==ExtractionState::Searching?"extraction-searching.png":"extraction-rescue.png");
        }
        CollisionWorld wall;const glm::vec3 focus(0,1.6f,0),desired(0,1.65f,2.4f);
        assert(wall.ConstrainCamera(focus,desired)==desired);
        wall.AddBox({{-2,0,1},{2,3,1.01f}});auto constrained=wall.ConstrainCamera(focus,desired);
        assert(constrained.z>.7f&&constrained.z<.75f);
        hud.Shutdown();combat.Reset();
        std::cout<<"Merged runtime passed: seven world models, rifle/pistol ADS+reload, four paired poses, all player spawns with 5-10 enemies, extraction HUD, camera sweep, zero GL errors.\n";
    }
    AssetLifetime::Clear();glfwDestroyWindow(window);glfwTerminate();
}
