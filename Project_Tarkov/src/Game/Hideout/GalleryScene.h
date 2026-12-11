#pragma once
#include "HideoutScene.h"
class GalleryScene final : public HideoutScene {
public:
    GalleryScene(SceneManager& manager,Hideout state):HideoutScene(manager,std::move(state)){}
    void Init() override;
    void Update(float dt) override;
};
