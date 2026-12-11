#include "../../Core/AssetCatalog.h"
#include "RaidResultScene.h"
#include "../Hideout/HideoutScene.h"
#include "../../Scene/SceneManager.h"
#include "../../Core/Input.h"
#include "../../Graphics/Renderer.h"
#include <memory>
#include <stdexcept>
#include <utility>

RaidResultScene::RaidResultScene(SceneManager& manager, Hideout recoveredHideout, RaidSummary raidSummary)
    : sceneManager(manager), hideout(std::move(recoveredHideout)), summary(std::move(raidSummary))
{
}

void RaidResultScene::Init()
{
    character.clothingMask = summary.recoveredClothing;
    character.position = {0, 0, 0};
    character.rotation.y = 0.0f;
    if (!shader.LoadFromFile(AssetCatalog::Shaders_cube_vs, AssetCatalog::Shaders_cube_fs))
        throw std::runtime_error("Result scene shader load failed");
    character.characterId=summary.characterId;
    character.appearance=hideout.appearance;
    character.scale=hideout.activeScale;
    visual.Init(summary.characterId,hideout.appearance);
    visual.Update(0, character, {false, summary.recoveredRifle, false, false, 0, 0, summary.recoveredRifle});
    if (summary.rescuedFemale) {
        rescuedCharacter.position={0,0,0};
        rescuedCharacter.rotation.y=0.f;
        rescuedCharacter.clothingMask=summary.rescuedClothing;
        rescuedCharacter.scale=summary.rescuedScale;
        rescuedVisual.Init(summary.rescuedCharacterId,summary.rescuedAppearance);
        rescuedVisual.Update(0,rescuedCharacter,{false,false,false,false,0,0,false});
    }
    hud.Init(glfwGetCurrentContext());
    Input::SetCursorCaptured(false);
}

void RaidResultScene::Update(float)
{
    if (retrySaveRequested) {
        retrySaveRequested=false;
        if (summary.settlement==RaidSummary::Settlement::PendingSave && hideout.recoveryPendingSave) {
            if (hideout.Save()) {
                summary.settlement=RaidSummary::Settlement::Saved;
                summary.saveError.clear();
                summary.closeWarning=false;
            } else summary.saveError=hideout.message;
        }
    }
    if (summary.settlement!=RaidSummary::Settlement::Saved) { returnRequested=false; return; }
    if (!returnRequested)
        return;

    returnRequested = false;
    sceneManager.RequestLoad(std::make_unique<HideoutScene>(sceneManager, std::move(hideout)));
}

void RaidResultScene::Render()
{
    Renderer::BeginFrame();
    returnRequested = hud.RenderExtractionSummary(summary,character,visual,shader,
        summary.rescuedFemale?&rescuedCharacter:nullptr,
        summary.rescuedFemale?&rescuedVisual:nullptr,&retrySaveRequested);
}

bool RaidResultScene::RequestClose()
{
    if (summary.settlement==RaidSummary::Settlement::Saved) return true;
    summary.closeWarning=true;
    return false;
}

void RaidResultScene::Shutdown()
{
    hud.Shutdown();
    visual.Reset();
    rescuedVisual.Reset();
    shader.Reset();
}
