#include "../Inventory/RaidInventoryCommands.h"
#include "../../Core/LoadingTimer.h"
#include "../../Core/AssetCatalog.h"
#include <Windows.h>
#include "RaidHud.h"
#include "../Raid/RaidStatus.h"
#include "../Raid/RaidSummary.h"
#include "../Hideout/Hideout.h"
#include "../World/IndustrialZone.h"
#include "../World/CoastalCity.h"
#include "../../Core/WorldClock.h"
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
#include <cstdio>

#include "HudWidgets.h"
using namespace HudWidgets;

namespace {
void DrawExtractionProgress(const RaidStatus& raid)
{
    if (raid.phase != RaidPhase::Active || raid.extractionState == ExtractionState::Outside) return;
    const auto& io = ImGui::GetIO();
    char label[160]{};
    const bool counting = raid.extractionState == ExtractionState::CountingDown;
    if (counting)
        std::snprintf(label, sizeof(label), "탈출까지 : %.1f초",
            (std::max)(0.f, RaidConfig::DefaultExtractTime - raid.extraction));
    else
        std::snprintf(label, sizeof(label), "%s", raid.extractionState==ExtractionState::Closed ?
            "탈출구가 닫혀 있습니다 · 다른 탈출구를 이용하세요" : raid.extractionState == ExtractionState::WaitingForRescue ?
            "동행자가 탈출 구역에 도착해야 합니다" : "수색을 종료하면 탈출을 시작합니다");

    const float width = (std::min)(io.DisplaySize.x - 24.f, counting ? 270.f : 410.f);
    const float textWidth = (std::max)(1.f, width - 64.f);
    const auto size = ImGui::CalcTextSize(label, nullptr, false, textWidth);
    const float height = (std::max)(42.f, size.y + 22.f);
    const ImVec2 low((io.DisplaySize.x - width) * .5f, io.DisplaySize.y * .82f - height * .5f);
    const ImVec2 high(low.x + width, low.y + height);
    auto* draw = ImGui::GetForegroundDrawList();
    const ImU32 ink = IM_COL32(12, 19, 5, 255);
    draw->AddRectFilled(low, high, counting ? IM_COL32(126, 174, 0, 245) : IM_COL32(195, 163, 61, 245));
    draw->AddRect(low, high, IM_COL32(44, 57, 18, 230));
    // Original exit-door/arrow pictogram, independent of optional icon fonts.
    const ImVec2 icon(low.x + 16.f, low.y + height * .5f - 8.f);
    draw->AddRect(icon, {icon.x + 10.f, icon.y + 16.f}, ink, 0, 0, 2.f);
    draw->AddLine({icon.x + 5.f, icon.y + 8.f}, {icon.x + 19.f, icon.y + 8.f}, ink, 2.f);
    draw->AddLine({icon.x + 14.f, icon.y + 3.f}, {icon.x + 19.f, icon.y + 8.f}, ink, 2.f);
    draw->AddLine({icon.x + 19.f, icon.y + 8.f}, {icon.x + 14.f, icon.y + 13.f}, ink, 2.f);
    draw->AddText(ImGui::GetFont(), ImGui::GetFontSize(),
        {low.x + 50.f + (textWidth - size.x) * .5f, low.y + (height - size.y) * .5f},
        ink, label, nullptr, textWidth);
    if (counting) {
        const float progress = std::clamp(raid.extraction / RaidConfig::DefaultExtractTime, 0.f, 1.f);
        draw->AddRectFilled({low.x, high.y - 3.f}, {low.x + width * progress, high.y}, ink);
    }
}
}

RaidHud::RaidHud() = default;

RaidHud::~RaidHud() { Shutdown(); }

namespace { int HudContextUsers=0; }

void RaidHud::Init(GLFWwindow* window)
{
    LoadingTimer loadingTimer("HUD and Korean font atlas");
    Shutdown();
    if(HudContextUsers>0) {
        if(!itemImages.Load(AssetCatalog::UI_items_png))throw std::runtime_error("Missing inventory image atlas");
        const char* paths[]={AssetCatalog::UI_trader_weapon_png,AssetCatalog::UI_trader_medical_png,AssetCatalog::UI_trader_gear_png};
        for(int i=0;i<Trading::TraderCount;++i)if(!traderPortraits[i].Load(paths[i],false))throw std::runtime_error("Missing trader portrait");
        ++HudContextUsers;contextReady=windowReady=rendererReady=true;return;
    }
    IMGUI_CHECKVERSION();
    ImGui::CreateContext();
    contextReady = true;++HudContextUsers;
    ImGui::GetIO().IniFilename = nullptr;
    // Use the system Korean font; ImGui's built-in font has no Hangul glyphs.
    wchar_t windowsDirectory[MAX_PATH]{};
    const UINT length = GetWindowsDirectoryW(windowsDirectory, MAX_PATH);
    if (length == 0 || length >= MAX_PATH)
        throw std::runtime_error("Cannot locate Windows fonts");
    auto& io = ImGui::GetIO();
    const auto fonts = std::filesystem::path(windowsDirectory) / "Fonts";
    for (const auto* filename : { L"malgun.ttf", L"gulim.ttc" }) {
        const auto path = fonts / filename;
        if (std::filesystem::exists(path))
            io.FontDefault = io.Fonts->AddFontFromFileTTF(path.u8string().c_str(), 17.0f,
                nullptr, io.Fonts->GetGlyphRangesKorean());
        if (io.FontDefault) break;
    }
    if (!io.FontDefault)
        throw std::runtime_error("Korean UI requires Malgun Gothic or Gulim in Windows Fonts");
    if (!itemImages.Load(AssetCatalog::UI_items_png)) throw std::runtime_error("Missing inventory image atlas");
    const std::array<const char*,Trading::TraderCount> traderPortraitPaths{{
        AssetCatalog::UI_trader_weapon_png,AssetCatalog::UI_trader_medical_png,AssetCatalog::UI_trader_gear_png
    }};
    for(std::size_t i=0;i<traderPortraits.size();++i)
        // ImGui renders to the default non-sRGB framebuffer; keep portrait
        // bytes in their authored display color instead of decoding as sRGB.
        if(!traderPortraits[i].Load(traderPortraitPaths[i],false))throw std::runtime_error("Missing trader portrait asset");
    ImGui::StyleColorsDark();
    windowReady = ImGui_ImplGlfw_InitForOpenGL(window, true);
    if (!windowReady) throw std::runtime_error("HUD window initialization failed");
    rendererReady = ImGui_ImplOpenGL3_Init("#version 330");
    if (!rendererReady) throw std::runtime_error("HUD renderer initialization failed");
    // Include backend shader/font upload in loading, rather than the first draw.
    ImGui_ImplOpenGL3_NewFrame();
}

void RaidHud::PrepareInventoryPreview(const Player& player, const std::string& modelFolder)
{
    inventoryPreviewVisual=std::make_unique<CharacterVisual>();
    inventoryPreviewVisual->Init(player.characterId, player.appearance);
    inventoryPreviewCharacter=static_cast<int>(player.characterId);
}

void RaidHud::RenderRaidStatus(const Player& player, const CombatSystem& combat, const RaidStatus& raid)
{
    const auto& io = ImGui::GetIO();
    const float width = (std::min)(io.DisplaySize.x - 24.f, (std::max)(300.f, (std::min)(460.f, io.DisplaySize.x * .36f)));
    ImGui::SetNextWindowPos({io.DisplaySize.x - 12.f, 12.f}, ImGuiCond_Always, {1, 0});
    ImGui::SetNextWindowSize({width, 0}, ImGuiCond_Always);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, {0, 0});
    ImGui::PushStyleVar(ImGuiStyleVar_CellPadding, {12, 9});
    ImGui::PushStyleVar(ImGuiStyleVar_WindowRounding, 0);
    ImGui::PushStyleColor(ImGuiCol_WindowBg, IM_COL32(8, 11, 9, 225));
    ImGui::PushStyleColor(ImGuiCol_TableBorderLight, IM_COL32(106, 113, 104, 140));
    const auto flags = ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_AlwaysAutoResize |
        ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoInputs | ImGuiWindowFlags_NoFocusOnAppearing;
    ImGui::Begin("탈출구 상태##RaidStatus", nullptr, flags);
    if (ImGui::BeginTable("ExitList", 2, ImGuiTableFlags_BordersInnerH | ImGuiTableFlags_BordersInnerV)) {
        ImGui::TableSetupColumn("탈출구", ImGuiTableColumnFlags_WidthStretch);
        ImGui::TableSetupColumn("상태", ImGuiTableColumnFlags_WidthFixed, 90.f);
        const int seconds = (std::max)(0, static_cast<int>(std::ceil(raid.remaining)));
        ImGui::TableNextRow(); ImGui::TableSetColumnIndex(0);
        ImGui::TableSetBgColor(ImGuiTableBgTarget_CellBg, IM_COL32(126, 174, 0, 255));
        ImGui::TextColored({.035f, .06f, .015f, 1}, "탈출구 목록");
        ImGui::TableSetColumnIndex(1);
        ImGui::Text("%01d:%02d:%02d", seconds / 3600, seconds / 60 % 60, seconds % 60);
        ImGui::TableNextRow(); ImGui::TableSetColumnIndex(0);
        const int minutes = WorldClock::Minutes();
        ImGui::Text("현재 시각  %02d:%02d", minutes / 60, minutes % 60);
        ImGui::TableSetColumnIndex(1); ImGui::TextDisabled("게임 내");
        const auto& exits = IndustrialZone::Exits();
        for (std::size_t index = 0; index < exits.size(); ++index) {
            const bool active = static_cast<int>(index) == raid.assignedExit;
            const float elapsed=RaidConfig::RaidDuration-raid.remaining;
            const bool open=CoastalCity::ExitOpen(exits[index].name,elapsed);
            ImGui::TableNextRow(); ImGui::TableSetColumnIndex(0);
            if (active) ImGui::TableSetBgColor(ImGuiTableBgTarget_RowBg0, IM_COL32(44, 65, 20, 180));
            ImGui::TextColored(active ? ImVec4(.87f, .94f, .79f, 1) : ImVec4(.57f, .60f, .56f, 1),
                "탈출지점 %02d", static_cast<int>(index) + 1);
            ImGui::PushTextWrapPos(); ImGui::TextUnformatted(exits[index].name); ImGui::PopTextWrapPos();
            ImGui::TableSetColumnIndex(1);
            ImGui::TextColored(open ? ImVec4(.65f, .91f, .19f, 1) : ImVec4(.9f, .38f, .28f, 1),
                "%s", open ? (active&&raid.extractionState==ExtractionState::CountingDown?"탈출 중":"개방") : "폐쇄");
            const float change=CoastalCity::NextExitChange(exits[index].name,elapsed);
            if(std::isfinite(change)) {const int until=static_cast<int>(std::ceil(change-elapsed));ImGui::TextDisabled("%s %d:%02d",open?"닫힘":"열림",until/60,until%60);}
            if (active) ImGui::TextDisabled("%.0fm", raid.exitDistance);
        }
        ImGui::EndTable();
    }
    ImGui::SetCursorPosX(12); ImGui::TextDisabled("활성 탈출구만 이용할 수 있습니다.");
    ImGui::SetCursorPosX(12); ImGui::TextDisabled("위치 X %.0f / Z %.0f", player.position.x, player.position.z);
    if (const auto* survivor = combat.RescueBody()) {
        ImGui::SetCursorPosX(12);
        ImGui::TextDisabled("[테스트] 구조 대상: %s | %.1fm", combat.HasRecruitedRescue() ? "동행 중" : "구조 대기",
            glm::length(survivor->position - player.position));
        ImGui::SetCursorPosX(12);
        ImGui::TextDisabled("X %.1f / Y %.1f / Z %.1f", survivor->position.x, survivor->position.y, survivor->position.z);
    } else {
        ImGui::SetCursorPosX(12); ImGui::TextDisabled("[테스트] 구조 대상: 없음");
    }
    ImGui::Dummy({0, 6});
    ImGui::End();
    ImGui::PopStyleColor(2);
    ImGui::PopStyleVar(3);
}

void RaidHud::Render(Player& player, LootSystem& loot, CombatSystem& combat, InventoryActions& actions, bool inventoryOpen, RaidStatus& raid,
    const CollisionWorld& world, Shader& shader, Enemy* corpse, int corpseTarget, StackId* takeStack,
    bool* takeWeapon, bool* closeLoot, bool* rescuePromptOpen, bool* rescueRequested, bool firstPerson, bool* pauseMenu)
{
    if (!rendererReady) return;
    auto& inventory = player.GetInventory();
    if (!inventoryPreviewVisual || inventoryPreviewCharacter!=static_cast<int>(player.characterId)) {
        inventoryPreviewVisual=std::make_unique<CharacterVisual>();
        inventoryPreviewVisual->Init(player.characterId,player.appearance);
        inventoryPreviewCharacter=static_cast<int>(player.characterId);
    }
    Player inventoryCharacter;
    inventoryCharacter.clothingMask=player.clothingMask;
    inventoryCharacter.scale=player.scale;
    inventoryCharacter.SetLooting(corpse!=nullptr);
    CharacterPreview inventoryPreview{inventoryPreviewVisual.get(),&inventoryCharacter,&shader,{}, {}, {}, ImGui::GetIO().DisplayFramebufferScale,combat.HasWeapon()};
    inventoryPreview.camera.position={0,1.f,3.4f};
    inventoryPreview.camera.front={0,0,-1}; inventoryPreview.camera.up={0,1,0}; inventoryPreview.camera.fieldOfView=38;
    if (corpse) {
        inventoryPreview.camera.position={0,.65f,3.1f};
    }
    // Render the enemy's existing skeletal/death pose without advancing its animation twice.
    Character enemyCharacter = corpse ? corpse->body : Character{};
    enemyCharacter.position = {0,0,0};
    enemyCharacter.rotation.y = enemyPreviewRotation;
    CharacterPreview enemyPreview{corpse ? corpse->visual.get() : nullptr,&enemyCharacter,&shader,
        inventoryPreview.camera,{}, {},ImGui::GetIO().DisplayFramebufferScale,corpse && corpse->rifle,false};
    enemyPreview.camera.position = {0,2.2f,3.5f};
    enemyPreview.camera.front = glm::normalize(glm::vec3(0,.25f,0)-enemyPreview.camera.position);
    enemyPreview.camera.fieldOfView = 48;
    inventoryCharacter.rotation.y=inventoryPreviewRotation;
    ImGui_ImplOpenGL3_NewFrame();
    ImGui_ImplGlfw_NewFrame();
    ImGui::NewFrame();
    if(pauseMenu && *pauseMenu) {
        const bool wasOpen=*pauseMenu;
        RenderHideoutPauseMenu(*pauseMenu);
        if(wasOpen && !*pauseMenu) Input::SetCursorCaptured(true);
        ImGui::Render();
        ImGui_ImplOpenGL3_RenderDrawData(ImGui::GetDrawData());
        return;
    }
    if(!interactionHint.empty()) {
        ImGui::SetNextWindowPos({ImGui::GetIO().DisplaySize.x*.5f,ImGui::GetIO().DisplaySize.y*.85f},ImGuiCond_Always,{.5f,0});
        ImGui::Begin("상호작용",nullptr,ImGuiWindowFlags_NoDecoration|ImGuiWindowFlags_NoInputs|ImGuiWindowFlags_AlwaysAutoResize);
        ImGui::TextUnformatted(interactionHint.c_str());ImGui::End();
    }

    const auto& io = ImGui::GetIO();
    const ImGuiWindowFlags overlay = ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_AlwaysAutoResize |
        ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoInputs | ImGuiWindowFlags_NoFocusOnAppearing;
    if (raid.phase == RaidPhase::Active) {
        if (Input::IsFocused() && !io.WantTextInput && Input::GetKeyDown(GLFW_KEY_O))
        {
            raidStatusVisible = true;
            raidStatusUntil = ImGui::GetTime() + 5.0;
        }
        if (ImGui::GetTime() >= raidStatusUntil) raidStatusVisible = false;
        if (raidStatusVisible) RenderRaidStatus(player, combat, raid);
        DrawExtractionProgress(raid);
    } else {
        ImGui::SetNextWindowPos({io.DisplaySize.x - 16.f, 16.f}, ImGuiCond_Always, {1, 0});
        ImGui::Begin("레이드 결과", nullptr, overlay & ~ImGuiWindowFlags_NoInputs);
        ImGui::TextUnformatted(raid.phase == RaidPhase::Extracted ? "생존 및 탈출 성공" :
            raid.phase == RaidPhase::Dead ? "전사 - 장비 손실" : "실종 - MIA 처리, 장비 손실");
        ImGui::Text("회수한 물품: %d묶음 | %.2f kg", static_cast<int>(raid.recovered.Items().size()), raid.recovered.TotalWeight());
        for (const auto& stack : raid.recovered.Items())
            ImGui::Text("%s x%d", GetItemDefinition(stack.type).name, stack.quantity);
        for (int slot = 0; slot < ClothingSlotCount; ++slot) {
            const auto type = ClothingType(slot,player.appearance == PlayerAppearance::Male,raid.recoveredClothing);
            if (raid.recoveredClothing & ClothingBit(type)) ImGui::Text("착용 회수: %s", GetItemDefinition(type).name);
        }
        ImGui::TextUnformatted(raid.saveMessage.c_str());
        ImGui::BeginDisabled(!Input::IsFocused());
        if (ImGui::Button("은신처로 돌아가기")) raid.returnToHideout = true;
        ImGui::EndDisabled();
        ImGui::End();
    }

    if (raid.phase == RaidPhase::Active) {
        auto* draw = ImGui::GetForegroundDrawList();
        const float scale = 0.5f * (std::min)(0.78f, (std::max)(0.45f, io.DisplaySize.y / 900.0f));
        const ImU32 silhouette=IM_COL32(220,226,216,235);
        const float bottom=io.DisplaySize.y-24;
        DrawStanceSilhouette(draw,{18,bottom-150},player.IsCrouching(),player.IsProne(),silhouette);
        draw->AddText({93,bottom-71},silhouette,player.IsProne()?"엎드림":player.IsCrouching()?"앉음":"섬");
        auto gauge=[&](float y,float value,ImU32 color,const char* label) {
            draw->AddText({18,y-17},silhouette,label);
            draw->AddRectFilled({18,y},{178,y+7},IM_COL32(30,35,32,220),2);
            draw->AddRectFilled({18,y},{18+160*std::clamp(value/100.f,0.f,1.f),y+7},color,2);
        };
        gauge(bottom-30,player.vitals.Stamina(),IM_COL32(164,190,120,255),"스태미나");
        gauge(bottom,player.vitals.Hydration(),IM_COL32(91,165,211,255),"수분");
        if (combat.ShowFireMode()) draw->AddText({io.DisplaySize.x-175,bottom},silhouette,combat.FireModeName());
        if (!combat.Message().empty()) draw->AddText({io.DisplaySize.x*.4f,bottom-30},silhouette,combat.Message().c_str());
        float nextY = 16.0f;
        const float hudDelta = std::clamp(io.DeltaTime, 0.0f, 0.1f);
        ammoDisplaySeconds = (std::max)(0.0f, ammoDisplaySeconds - hudDelta);
        const bool reloading = combat.ReloadTime() > 0.0f;
        if (reloading && !reloadingPreviousFrame) ammoDisplaySeconds = 3.0f;
        reloadingPreviousFrame = reloading;
        if (!inventoryOpen && Input::IsFocused() && Input::GetKey(GLFW_KEY_R)) {
            reloadHoldSeconds += hudDelta;
            if (reloadHoldSeconds >= 1.0f && !reloadHoldTriggered) {
                ammoDisplaySeconds = 3.0f;
                reloadHoldTriggered = true;
            }
        } else {
            reloadHoldSeconds = 0.0f;
            reloadHoldTriggered = false;
        }
        if (actions.healingMode) {
            const ImVec2 origin(16, nextY);
            DrawBodyMannequin(player.vitals, origin, scale, draw);
            {
                ImGui::SetNextWindowPos(origin);
                ImGui::SetNextWindowSize({145 * scale + 20, 275 * scale + 20});
                ImGui::Begin("치료 부위 선택", nullptr, ImGuiWindowFlags_NoDecoration |
                    ImGuiWindowFlags_NoBackground | ImGuiWindowFlags_NoMove |
                    ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoFocusOnAppearing |
                    ImGuiWindowFlags_NoBringToFrontOnFocus);
                BodyPartButtons(player.vitals, origin, scale, "RaidHeal", Input::IsFocused(),
                    [&](BodyPart part) { actions.RequestHeal(part); });
                draw->AddText({16, origin.y + 264 * scale}, IM_COL32(238, 222, 170, 240),
                    "치료 부위 클릭");
                ImGui::End();
            }
            nextY += 310 * scale;
        }
        if (ammoDisplaySeconds > 0.0f) {
            draw->AddRectFilled({16, nextY}, {235, nextY + 30}, IM_COL32(20, 25, 28, 170), 4);
            const std::string ammunition = "잔탄 " + std::to_string(combat.Magazine()) +
                " / " + std::to_string(combat.ActiveWeapon()?MagazineCapacity(combat.ActiveWeapon()->type):30) + "   낱탄 " + std::to_string(inventory.Count(ItemType::Ammo));
            draw->AddText({23, nextY + 7}, IM_COL32(232, 227, 204, 235), ammunition.c_str());
        }
    }

    if (raid.phase == RaidPhase::Active && !inventoryOpen && !corpse)
    {
        const ImVec2 center(io.DisplaySize.x * 0.5f, io.DisplaySize.y * 0.5f);
        if (!firstPerson && combat.Aiming() && player.vitals.Alive() && Input::IsFocused()) {
            auto* draw = ImGui::GetForegroundDrawList();
            const ImU32 color = loot.Target() ? IM_COL32(255, 220, 60, 255) : IM_COL32(255, 255, 255, 220);
            draw->AddLine(ImVec2(center.x - 5, center.y), ImVec2(center.x + 5, center.y), color);
            draw->AddLine(ImVec2(center.x, center.y - 5), ImVec2(center.x, center.y + 5), color);
        }
        if (corpseTarget >= 0 && player.vitals.Alive() && Input::IsFocused()) {
            ImGui::SetNextWindowPos(ImVec2(center.x, center.y + 28), ImGuiCond_Always, ImVec2(.5f, 0));
            ImGui::Begin("시체 상호작용", nullptr, overlay);
            ImGui::TextUnformatted("[F] 파밍");
            ImGui::End();
        }
        // Target() already requires a center-screen ray hit, reach and clear line of sight.
        if (const auto* item = loot.Target(); item && player.vitals.Alive() && Input::IsFocused()) {
            ImGui::SetNextWindowPos(ImVec2(center.x, center.y + 28), ImGuiCond_Always, ImVec2(0.5f, 0));
            ImGui::Begin("상호작용", nullptr, overlay);
            ImGui::Text("[F] %s x%d", GetItemDefinition(item->stack.type).name, item->stack.quantity);
            ImGui::End();
        }
        if (!loot.Message().empty()) {
            ImGui::SetNextWindowPos(ImVec2(center.x, io.DisplaySize.y - 32), ImGuiCond_Always, ImVec2(0.5f, 1));
            ImGui::Begin("획득 결과", nullptr, overlay);
            ImGui::TextUnformatted(loot.Message().c_str());
            ImGui::End();
        }
    }
    if (raid.phase == RaidPhase::Active && (inventoryOpen || corpse))
        RenderInventoryPanel(player,loot,actions,world,corpse,inventoryPreview,enemyPreview,takeWeapon,closeLoot);
    if (rescuePromptOpen && *rescuePromptOpen) {
        ImGui::SetNextWindowPos({io.DisplaySize.x*.5f,io.DisplaySize.y*.5f},
            ImGuiCond_Always,{.5f,.5f});
        ImGui::Begin("생존자 구조",nullptr,
            ImGuiWindowFlags_AlwaysAutoResize|ImGuiWindowFlags_NoCollapse|ImGuiWindowFlags_NoSavedSettings);
        ImGui::TextUnformatted("이 여성을 은신처로 데려가시겠습니까?");
        if (ImGui::Button("데려간다",{140,40})) {
            if (rescueRequested) *rescueRequested=true;
            *rescuePromptOpen=false;
        }
        ImGui::SameLine();
        if (ImGui::Button("두고간다",{140,40})) {
            *rescuePromptOpen=false;
            Input::SetCursorCaptured(true);
        }
        ImGui::End();
    }
    ImGui::Render();
    ImGui_ImplOpenGL3_RenderDrawData(ImGui::GetDrawData());
}

void RaidHud::Shutdown()
{
    raidStatusVisible = false;
    inventoryPreviewVisual.reset();
    itemImages.Reset();
    for(auto& portrait:traderPortraits)portrait.Reset();
    pending.clear();
    if(contextReady && --HudContextUsers>0){contextReady=rendererReady=windowReady=false;return;}
    if (rendererReady) ImGui_ImplOpenGL3_Shutdown();
    if (windowReady) ImGui_ImplGlfw_Shutdown();
    if (contextReady) ImGui::DestroyContext();
    rendererReady = windowReady = contextReady = false;
}

void RaidHud::ResetAmmoIndicator()
{
    reloadHoldSeconds = 0.f;
    ammoDisplaySeconds = 0.f;
    reloadHoldTriggered = false;
    reloadingPreviousFrame = false;
}
