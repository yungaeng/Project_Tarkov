#include "SceneManager.h"
#include <utility>
#include "../Core/Time.h"
#include <chrono>
#include <iostream>

void SceneManager::Load(std::unique_ptr<Scene> newScene)
{
    if (initializingScene) {
        RequestLoad(std::move(newScene));
        return;
    }

    auto candidate = std::move(newScene);
    RunLoading([&] {
        // Scene render backends share the window's ImGui/OpenGL state.
        if (currentScene) {
            currentScene->Shutdown();
            currentScene.reset();
        }

        initializingScene = true;
        try {
            if (candidate) candidate->Init();
        } catch (...) {
            initializingScene = false;
            throw;
        }
        initializingScene = false;

        currentScene = std::move(candidate);
    }, [this] { if (currentScene) currentScene->Render(); });
}

void SceneManager::RunLoading(const std::function<void()>& load, const std::function<void()>& warmup)
{
    // Init may itself enter the hideout. Nested preparation belongs to one gate.
    if (loading) { load(); return; }
    loading = true;
    const auto started = std::chrono::steady_clock::now();
    try {
        if (beforeLoad) beforeLoad();
        load();
        if (warmup) warmup();
        std::cout << "[Loading] Scene init: "
            << std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - started).count()
            << " ms\n";
        if (afterLoad) afterLoad(true);
    } catch (...) {
        if (afterLoad) afterLoad(false);
        loading = false;
        Time::Init();
        throw;
    }
    loading = false;
    Time::deltaTime = 0.f;
    Time::Init(); // Neither preparation nor waiting for confirmation is gameplay time.
}

void SceneManager::RequestLoad(std::unique_ptr<Scene> newScene)
{
    pendingScene = std::move(newScene);
}

void SceneManager::ApplyPending()
{
    if (!pendingScene)
        return;

    auto nextScene = std::move(pendingScene);
    Load(std::move(nextScene));
}

void SceneManager::Update(float deltaTime)
{
    if (currentScene)
        currentScene->Update(deltaTime);
}

void SceneManager::Render()
{
    if (currentScene)
        currentScene->Render();
}

void SceneManager::Shutdown()
{
    pendingScene.reset();
    if (currentScene)
    {
        currentScene->Shutdown();
        currentScene.reset();
    }
}

bool SceneManager::RequestClose()
{
    // A pending result scene already owns the unsaved settlement.
    if (pendingScene && !pendingScene->RequestClose()) return false;
    return !currentScene || currentScene->RequestClose();
}
