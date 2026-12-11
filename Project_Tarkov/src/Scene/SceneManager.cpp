#include "../Core/Logger.h"
#include "SceneManager.h"
#include <utility>
#include "../Core/Time.h"
#include <chrono>
#include <iostream>
#include <exception>
#include "../Core/Input.h"

void SceneManager::Load(std::unique_ptr<Scene> newScene)
{
    if (initializingScene) {
        RequestLoad(std::move(newScene));
        return;
    }

    auto candidate = std::move(newScene);
    const bool previousCursor=Input::IsCursorCaptured();
    RunLoading([&] {
        // Scene render backends share the window's ImGui/OpenGL state.
        if (currentScene) {
            currentScene->Shutdown();
            currentScene.reset();
        }

        initializingScene = true;
        try {
            if (candidate) candidate->Init();
            if (candidate) candidate->Render();
            if (candidate) candidate->CommitLoad();
        } catch (...) {
            if(candidate){candidate->Shutdown();candidate.reset();}
            pendingScene.reset();
            Input::SetCursorCaptured(previousCursor);
            initializingScene = false;
            throw;
        }
        initializingScene = false;

        currentScene = std::move(candidate);
    }, {});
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
        Logger::Stream() << "[Loading] Scene init: "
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
    try {Load(std::move(nextScene));}
    catch(const std::exception& error) {
        Logger::Error(error.what());
        if(!currentScene)throw;
        currentScene->LoadFailed(error.what());
    }
    catch(...) {
        Logger::Error("Unknown scene transition failure");
        if(!currentScene)throw;
        currentScene->LoadFailed("장면을 준비하지 못했습니다. 기존 상태를 유지했습니다.");
    }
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
