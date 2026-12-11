#pragma once
#include "../../Scene/Scene.h"
#include "../../Physics/CollisionWorld.h"
#include "../Character/Player.h"
#include "../Character/PlayerController.h"
#include "../Character/MovementAudio.h"
#include "../Hideout/Hideout.h"
#include "../UI/RaidHud.h"
#include "../../Animation/CharacterVisual.h"
#include "../../Graphics/ThirdPersonCameraController.h"
#include "../../Graphics/WorldMaterials.h"
#include "../../Graphics/Sky.h"
#include "RaidMapResources.h"
#include <memory>

class SceneManager;
// Common presentation lifetime only. Each derived scene owns its gameplay state.
class GameplayScene : public Scene {
public:
    explicit GameplayScene(SceneManager& manager);
    GameplayScene(SceneManager& manager,Hideout state);
    void Update(float) override=0;
    void Render() override=0;
    void Shutdown() override;
protected:
    void InitPresentation();
    SceneManager& sceneManager;
    Hideout hideout;
    bool hasProvidedHideout=false;
    CollisionWorld collisionWorld; // Outlives the player that borrows it.
    std::unique_ptr<Player> player;
    PlayerController playerController;
    MovementAudio movementAudio;
    float breathCooldown=0;
    void UpdatePlayerAudio(float dt,GameSound surface);
    ThirdPersonCameraController cameraController;
    CharacterVisual playerVisual;
    Shader shader;
    Mesh cubeMesh;
    Camera camera;
    RaidHud hud;
    std::shared_ptr<RaidMapResources> raidMap;
    WorldMaterials worldMaterials;
    Sky sky;
};
