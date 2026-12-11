#include "Application.h"
#include "AssetLifetime.h"
#include "GameAudio.h"
#include "../Game/Hideout/HideoutScene.h"
#include "Input.h"
#include "../Graphics/Renderer.h"
#include "Logger.h"
#include "WorldClock.h"
#include "../Game/Config/RaidConfig.h"
#include <memory>
#include <fstream>
#include <cstdlib>

bool Application::Init()
{
    Logger::Init();

    if (!window.Create("프로젝트 타르코프"))
        return false;

    Renderer::Init();
    Input::Init(window.GetNative());
    GameSettings::Load();
    GameAudio::Get().Init();
    Time::Init();
    WorldClock::Configure(RaidConfig::RaidStartHour,RaidConfig::DayNightCycleSeconds);

    // Show loading first. The main menu appears only after preparation and the
    // first GPU draw finish; Game Start then accepts entry into the ready scene.
    Input::SetCursorCaptured(false);
    loadingIndicator = std::make_unique<LoadingIndicator>(window.GetNative(),true);
    sceneManager.toggleFullscreen=[this]{window.ToggleFullscreen();};
    sceneManager.beforeLoad = [this] {
        Input::SetCursorCaptured(false);
        if (!loadingIndicator)
            loadingIndicator = std::make_unique<LoadingIndicator>(window.GetNative());
    };
    sceneManager.afterLoad = [this](bool success) {
        // Init has already selected the destination scene's cursor mode.
        const bool sceneCapturesCursor = Input::IsCursorCaptured();
        if (success && loadingIndicator) {
            Input::SetCursorCaptured(false); // Start menu and transition presentation.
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
            Input::SetCursorCaptured(sceneCapturesCursor);
        }
    };
    sceneManager.Load(std::make_unique<HideoutScene>(sceneManager));

    Time::Init(); // Exclude startup loading from the first simulation step.
    Logger::Info("Application Init Complete");
    return true;
}

void Application::Run()
{
    // Opt-in local diagnostics. No input values or frame data are written unless
    // the caller supplies an explicit output path for this process.
    std::ofstream frameMetrics;
    char* metricsPath=nullptr;size_t metricsPathLength=0;
    if(_dupenv_s(&metricsPath,&metricsPathLength,"TARKOV_FRAME_METRICS")==0 && metricsPath) {
        frameMetrics.open(metricsPath);
        std::free(metricsPath);
        if(frameMetrics) frameMetrics<<"frame,time_s,focused,wait_ms,poll_ms,update_ms,render_ms,present_ms,frame_ms,input_to_present_cpu_ms,key_edges\n";
    }
    unsigned long long frameNumber=0;
    double pendingWaitMs=0;
    while (running &&
        !window.ShouldClose())
    {
        const double frameStart=frameMetrics.is_open()?glfwGetTime():0;
        // Retire the preceding GPU frame before polling. A wait after Input::Update
        // would age this frame's movement and camera input before it is rendered.
        if (!window.WaitForFrame()) {
            // Keep the window responsive without submitting more GPU work.
            // Input callbacks retain presses until the next simulation update.
            window.PollEvents();
            if(frameMetrics) pendingWaitMs+=(glfwGetTime()-frameStart)*1000;
            continue;
        }
        time.Update();
        const double waitEnd=frameMetrics.is_open()?glfwGetTime():0;

        window.PollEvents();

        Input::Update();
        const double inputTime=frameMetrics.is_open()?glfwGetTime():0;

        if (window.ShouldClose()) {
            if (sceneManager.RequestClose()) running=false;
            else glfwSetWindowShouldClose(window.GetNative(), GLFW_FALSE);
        }
        if(!running)break;

        if (Input::GetKeyDown(GLFW_KEY_F11))
        {
            window.ToggleFullscreen();
            Input::RestoreCursorMode();
        }

        WorldClock::Advance(Time::deltaTime);
        sceneManager.Update(
            Time::deltaTime);

        sceneManager.ApplyPending();
        const double updateEnd=frameMetrics.is_open()?glfwGetTime():0;

        sceneManager.Render();
        const double renderEnd=frameMetrics.is_open()?glfwGetTime():0;

        window.SwapBuffers();
        if(frameMetrics) {
            const double presentEnd=glfwGetTime();unsigned edges=0;
            const int keys[]={GLFW_KEY_W,GLFW_KEY_A,GLFW_KEY_S,GLFW_KEY_D,GLFW_KEY_V,GLFW_KEY_Z,GLFW_KEY_TAB,GLFW_KEY_R,GLFW_KEY_1,GLFW_KEY_2,GLFW_KEY_3,GLFW_KEY_T,GLFW_KEY_ENTER,GLFW_KEY_ESCAPE};
            for(unsigned k=0;k<14;++k)if(Input::GetKeyDown(keys[k]))edges|=1u<<k;
            frameMetrics<<frameNumber++<<','<<presentEnd<<','<<Input::IsFocused()<<','<<pendingWaitMs+(waitEnd-frameStart)*1000<<','<<(inputTime-waitEnd)*1000<<','
                <<(updateEnd-inputTime)*1000<<','<<(renderEnd-updateEnd)*1000<<','<<(presentEnd-renderEnd)*1000<<','
                <<pendingWaitMs+(presentEnd-frameStart)*1000<<','<<(presentEnd-inputTime)*1000<<','<<edges<<'\n';
            pendingWaitMs=0;
        }
    }
}

void Application::Shutdown()
{
    if (shutdown) return;
    shutdown = true;
    loadingIndicator.reset();
    sceneManager.Shutdown();
    GameAudio::Get().Shutdown();
    AssetLifetime::Clear();
    Input::Shutdown();
    window.Destroy();
    Logger::Shutdown();
}
