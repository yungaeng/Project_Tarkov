#include "RaidInventoryCommands.h"
#include "InventoryActions.h"
#include "../Character/Player.h"
#include "../Combat/LootSystem.h"
#include "../Combat/CombatSystem.h"
#include <utility>
namespace InventoryCommands {
void ApplyRaid(Command command, Player& player, LootSystem& loot, const CollisionWorld& world, InventoryActions& actions, Enemy* corpse) {
    auto& inventory=player.GetInventory();
            bool ok=false;
            if (command.item.source==2 && command.action==Action::Move && command.destination==3 &&
                command.item.id>=1 && command.item.id<=ClothingSlotCount) {
                auto nextInventory=inventory;
                auto nextClothing=player.clothingMask;
                auto nextLoot=loot;
                const auto type=ClothingType(static_cast<int>(command.item.id)-1,player.appearance==PlayerAppearance::Male,player.clothingMask);
                ItemStack removed{type,1};
                ok=nextInventory.DetachClothing(type,nextClothing,removed);
                if (ok) ok=nextLoot.DropNear(player.position,removed,world);
                if (ok) {
                    inventory=std::move(nextInventory);
                    player.clothingMask=nextClothing;
                    loot=std::move(nextLoot);
                    loot.Notify("장비와 내용물을 바닥에 내려놓았습니다.");
                }
            } else if (command.item.source==3 && command.action==InventoryCommands::Action::Move && command.destination==0)
                ok=loot.TakeNearby(command.item.id,player,world,command.slot);
            else if (command.item.source==3 && command.action==InventoryCommands::Action::Use)
                ok=loot.EquipNearby(command.item.id,player,world);
            else if (command.item.source==3 && command.action==InventoryCommands::Action::Move && command.destination==2)
                ok=loot.EquipNearby(command.item.id,player,world,command.slot);
            else if (command.item.source==4 && command.destination==0 && corpse && corpse->rifle) {
                ItemStack weapon{ItemType::Rifle,1,0,30,true,command.slot};
                ok=command.slot==-100?inventory.Pickup(weapon):inventory.TryAdd(weapon);
                if (ok) corpse->rifle=false;
            } else if (!corpse && command.item.source==0 && command.action==InventoryCommands::Action::Move && (command.destination==1 || command.destination==3)) {
                actions.selected=command.item.id; actions.Request(InventoryAction::DropAll); ok=true;
            } else if (command.action==InventoryCommands::Action::Use && command.item.source==0 && inventory.Find(command.item.id) && inventory.Find(command.item.id)->type==ItemType::Bandage) {
                actions.selected=command.item.id; actions.Request(InventoryAction::Use); ok=true;
            } else if (command.item.source==5 && corpse && (command.destination==0 || command.destination==2)) {
                const auto* worn=corpse->wornEquipment.Find(command.item.id);
                if (worn) {
                    auto remaining=corpse->body.clothingMask;
                    auto pockets=corpse->inventory;
                    auto equipment=corpse->wornEquipment;
                    ItemStack packed{worn->type,1};
                    const bool detached=pockets.DetachClothing(worn->type,remaining,packed);
                    if (detached) equipment.Edit(worn->id)->contents=std::move(packed.contents);
                    command.item.source=1;
                    if (detached && InventoryCommands::Execute(command,inventory,&equipment,
                            player.clothingMask,player.vitals,player.appearance==PlayerAppearance::Male)) {
                        corpse->inventory=std::move(pockets);
                        corpse->wornEquipment=std::move(equipment);
                        corpse->body.clothingMask=remaining;
                        ok=true;
                    }
                }
            } else {
                ok=InventoryCommands::Execute(command,inventory,corpse?&corpse->inventory:nullptr,player.clothingMask,player.vitals,player.appearance == PlayerAppearance::Male);
            }
            if (!ok) loot.Notify("이동/사용 불가: 공간, 장비 종류 또는 탄약을 확인하세요.");
}
}
