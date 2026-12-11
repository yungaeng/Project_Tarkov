#pragma once
#include <memory>
#include <functional>
#include "Scene.h"

class SceneManager
{
    friend struct CoastalCityValidation;
private:
    std::unique_ptr<Scene> currentScene;
    std::unique_ptr<Scene> pendingScene;
    bool loading = false;
    bool initializingScene = false;

public:
    // Presentation callbacks also cover transitions within a scene.
    std::function<void()> beforeLoad;
    std::function<void(bool)> afterLoad;
    std::function<void()> toggleFullscreen;
    void RunLoading(const std::function<void()>& load, const std::function<void()>& warmup);
    void Load(std::unique_ptr<Scene> newScene);
    void RequestLoad(std::unique_ptr<Scene> newScene);
    void ApplyPending();

    void Update(float deltaTime);

    void Render();

    void Shutdown();
    bool RequestClose();
    bool BlocksQuitKey() const { return currentScene && currentScene->BlocksQuitKey(); }
};
