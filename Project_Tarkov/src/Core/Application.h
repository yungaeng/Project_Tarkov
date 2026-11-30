#pragma once

// Core
#include "Window.h"
#include "Time.h"
#include "../Scene/SceneManager.h"
#include "../Game/UI/LoadingIndicator.h"

class Application
{
private:
    bool running = true;
    bool shutdown = false;

    Window window;
    SceneManager sceneManager;
    std::unique_ptr<LoadingIndicator> loadingIndicator;
    Time time;

public:
    ~Application() { Shutdown(); }

    bool Init();

    void Run();

    void Shutdown();
};
