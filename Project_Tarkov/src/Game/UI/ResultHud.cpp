#include <Windows.h>
#include "RaidHud.h"
#include "../Raid/RaidStatus.h"
#include "../Raid/RaidSummary.h"
#include "../Hideout/Hideout.h"
#include "../World/IndustrialZone.h"
#include <cmath>
#include <algorithm>
#include "../Inventory/Inventory.h"
#include "InventoryUi.h"
#include "../Character/Player.h"
#include "../Combat/CombatSystem.h"
#include "../Inventory/InventoryActions.h"
#include "../../Core/Input.h"
#include "../Combat/LootSystem.h"
#include "../../Animation/CharacterVisual.h"
#include "../../Graphics/Camera.h"
#include "../../Graphics/Renderer.h"
#include "../../Graphics/Shader.h"
#include <imgui.h>
#include <imgui_impl_glfw.h>
#include <imgui_impl_opengl3.h>
#include <stdexcept>
#include <filesystem>
#include <array>
#include <vector>

#include "HudWidgets.h"
using namespace HudWidgets;

bool RaidHud::RenderExtractionSummary(const RaidSummary& summary, Player& character,
    CharacterVisual& visual, Shader& shader, Character* rescuedCharacter,
    CharacterVisual* rescuedVisual, bool* retrySave, bool showCharacterPreview)
{
    if (!rendererReady) return false;
    ImGui_ImplOpenGL3_NewFrame();
    ImGui_ImplGlfw_NewFrame();
    if (ImGui::GetIO().DisplaySize.x <= 0 || ImGui::GetIO().DisplaySize.y <= 0) return false;
    ImGui::NewFrame();

    const auto& io = ImGui::GetIO();
    const ImVec4 accent(.78f, .68f, .42f, 1);
    ImGui::SetNextWindowPos({0, 0});
    ImGui::SetNextWindowSize(io.DisplaySize);
    ImGui::Begin("탈출 결과", nullptr,
        ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoMove);
    const bool extracted = summary.outcome == RaidSummary::Outcome::Extracted;
    const char* outcome = extracted ? "탈출 성공" :
        summary.outcome == RaidSummary::Outcome::Dead ? "전사" : "시간 초과 · MIA";
    ImGui::TextColored(extracted ? ImVec4(.40f,.90f,.55f,1) : ImVec4(.95f,.30f,.30f,1), "%s", outcome);
    ImGui::SameLine();
    ImGui::TextDisabled("/ 산업지대 레이드 결과");
    ImGui::Separator();

    ImGui::BeginChild("결과 캐릭터", {0, io.DisplaySize.y * (showCharacterPreview ? .43f : .12f)}, true);
    std::vector<CharacterPreview> previews;
    previews.reserve(2);
    auto drawPreview=[&](const char* childId,const char* label,Character& model,
        CharacterVisual& modelVisual,bool hasRifle,float childWidth=0.f) {
        ImGui::BeginChild(childId,{childWidth,0},false);
        ImGui::TextUnformatted(label);
        const ImVec2 modelPosition=ImGui::GetCursorScreenPos();
        const ImVec2 modelSize(ImGui::GetContentRegionAvail().x,
            (std::max)(180.f,ImGui::GetContentRegionAvail().y-4.f));
        auto* draw=ImGui::GetWindowDrawList();
        draw->AddRectFilled(modelPosition,{modelPosition.x+modelSize.x,modelPosition.y+modelSize.y},
            IM_COL32(25,29,26,235),3.f);
        previews.push_back({&modelVisual,&model,&shader,{},modelPosition,modelSize,
            io.DisplayFramebufferScale,hasRifle});
        auto& preview=previews.back();
        preview.camera.position={0,1.f,3.4f};
        preview.camera.front={0,0,-1};
        preview.camera.up={0,1,0};
        preview.camera.fieldOfView=38.f;
        draw->AddCallback(DrawCharacterPreview,&preview);
        draw->AddCallback(ImDrawCallback_ResetRenderState,nullptr);
        ImGui::Dummy(modelSize);
        ImGui::EndChild();
    };
    if (!showCharacterPreview) {
        // A failed raid needs no fresh character/model resources or corpse draw.
        // Keep its saved settlement and navigation available independently.
        ImGui::TextWrapped("%s", summary.outcome == RaidSummary::Outcome::Dead
            ? "플레이어가 사망했습니다. 아래에서 전사 결과와 손실 장비를 확인하세요."
            : "제한 시간이 끝났습니다. 아래에서 레이드 결과와 손실 장비를 확인하세요.");
    } else if (summary.rescuedFemale && rescuedCharacter && rescuedVisual) {
        const float modelColumn=ImGui::GetContentRegionAvail().x*.5f-4.f;
        drawPreview("플레이어 모델","플레이어",character,visual,summary.recoveredRifle,modelColumn);
        ImGui::SameLine();
        drawPreview("합류한 여캐 모델","여캐 (합류함)",*rescuedCharacter,
            *rescuedVisual,false,modelColumn);
    } else {
        drawPreview("플레이어 모델","플레이어",character,visual,summary.recoveredRifle);
    }
    ImGui::EndChild();

    ImGui::TextColored(accent, "소요 시간");
    ImGui::SameLine();
    ImGui::Text("%02d분 %02d초", summary.durationSeconds / 60, summary.durationSeconds % 60);

    const float footerHeight=summary.settlement==RaidSummary::Settlement::Saved ? 84.f :
        summary.closeWarning ? 260.f : 200.f;
    const float detailsHeight = (std::max)(80.f, ImGui::GetContentRegionAvail().y-footerHeight);
    const float columnWidth = (io.DisplaySize.x - 60.0f) * 0.5f;
    ImGui::BeginChild("처치 기록", {columnWidth, detailsHeight}, true);
    ImGui::TextColored(accent, "처치 기록");
    if (summary.kills.empty()) {
        ImGui::TextUnformatted("처치한 적이 없습니다.");
    } else {
        for (const auto& kill : summary.kills)
            ImGui::Text("%s | %s | %s | 피격 부위: %s",
                kill.time.c_str(), kill.target.c_str(), kill.location.c_str(), kill.hitLocation.c_str());
    }
    ImGui::EndChild();

    ImGui::SameLine();
    ImGui::BeginChild(extracted ? "획득 장비" : "손실 안내", {0, detailsHeight}, true);
    ImGui::TextColored(accent, extracted ? "획득 장비 (기존 장비 제외)" : "레이드 결과");
    if (!extracted) {
        ImGui::TextWrapped("출격 장비와 레이드에서 획득한 물품을 잃었습니다. 은신처에 보관한 물품은 유지됩니다.");
        if (!summary.lostEquipment.empty()) {
            ImGui::Spacing();
            ImGui::TextUnformatted("손실 장비");
            for (const auto& equipment : summary.lostEquipment)
                ImGui::BulletText("%s", equipment.c_str());
        }
    } else
    if (summary.acquiredEquipment.empty()) {
        ImGui::TextUnformatted("새로 획득한 장비가 없습니다.");
    } else {
        for (const auto& equipment : summary.acquiredEquipment)
            ImGui::BulletText("%s", equipment.c_str());
    }
    ImGui::EndChild();

    ImGui::Spacing();
    const bool saved=summary.settlement==RaidSummary::Settlement::Saved;
    if (!saved) {
        ImGui::TextColored(ImVec4(1.f,.65f,.3f,1.f),
            summary.settlement==RaidSummary::Settlement::PendingSave ? "정산 저장 대기" : "정산 적용 실패");
        ImGui::TextWrapped("%s",summary.saveError.c_str());
        if (summary.closeWarning)
            ImGui::TextWrapped("아직 저장되지 않았습니다. 저장을 완료한 뒤 종료하세요. 강제 종료하면 미저장 결과를 잃을 수 있습니다.");
        if (summary.settlement==RaidSummary::Settlement::PendingSave &&
            ImGui::Button("저장 다시 시도",{250,40}) && retrySave) *retrySave=true;
    }
    ImGui::SetCursorPosX((std::max)(0.0f, (io.DisplaySize.x - 250.0f) * 0.5f));
    ImGui::BeginDisabled(!saved);
    const bool returnToHideout = ImGui::Button("은신처로 돌아가기", {250, 48});
    ImGui::EndDisabled();
    ImGui::End();
    ImGui::Render();
    ImGui_ImplOpenGL3_RenderDrawData(ImGui::GetDrawData());
    return returnToHideout;
}
