#pragma once
#include "../../Scene/Scene.h"
#include "../Hideout/Hideout.h"
#include "../UI/RaidHud.h"
#include "CompletedRunSave.h"
class SceneManager;
class EndingScene final : public Scene {
    friend struct CoastalCityValidation;
    SceneManager& manager;
    Hideout hideout;
    RaidHud hud;
    bool returnRequested=false,retryRequested=false;
    bool saved=false;
public:
    EndingScene(SceneManager& m,Hideout h):manager(m),hideout(std::move(h)){}
    void Init() override;
    void CommitLoad() override { saved=DeleteCompletedRunSave(hideout.message); }
    void Update(float dt) override;
    void Render() override;
    void Shutdown() override {hud.Shutdown();}
    bool BlocksQuitKey() const override{return true;}
    bool RequestClose() override{return saved;}
};
