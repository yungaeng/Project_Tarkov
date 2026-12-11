#include "GameplayScene.h"
#include "../../Core/AssetCatalog.h"
#include "../../Core/RuntimePaths.h"
#include "../../Core/Logger.h"
#include "../../Core/Input.h"
#include <stdexcept>
#include <algorithm>

GameplayScene::GameplayScene(SceneManager& manager):sceneManager(manager){}
GameplayScene::GameplayScene(SceneManager& manager,Hideout state)
    :sceneManager(manager),hideout(std::move(state)),hasProvidedHideout(true){}

void GameplayScene::InitPresentation()
{
    Relationship::System::LoadEvents(RuntimePaths::Asset("Dialogue/events.layout"),[](const std::string& line){Logger::Info(line);});
    if(!hasProvidedHideout)hideout.Load();
    raidMap=RaidMapResources::Acquire();
    worldMaterials.Init();worldMaterials.Prepare(raidMap->batches);raidMap->city.Prepare(worldMaterials);sky.Init();
    if(!shader.LoadFromFile(AssetCatalog::Shaders_cube_vs,AssetCatalog::Shaders_cube_fs))throw std::runtime_error("Scene shader load failed");
    cubeMesh.CreateCube();hud.Init(glfwGetCurrentContext());
    camera=Camera{};playerController.Reset();
    movementAudio.Reset();breathCooldown=0;
}

void GameplayScene::UpdatePlayerAudio(float dt,GameSound surface)
{
    if(!player||!player->vitals.Alive()){movementAudio.Reset();return;}
    if(!Input::IsFocused()){movementAudio.Reset();return;}
    movementAudio.Update(*player,camera.position,camera.front,surface);
    breathCooldown=(std::max)(0.f,breathCooldown-dt);
    if(player->vitals.Stamina()<20&&breathCooldown==0){
        GameAudio::Get().Play(GameSound::Breath,.28f);breathCooldown=1.4f;
    }
}

void GameplayScene::Shutdown()
{
    hud.DiscardPending();hud.Shutdown();
    movementAudio.Reset();
    player.reset();playerVisual.Reset();raidMap.reset();
    worldMaterials.Clear();sky.Reset();collisionWorld.Clear();cubeMesh.Reset();shader.Reset();
}
