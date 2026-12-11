#pragma once
#include "../../Scene/SceneManager.h"
#include "../../Core/Input.h"
#include "../../Graphics/Renderer.h"
#include "../Hideout/HideoutScene.h"
#include "LoadingIndicator.h"

// Reuse the application's native title presentation. No hideout/profile is
// loaded until Game Start is selected, so the completed save stays deleted.
class MainMenuScene final : public Scene {
    SceneManager& manager;
    std::unique_ptr<LoadingIndicator> menu;
public:
    explicit MainMenuScene(SceneManager& value):manager(value){}
    void Init() override {Input::SetCursorCaptured(false);menu=std::make_unique<LoadingIndicator>(glfwGetCurrentContext(),true);menu->Complete();}
    void Update(float) override {
        if(!menu)return;
        if(menu->TakeFullscreenRequest()&&manager.toggleFullscreen)manager.toggleFullscreen();
        if(Input::GetKeyDown(GLFW_KEY_ENTER))menu->Activate();
        if(menu->Cancelled()){glfwSetWindowShouldClose(glfwGetCurrentContext(),GLFW_TRUE);return;}
        if(menu->Accepted()){menu.reset();manager.RequestLoad(std::make_unique<HideoutScene>(manager));}
    }
    void Render() override {Renderer::BeginFrame();}
    void Shutdown() override {menu.reset();}
    bool BlocksQuitKey() const override{return true;}
};
