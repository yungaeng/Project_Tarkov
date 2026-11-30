#include "Application.h"
#include "AssetLifetime.h"
#include "../Game/Raid/RaidScene.h"
#include "Input.h"
#include "../Graphics/Renderer.h"
#include "Logger.h"
#include "WorldClock.h"
#include "../Game/Config/RaidConfig.h"
#include <memory>

bool Application::Init()
{
    Logger::Init();

    if (!window.Create("프로젝트 타르코프"))
        return false;

    Renderer::Init();
    Input::Init(window.GetNative());
    Time::Init();
    WorldClock::Configure(RaidConfig::RaidStartHour,RaidConfig::DayNightCycleSeconds);

    // Show loading first. The main menu appears only after preparation and the
    // first GPU draw finish; Game Start then accepts entry into the ready scene.
    Input::SetCursorCaptured(false);
    loadingIndicator = std::make_unique<LoadingIndicator>(window.GetNative(),true);
    sceneManager.beforeLoad = [this] {
        Input::SetCursorCaptured(false);
        if (!loadingIndicator)
            loadingIndicator = std::make_unique<LoadingIndicator>(window.GetNative());
    };
    sceneManager.afterLoad = [this](bool success) {
        if (success && loadingIndicator) {
            // Complete the first real draw and driver uploads before revealing Enter.
            glFinish();
            window.SwapBuffers();
            loadingIndicator->Complete();
            while (!window.ShouldClose() && !loadingIndicator->Accepted() && !loadingIndicator->Cancelled()) {
                window.PollEvents();
                Input::Update();
                if (loadingIndicator->TakeFullscreenRequest() || Input::GetKeyDown(GLFW_KEY_F11))
                    window.ToggleFullscreen();
                if (Input::GetKeyDown(GLFW_KEY_ENTER)) loadingIndicator->Activate();
                glfwWaitEventsTimeout(.01);
            }
            if (loadingIndicator->Cancelled()) glfwSetWindowShouldClose(window.GetNative(),GLFW_TRUE);
        }
        loadingIndicator.reset();
        if (success && !window.ShouldClose()) {
            glfwFocusWindow(window.GetNative());
            window.PollEvents(); Input::Update();
            Input::SetCursorCaptured(true);
        }
    };
    sceneManager.Load(std::make_unique<RaidScene>(sceneManager));

    Time::Init(); // Exclude startup loading from the first simulation step.
    Logger::Info("Application Init Complete");
    return true;
}

void Application::Run()
{
    while (running &&
        !window.ShouldClose())
    {
        // Retire the preceding GPU frame before polling. A wait after Input::Update
        // would age this frame's movement and camera input before it is rendered.
        if (!window.WaitForFrame()) {
            // Keep the window responsive without submitting more GPU work.
            // Input callbacks retain presses until the next simulation update.
            window.PollEvents();
            continue;
        }
        time.Update();

        window.PollEvents();

        Input::Update();

        if (Input::GetKeyDown(GLFW_KEY_Q) || window.ShouldClose()) {
            if (sceneManager.RequestClose()) running=false;
            else glfwSetWindowShouldClose(window.GetNative(), GLFW_FALSE);
        }

        if (Input::GetKeyDown(GLFW_KEY_F11))
        {
            window.ToggleFullscreen();
            Input::RestoreCursorMode();
        }

        WorldClock::Advance(Time::deltaTime);
        sceneManager.Update(
            Time::deltaTime);

        sceneManager.ApplyPending();

        sceneManager.Render();

        window.SwapBuffers();
    }
}

void Application::Shutdown()
{
    if (shutdown) return;
    shutdown = true;
    loadingIndicator.reset();
    sceneManager.Shutdown();
    AssetLifetime::Clear();
    Input::Shutdown();
    window.Destroy();
    Logger::Shutdown();
}
