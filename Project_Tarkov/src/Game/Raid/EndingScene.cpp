#include "EndingScene.h"
#include "../UI/MainMenuScene.h"
#include "../../Scene/SceneManager.h"
#include "../../Core/Input.h"
#include "../../Graphics/Renderer.h"
#include <imgui.h>
#include <imgui_impl_glfw.h>
#include <imgui_impl_opengl3.h>

void EndingScene::Init()
{
    hud.Init(glfwGetCurrentContext());Input::SetCursorCaptured(false);
    hideout.story.endingSeen=true;saved=false;
}
void EndingScene::Update(float)
{
    if(retryRequested){retryRequested=false;saved=DeleteCompletedRunSave(hideout.message);}
    if(returnRequested && saved) {
        returnRequested=false;manager.RequestLoad(std::make_unique<MainMenuScene>(manager));
    }
}
void EndingScene::Render()
{
    Renderer::BeginFrame();ImGui_ImplOpenGL3_NewFrame();ImGui_ImplGlfw_NewFrame();ImGui::NewFrame();
    ImGui::SetNextWindowPos({0,0});ImGui::SetNextWindowSize(ImGui::GetIO().DisplaySize);
    ImGui::Begin("도시 밖으로",nullptr,ImGuiWindowFlags_NoDecoration|ImGuiWindowFlags_NoSavedSettings);
    ImGui::SetCursorPos({ImGui::GetWindowWidth()*.2f,ImGui::GetWindowHeight()*.3f});
    ImGui::BeginGroup();ImGui::TextUnformatted("검문소 너머");ImGui::Separator();
    ImGui::TextWrapped("닫혀 있던 문이 열렸다. 도시의 소음이 등 뒤로 멀어졌다.");
    ImGui::TextWrapped("살아남기 위해 함께했던 사람들과, 돌아갈 곳을 잊지 않았다.");
    ImGui::Spacing();ImGui::TextUnformatted("Project_Tarkov · 이야기 완료");
    if(!saved) {
        ImGui::TextWrapped("%s",hideout.message.c_str());
        if(ImGui::Button("저장 삭제 다시 시도"))retryRequested=true;
    }
    ImGui::BeginDisabled(!saved);
    if(saved)ImGui::TextUnformatted("이번 회차의 저장이 삭제되었습니다.");
    if(ImGui::Button("메인화면으로",{240,40}))returnRequested=true;
    ImGui::EndDisabled();ImGui::EndGroup();ImGui::End();
    ImGui::Render();ImGui_ImplOpenGL3_RenderDrawData(ImGui::GetDrawData());
}
