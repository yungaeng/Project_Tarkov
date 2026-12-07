#pragma once
#include "../Inventory/Inventory.h"
#include "../Inventory/InventoryCommands.h"
#include "../Character/PlayerVitals.h"
#include <imgui.h>
#include <string>
#include <algorithm>
#include <utility>

namespace InventoryUi {
inline float PanelOpacity = 1.f;
inline bool ContainerWindowsEnabled = false;
using InventoryCommands::Action;
using InventoryCommands::Command;
using InventoryCommands::Drag;
inline void Picture(ImDrawList* draw, ImTextureID texture, ItemType type, ImVec2 p, ImVec2 size, float opacity = 1.f)
{
    if (type == ItemType::Food) {
        const auto color=IM_COL32(173,146,91,static_cast<int>(255*opacity));
        draw->AddRectFilled({p.x+size.x*.3f,p.y+size.y*.18f},
            {p.x+size.x*.7f,p.y+size.y*.84f},color,3.f);
        draw->AddRectFilled({p.x+size.x*.29f,p.y+size.y*.15f},
            {p.x+size.x*.71f,p.y+size.y*.24f},IM_COL32(198,190,159,static_cast<int>(255*opacity)),2.f);
        draw->AddText({p.x+size.x*.35f,p.y+size.y*.43f},
            IM_COL32(30,33,29,static_cast<int>(255*opacity)),"식량");
        return;
    }

    if (type == ItemType::Hotpants) {
        ImVec2 points[]={{p.x+size.x*.18f,p.y+size.y*.18f},{p.x+size.x*.82f,p.y+size.y*.18f},
            {p.x+size.x*.88f,p.y+size.y*.72f},{p.x+size.x*.54f,p.y+size.y*.72f},
            {p.x+size.x*.5f,p.y+size.y*.48f},{p.x+size.x*.46f,p.y+size.y*.72f},{p.x+size.x*.12f,p.y+size.y*.72f}};
        // Two simple leg panels avoid an out-of-range atlas cell for the new ID.
        draw->AddRectFilled({p.x+size.x*.18f,p.y+size.y*.18f},{p.x+size.x*.82f,p.y+size.y*.43f},IM_COL32(79,91,62,int(255*opacity)),2.f);
        draw->AddQuadFilled(points[0],{p.x+size.x*.5f,p.y+size.y*.18f},points[4],points[6],IM_COL32(79,91,62,int(255*opacity)));
        draw->AddQuadFilled({p.x+size.x*.5f,p.y+size.y*.18f},points[1],points[2],points[4],IM_COL32(79,91,62,int(255*opacity)));
        for (int i=0;i<6;++i) {
            const float x=.25f+(i%3)*.18f,y=.3f+(i/3)*.16f;
            draw->AddRectFilled({p.x+size.x*x,p.y+size.y*y},{p.x+size.x*(x+.09f),p.y+size.y*(y+.06f)},
                i%2?IM_COL32(174,173,132,int(255*opacity)):IM_COL32(48,61,47,int(255*opacity)));
        }
        draw->AddLine({p.x+size.x*.18f,p.y+size.y*.24f},{p.x+size.x*.82f,p.y+size.y*.24f},IM_COL32(106,108,114,int(255*opacity)),1.f);
        return;
    }
    const int cell = static_cast<int>(type);
    const ImVec2 uv0((cell % 4) * .25f, (cell / 4) * .25f);
    const ImVec2 uv1(uv0.x + .25f, uv0.y + .25f);
    draw->AddImage(texture, p, {p.x + size.x, p.y + size.y}, uv0, uv1, IM_COL32(255,255,255,static_cast<int>(255*opacity)));
}
inline void Target(Command& command, int destination, int slot)
{
    if (ImGui::BeginDragDropTarget()) {
        if (const auto* payload = ImGui::AcceptDragDropPayload("INVENTORY_OBJECT"))
            if (payload->DataSize == sizeof(Drag)) command = {Action::Move, *static_cast<const Drag*>(payload->Data), destination, slot};
        ImGui::EndDragDropTarget();
    }
}
inline void Cell(const ItemStack* item, int source, int slot, ImTextureID texture, Command& command,
    ImVec2 size, float opacity = 1.f, bool showPrice = false, bool male = false,
    StorageFilter transferFilter = StorageFilter::None, int storageSource = -1, int backpackDestination = 3)
{
    opacity *= PanelOpacity;
    ImGui::PushID(source); ImGui::PushID(slot);
    const auto p = ImGui::GetCursorScreenPos();
    ImGui::InvisibleButton("slot", size);
    const bool hovered = ImGui::IsItemHovered();
    auto* draw = ImGui::GetWindowDrawList();
    draw->AddRectFilled(p, {p.x+size.x,p.y+size.y}, IM_COL32(25,29,28,static_cast<int>(150*opacity)));
    if (item) {
        const float side = (std::min)(size.x, size.y);
        Picture(draw, texture, item->type, {p.x+(size.x-side)*.5f,p.y}, {side,side},opacity);
        if (ImGui::BeginDragDropSource()) {
            Drag payload{source,item->id};
            ImGui::SetDragDropPayload("INVENTORY_OBJECT", &payload, sizeof(payload));
            ImGui::TextUnformatted(GetItemDefinition(item->type).name);
            ImGui::EndDragDropSource();
        }
        if (hovered) {
            const auto& definition = GetItemDefinition(item->type);
            if (showPrice)
                ImGui::SetTooltip("%s\n수량 %d | 잔탄 %d/%d%s\n개당 기준가 %d RUB | 묶음 기준가 %lld RUB\n실제 거래 가격은 상점에서 확인",
                    definition.name, item->quantity, item->rounds, MagazineCapacity(item->type),
                    IsWeapon(item->type) && !item->magazineInserted ? " | 탄창 없음" : "",
                    definition.price, static_cast<long long>(definition.price) * item->quantity);
            else
                ImGui::SetTooltip("%s\n수량 %d | 잔탄 %d/%d%s", definition.name,
                    item->quantity, item->rounds, MagazineCapacity(item->type),
                    IsWeapon(item->type) && !item->magazineInserted ? " | 탄창 없음" : "");
        }
        const bool openable=ContainerWindowsEnabled && IsContainer(item->type) &&
            (source==0 || source==1 || source>=10) && source!=100;
        if (openable && ImGui::IsItemClicked(ImGuiMouseButton_Right))
            command={Action::OpenContainer,{source,item->id}};
        if (!openable && ImGui::BeginPopupContextItem("actions")) {
            if (source == 1 && showPrice) {
                if (IsClothing(item->type) && CanWear(item->type,male) &&
                    ImGui::MenuItem("착용하기"))
                    command = {Action::Use,{source,item->id}};
            }
            if (source == 2 && ImGui::MenuItem(IsContainer(item->type)
                    ? (backpackDestination == 1 ? "해제 → 창고 (내용물 포함)" : "해제 → 바닥 (내용물 포함)")
                    : "해제 → 휴대품"))
                command = {Action::Move,{source,item->id},IsContainer(item->type) ? backpackDestination : 0,-100};
            if (source != 2 && (item->type == ItemType::Water || item->type == ItemType::Food ||
                IsClothing(item->type)) && !(source == 1 && showPrice) &&
                (storageSource < 0 || source == 0 || item->type == ItemType::Water || item->type == ItemType::Food ||
                (source == storageSource && transferFilter == StorageFilter::Clothing)) &&
                ImGui::MenuItem(IsClothing(item->type) ? "착용" : "사용"))
                command = {Action::Use,{source,item->id}};
            if (item->type == ItemType::Bandage && ImGui::BeginMenu("치료 부위")) {
                for (int part=0; part<BodyPartCount; ++part)
                    if (ImGui::MenuItem(BodyPartNames[part])) command={Action::Heal,{source,item->id},0,part};
                ImGui::EndMenu();
            }
            if (IsMagazine(item->type)) {
                if (ImGui::MenuItem("1발만 채우기")) command = {Action::FillOne,{source,item->id}};
                if (ImGui::MenuItem("전부 채우기")) command = {Action::FillAll,{source,item->id}};
                if (ImGui::MenuItem("전부 빼내기")) command = {Action::Unload,{source,item->id}};
            }
            if (IsWeapon(item->type) && item->magazineInserted && ImGui::MenuItem("탄창 분리"))
                command={Action::Eject,{source,item->id}};
            if ((source == 0 || (source == 1 && showPrice) || source >= 10) &&
                item->quantity > 1 && GetItemDefinition(item->type).maxStack > 1 &&
                ImGui::MenuItem("분할 (절반)"))
                command = {Action::Split,{source,item->id},0,-100,item->quantity/2};
            if (storageSource >= 0) {
                if (source == 0 && MatchesStorageFilter(transferFilter,item->type) &&
                    ImGui::MenuItem("가구 보관함에 보관"))
                    command = {Action::Move,{source,item->id},storageSource};
                if (source == storageSource && ImGui::MenuItem("휴대품으로 꺼내기"))
                    command = {Action::Move,{source,item->id},0};
            } else {
                if (source == 0 && ImGui::MenuItem("바닥 / 창고로 이동"))
                    command = {Action::Move,{source,item->id},1,-100};
                if ((source == 1 || source == 3 || source == 5) && ImGui::MenuItem(source == 3 ? "줍기" : "휴대품으로 이동"))
                    command = {Action::Move,{source,item->id},0,-100};
            }
            ImGui::EndPopup();
        }
        std::string amount = IsMagazine(item->type) || IsWeapon(item->type) ?
            (IsWeapon(item->type) && !item->magazineInserted ? "—" : std::to_string(item->rounds)+"/"+std::to_string(MagazineCapacity(item->type))) : std::to_string(item->quantity);
        draw->AddRectFilled({p.x,p.y+size.y-19},{p.x+size.x,p.y+size.y},IM_COL32(10,12,12,static_cast<int>(150*opacity)));
        draw->AddText({p.x+3,p.y+size.y-18},IM_COL32(235,233,211,255),amount.c_str());
    }
    draw->AddRect(p,{p.x+size.x,p.y+size.y},hovered?IM_COL32(214,195,127,255):IM_COL32(91,102,93,255));
    Target(command, source, slot);
    ImGui::PopID(); ImGui::PopID();
}
// Draw one card over the whole footprint, and keep covered tiles out of hit testing.
inline void GridAt(const Inventory& inventory,int source,int first,int count,int columns,
    ImTextureID texture,Command& command,ImVec2 origin,float cell,float gap=4.f,const char* search="",
    bool showPrices=false,bool male=false,StorageFilter transferFilter=StorageFilter::None,
    int storageSource=-1,StorageFilter displayFilter=StorageFilter::None)
{
    for (int i=0;i<count;++i) {
        if (inventory.Covering(first+i)) continue;
        ImGui::SetCursorScreenPos({origin.x+(i%columns)*(cell+gap),origin.y+(i/columns)*(cell+gap)});
        Cell(nullptr,source,first+i,texture,command,{cell,cell},1.f,false,false,transferFilter,storageSource);
    }
    for (const auto& item:inventory.Items()) {
        if (displayFilter != StorageFilter::None && !MatchesStorageFilter(displayFilter,item.type)) continue;
        if (item.slot<first || item.slot>=first+count) continue;
        const int local=item.slot-first;
        const auto footprint=ItemFootprint(item.type);
        ImGui::SetCursorScreenPos({origin.x+(local%columns)*(cell+gap),origin.y+(local/columns)*(cell+gap)});
        const bool match=!search[0] || std::string(GetItemDefinition(item.type).name).find(search)!=std::string::npos;
        Cell(&item,source,item.slot,texture,command,
            {footprint.width*cell+(footprint.width-1)*gap,footprint.height*cell+(footprint.height-1)*gap},
            match?1.f:.2f,showPrices,male,transferFilter,storageSource);
    }
    ImGui::SetCursorScreenPos(origin);
    ImGui::Dummy({columns*(cell+gap),((count+columns-1)/columns)*(cell+gap)});
}
inline void Grid(const char* title,const Inventory& inventory,int source,int first,int count,int columns,ImTextureID texture,Command& command)
{
    ImGui::PushID(title);
    ImGui::TextUnformatted(title);
    const float cell=(std::max)(26.f,(ImGui::GetContentRegionAvail().x-(columns-1)*4.f)/columns);
    GridAt(inventory,source,first,count,columns,texture,command,ImGui::GetCursorScreenPos(),cell);
    ImGui::PopID();
}
inline void Equipment(const Inventory& inventory, std::uint32_t clothing, ImTextureID texture, Command& command)
{
    ImGui::TextUnformatted("캐릭터 장비 슬롯");
    for (int slot=-1; slot>=-3; --slot) {
        ImGui::Text("%s [%d]",slot==-3?"부무기":"주무기",-slot);
        Cell(inventory.At(slot),0,slot,texture,command,{ImGui::GetContentRegionAvail().x,68},.38f);
    }
    for (int i=0; i<ClothingSlotCount; ++i) {
        const auto type=ClothingType(i,false,clothing);
        ImGui::TextUnformatted(GetItemDefinition(type).name);
        ItemStack worn{type,1,static_cast<StackId>(i+1)};
        Cell((clothing & ClothingBit(type)) ? &worn : nullptr,2,i,texture,command,{ImGui::GetContentRegionAvail().x,58},.38f);
    }
}
inline void Carried(const Inventory& inventory, std::uint32_t clothing, ImTextureID texture, Command& command)
{
    ImGui::Text("휴대품 %d/%d | %.2f kg",inventory.StorageUsed(),inventory.SlotCapacity(),inventory.TotalWeight());
    Grid("주머니",inventory,0,0,12,6,texture,command);
    if (clothing & ClothingBit(ItemType::Vest)) Grid("조끼 · 재장전용 탄창",inventory,0,12,6,3,texture,command);
    else ImGui::TextDisabled("조끼 미착용");
    if (clothing & ClothingBit(ItemType::Backpack)) Grid("배낭",inventory,0,18,12,4,texture,command);
    else ImGui::TextDisabled("배낭 미착용");
}
}
