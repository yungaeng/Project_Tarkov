#include "../Inventory/ItemSerialization.h"
#include "Hideout.h"
#include "LegacySave25.h"
#include "../Inventory/InventoryCommands.h"
#include "../Character/Player.h"
#include <cmath>
#include "../../Core/RuntimePaths.h"
#include <algorithm>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iterator>
#include <limits>
#include <random>
#include <utility>
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <Windows.h>

namespace {
constexpr int MaxStored = 1000000;
bool BackupLegacySave(int version) {
    std::error_code error;
    const auto name="hideout.v" + std::to_string(version) + ".backup";
    auto backup=RuntimePaths::Save(name+".txt");
    // Never trust a leftover partial copy from an earlier failed migration and
    // never overwrite a user's prior backup. Allocate a fresh backup name.
    int suffix=0;
    while (std::filesystem::exists(backup,error)) {
        if (error || ++suffix>1000) return false;
        backup=RuntimePaths::Save(name+"."+std::to_string(suffix)+".txt");
    }
    if (error) return false;
    return std::filesystem::copy_file(RuntimePaths::Save("hideout.txt"), backup,
        std::filesystem::copy_options::none, error) && !error;
}
}

void Hideout::CaptureActiveProfile()
{
    if (appearance == PlayerAppearance::Male) {
        pmcProfile.inventory = loadout;
        pmcProfile.vitals = vitals;
        pmcProfile.clothingMask = clothingMask;
        pmcProfile.scale = activeScale;
    } else if (activeScav >= 0 && activeScav < static_cast<int>(scavProfiles.size())) {
        auto& profile = scavProfiles[activeScav];
        profile.inventory = loadout;
        profile.vitals = vitals;
        profile.clothingMask = clothingMask;
        profile.scale = activeScale;
    }
}

void Hideout::RestoreActiveProfile()
{
    if (appearance == PlayerAppearance::Male) {
        loadout = pmcProfile.inventory;
        vitals = pmcProfile.vitals;
        clothingMask = pmcProfile.clothingMask;
        activeScale = pmcProfile.scale;
    } else {
        const auto& profile = scavProfiles[activeScav];
        loadout = profile.inventory;
        vitals = profile.vitals;
        clothingMask = profile.clothingMask;
        activeScale = profile.scale;
    }
    loadout.ConfigureGear(clothingMask);
    scavDeployLocked = appearance == PlayerAppearance::Female && scavProfiles[activeScav].deployLocked;
    RefreshWeapons();
}

bool Hideout::AutoArrangeStash(int room, int furniture)
{
    if (!ready) return false;
    if (room == -1 && furniture == -1) storage.AutoArrange();
    else {
        if (room < 0 || room >= HideoutRoomCount || furniture < 0 || furniture >= FurnitureCount) {
            message = "정리할 보관함을 찾을 수 없습니다.";
            return false;
        }
        FurnitureStorageAt(room,static_cast<HideoutFurniture>(furniture)).AutoArrange();
    }
    MarkChanged();
    return true;
}

bool Hideout::TransferFurnitureItem(int room, HideoutFurniture furniture, StackId id, bool store, int slot)
{
    if (!ready) return false;
    if (room < 0 || room >= HideoutRoomCount ||
        static_cast<int>(furniture) < 0 || furniture >= HideoutFurniture::Count) {
        message = "가구 보관함을 찾을 수 없습니다.";
        return false;
    }
    auto& furnitureInventory = FurnitureStorageAt(room, furniture);
    auto& source = store ? loadout : furnitureInventory;
    auto& destination = store ? furnitureInventory : loadout;
    const auto* item = source.Find(id);
    if (!item || !MatchesStorageFilter(FilterFor(furniture),item->type) ||
        !source.TransferTo(id,destination,slot)) {
        message = store ? "이 가구에는 해당 종류의 아이템만 보관할 수 있습니다." : "꺼낼 아이템이 없거나 휴대 공간이 부족합니다.";
        return false;
    }
    MarkChanged();
    return true;
}

bool Hideout::ConsolidateEquipmentStorage()
{
    auto nextStorage = storage;
    for (int room=0; room<HideoutRoomCount; ++room)
        for (auto kind : {HideoutFurniture::Armory, HideoutFurniture::Wardrobe})
            for (auto item : FurnitureStorageAt(room,kind).Items()) {
                item.slot=-100;
                while (!nextStorage.TryAdd(item))
                    if (!nextStorage.SetSlotCapacity(nextStorage.SlotCapacity()+10)) return false;
            }
    storage=std::move(nextStorage);
    for (int room=0; room<HideoutRoomCount; ++room)
        for (auto kind : {HideoutFurniture::Armory, HideoutFurniture::Wardrobe}) {
            auto& retired=FurnitureStorageAt(room,kind);
            retired=Inventory{};
            retired.SetSlotCapacity(80);
        }
    return true;
}

bool Hideout::DropToFloor(const InventoryCommands::Command& command, const glm::vec3& position, const CollisionWorld& world)
{
    if (!ready || command.action!=InventoryCommands::Action::Move) return false;
    auto nextInventory=loadout;auto nextFloor=floorLoot;auto nextClothing=clothingMask;
    std::vector<ItemStack> dropped;
    if (command.item.source==2 && command.item.id>=1 && command.item.id<=ClothingSlotCount) {
        const auto type=ClothingType(static_cast<int>(command.item.id)-1,appearance==PlayerAppearance::Male,clothingMask);
        ItemStack garment{type,1};
        if (!nextInventory.DetachClothing(type,nextClothing,garment)) return false;
        dropped.push_back(std::move(garment));
    } else if (command.item.source==0) {
        const auto* item=nextInventory.Find(command.item.id);
        if (!item) return false;
        dropped.push_back(*item);
        nextInventory.Remove(item->id,item->quantity);
    } else return false;
    for (const auto& item:dropped)
        if (!nextFloor.DropNear(position,item,world)) {
            message="아이템을 내려놓을 바닥 공간이 없습니다.";
            return false;
        }
    loadout=std::move(nextInventory);floorLoot=std::move(nextFloor);clothingMask=nextClothing;MarkChanged();
    message="아이템을 바닥에 내려놓았습니다. 바라보고 F로 회수하세요.";
    return true;
}

bool Hideout::TakeFromFloor(const InventoryCommands::Command& command, Player& player, const CollisionWorld& world)
{
    if (!ready || command.item.source!=3) return false;
    auto nextFloor=floorLoot;
    auto candidate=player;
    candidate.GetInventory()=loadout;
    candidate.clothingMask=clothingMask;
    candidate.appearance=appearance;
    candidate.vitals=vitals;
    bool taken=false;
    if (command.action==InventoryCommands::Action::Move && command.destination==0)
        taken=nextFloor.TakeNearby(command.item.id,candidate,world,command.slot);
    else if (command.action==InventoryCommands::Action::Use)
        taken=nextFloor.EquipNearby(command.item.id,candidate,world);
    else if (command.action==InventoryCommands::Action::Move && command.destination==2)
        taken=nextFloor.EquipNearby(command.item.id,candidate,world,command.slot);
    if (!taken) { message="줍기/착용 불가: 거리, 휴대 공간과 장비 종류를 확인하세요."; return false; }
    loadout=candidate.GetInventory();clothingMask=candidate.clothingMask;floorLoot=std::move(nextFloor);MarkChanged();
    player.GetInventory()=loadout;
    player.clothingMask=clothingMask;
    message="바닥 아이템을 회수했습니다.";
    return true;
}

bool Hideout::Save(bool requireStashSpace)
{
    MarkChanged();
    if(deferredWrites) return true;
    if (!ready) { message = "프로필을 사용할 수 없습니다. 저장 파일을 복구한 뒤 다시 실행하세요."; return false; }
    if (activeScav<0 || activeScav>=static_cast<int>(scavProfiles.size()) ||
        !std::isfinite(activeScale.x) || !std::isfinite(activeScale.y) || !std::isfinite(activeScale.z) ||
        activeScale.x<=0 || activeScale.x>10 || activeScale.y<=0 || activeScale.y>10 || activeScale.z<=0 || activeScale.z>10) {
        message="캐릭터 선택 또는 체형 정보가 올바르지 않습니다."; return false;
    }
    if (!loadout.ConfigureGear(clothingMask)) {
        message="현재 장비와 휴대 공간 구성이 올바르지 않습니다."; return false;
    }
    RefreshWeapons();
    CaptureActiveProfile();
    if (!pmcProfile.inventory.ConfigureGear(pmcProfile.clothingMask)) {
        message="PMC 개인 장비 구성이 올바르지 않습니다."; return false;
    }
    for (auto& profile : scavProfiles)
        if (!profile.inventory.ConfigureGear(profile.clothingMask)) {
            message="SCAV 개인 장비 구성이 올바르지 않습니다."; return false;
        }
    (void)requireStashSpace;
    std::error_code error;
    std::filesystem::create_directories(RuntimePaths::SaveRoot(), error);
    if (error) { message = "저장 폴더를 만들 수 없습니다. 변경 사항이 저장되지 않았습니다."; return false; }
    std::ofstream out(RuntimePaths::Save("hideout.tmp"), std::ios::trunc);
    out << std::setprecision(std::numeric_limits<float>::max_digits10);
    out << "HIDEOUT 29\n" << static_cast<int>(appearance) << ' ' << clothingMask << ' '
        << rubles << ' ' << rescuedSurvivors << ' ' << rescuedRoomMask << ' '
        << scavDeployLocked << '\n';
    auto writeInventory = [&](const Inventory& inventory) {
        out << inventory.SlotCapacity() << ' ' << inventory.Items().size() << '\n';
        for (const auto& item : inventory.Items()) {
            out << static_cast<int>(item.type) << ' ' << item.quantity << ' ' << item.slot << ' '
                << item.rounds << ' ' << item.magazineInserted << ' ' << static_cast<int>(item.fireMode) << '\n';
            WriteItemContents(out,item);
        }
    };
    writeInventory(storage);
    writeInventory(loadout);
    for (const auto& furniture : furnitureStorage) writeInventory(furniture);
    for (float value : vitals.BodyHealth()) out << value << ' ';
    out << vitals.Hydration() << ' ' << vitals.Stamina() << '\n';
    out << floorLoot.WorldItems().size() << '\n';
    for (const auto& dropped:floorLoot.WorldItems()) {
        const auto& item=dropped.stack;
        out << static_cast<int>(item.type) << ' ' << item.quantity << ' ' << item.rounds << ' '
            << item.magazineInserted << ' ' << static_cast<int>(item.fireMode) << ' '
            << dropped.position.x << ' ' << dropped.position.y << ' ' << dropped.position.z << '\n';
        WriteItemContents(out,item);
    }
    trading.Write(out);
    out << activeScav << '\n';
    for (const auto& profile : scavProfiles)
        out << profile.unlocked << ' ' << profile.deployLocked << ' ' << profile.assignedRoom << ' '
            << static_cast<int>(profile.appearance) << ' ' << profile.clothingMask << ' '
            << profile.scale.x << ' ' << profile.scale.y << ' ' << profile.scale.z << '\n';
    // The active inventory/HP are already written above. Only inactive states
    // are appended, so the save cannot materialize a second copy of active gear.
    out << "CHARACTERS 1 " << static_cast<int>(ActiveCharacterId()) << ' '
        << activeScale.x << ' ' << activeScale.y << ' ' << activeScale.z << '\n';
    for (int id = 0; id < 4; ++id) {
        if (id == static_cast<int>(ActiveCharacterId())) continue;
        const bool pmc = id == 0;
        const auto mask = pmc ? pmcProfile.clothingMask : scavProfiles[id-1].clothingMask;
        const auto scale = pmc ? pmcProfile.scale : scavProfiles[id-1].scale;
        const auto& health = pmc ? pmcProfile.vitals : scavProfiles[id-1].vitals;
        out << id << ' ' << mask << ' ' << scale.x << ' ' << scale.y << ' ' << scale.z << '\n';
        writeInventory(pmc ? pmcProfile.inventory : scavProfiles[id-1].inventory);
        for (float value : health.BodyHealth()) out << value << ' ';
        out << health.Hydration() << ' ' << health.Stamina() << '\n';
    }
    relations.Write(out);
    story.Write(out);
    out << "END\n";
    out.flush();
    const bool written = static_cast<bool>(out);
    out.close();
    if(written && !out.fail()) {
        std::error_code backupError;
        const auto previous=RuntimePaths::Save("hideout.txt");
        if(std::filesystem::exists(previous,backupError)) {
            const auto stagedBackup=RuntimePaths::Save("hideout.backup.tmp");
            if(backupError || !std::filesystem::copy_file(previous,stagedBackup,
                std::filesystem::copy_options::overwrite_existing,backupError) ||
                !MoveFileExW(stagedBackup.c_str(),RuntimePaths::Save("hideout.v29.backup.latest.txt").c_str(),
                    MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH)) {
                message="기존 저장의 복구 백업을 만들지 못했습니다. 변경 사항은 메모리에 유지됩니다.";return false;
            }
        } else if(backupError){message="기존 저장을 확인하지 못했습니다.";return false;}
    }
    if (!written || out.fail() || !MoveFileExW(RuntimePaths::Save("hideout.tmp").c_str(), RuntimePaths::Save("hideout.txt").c_str(),
        MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) {
        message = "저장 실패. 여유 공간과 파일 권한을 확인하고 종료 전에 다시 시도하세요.";
        return false;
    }
    message = "은신처를 저장했습니다.";
    recoveryPendingSave = false;
    dirty = false;
    return true;
}

static bool StoreGarment(Inventory& storage, ItemType type)
{
    while (!storage.TryAdd({type,1}))
        if (!storage.SetSlotCapacity(storage.SlotCapacity()+10)) return false;
    return true;
}

bool Hideout::Flush()
{
    if(!dirty)return true;
    const bool previous=deferredWrites;
    deferredWrites=false;
    const bool saved=Save();
    deferredWrites=previous;
    return saved;
}

bool Hideout::StartNewGame()
{
    // Explicit recovery-screen choice. Preserve every existing profile first.
    std::error_code error;
    const auto path=RuntimePaths::Save("hideout.txt");
    if(std::filesystem::exists(path,error)) {
        bool preserved=false;
        for(unsigned i=0;i<10000;++i) {
            const auto backup=RuntimePaths::Save("hideout.newgame."+std::to_string(i)+".backup.txt");
            if(std::filesystem::exists(backup,error)){if(error)break;continue;}
            preserved=std::filesystem::copy_file(path,backup,std::filesystem::copy_options::none,error);
            break;
        }
        if(!preserved){message="기존 저장 파일을 보존할 수 없어 새 게임을 취소했습니다.";return false;}
    } else if(error){message="저장 파일을 확인할 수 없습니다.";return false;}
    Hideout next;
    next.loadout.ConfigureGear(next.clothingMask);
    next.storage.SetSlotCapacity(80);
    for(auto& inv:next.furnitureStorage)inv.SetSlotCapacity(80);
    for(int type=0;type<11;++type)if(next.stash[type]) {
        auto& inv=type==static_cast<int>(ItemType::Water)?next.furnitureStorage[0]:next.storage;
        if(!inv.TryAdd({static_cast<ItemType>(type),next.stash[type]})){message="새 프로필 물자를 배치하지 못했습니다.";return false;}
    }
    if(!next.loadout.TryAdd({ItemType::Rifle,1,0,30,true,-1})||!SeedStarterSupplies(next)) {
        message="새 프로필을 준비하지 못했습니다.";return false;
    }
    next.ready=true;
    if(!next.Save()){message=next.message;return false;}
    *this=std::move(next);return true;
}

void Hideout::AdvanceStoryDay()
{
    relations.NextDay();
    for(int person=0;person<static_cast<int>(scavProfiles.size());++person) {
        const int room=scavProfiles[person].assignedRoom;
        if(room>0 && room<HideoutRoomCount)
            story.rooms[room].visitor=scavProfiles[person].unlocked && !story.rooms[room].locked &&
                relations.Affinity(person)>=3 && (relations.day+person)%3==0;
    }
    MarkChanged();
}

bool Hideout::SeedStarterSupplies(Hideout& hideout)
{
    for (int room=0;room<InitialRoomCount;++room)
        if (!SeedRoomSupplies(hideout,room)) return false;
    return true;
}

bool Hideout::SeedRoomSupplies(Hideout& hideout, int room)
{
    if (room<0 || room>=HideoutRoomCount) return false;
    auto& fridge=hideout.FurnitureStorageAt(room,HideoutFurniture::Refrigerator);
    auto& armory=hideout.FurnitureStorageAt(room,HideoutFurniture::Armory);
    auto& wardrobe=hideout.FurnitureStorageAt(room,HideoutFurniture::Wardrobe);
    auto& medical=hideout.FurnitureStorageAt(room,HideoutFurniture::MedicalTable);
    if (!fridge.TryAdd({ItemType::Water,4}) ||
        !armory.TryAdd({ItemType::Rifle,1,0,30,true,-100}) ||
        !armory.TryAdd({ItemType::Pistol,1,0,15,true,-100}) ||
        !armory.TryAdd({ItemType::Magazine,2,0,30,false,-100}) ||
        !armory.TryAdd({ItemType::PistolMagazine,2,0,15,false,-100}) ||
        !armory.TryAdd({ItemType::Ammo,60}) ||
        !fridge.TryAdd({ItemType::Food,4}) ||
        !medical.TryAdd({ItemType::Bandage,5}))
        return false;
    for (auto type : {ItemType::Shirt,ItemType::Trousers,ItemType::UnderShirt,
        ItemType::Underpants,ItemType::Trunks,ItemType::Vest,ItemType::Helmet,
        ItemType::Backpack,ItemType::Boots})
        if (!wardrobe.TryAdd({type,1})) return false;
    return true;
}
bool Hideout::ChangeAppearance(PlayerAppearance next, int releasedSurvivorRoom)
{
    if (!ready || recoveryPendingSave) return false;
    if (releasedSurvivorRoom >= 0 &&
        (releasedSurvivorRoom < InitialRoomCount ||
         !HasRescuedSurvivor(releasedSurvivorRoom))) {
        message = "해당 방에 내보낼 구조 인원이 없습니다.";
        return false;
    }
    auto updated = *this;
    updated.CaptureActiveProfile();
    if (next == PlayerAppearance::Female && !updated.scavProfiles[updated.activeScav].unlocked) {
        message = "먼저 레이드에서 SCAV를 구조하세요.";
        return false;
    }
    updated.appearance = next;
    if (releasedSurvivorRoom >= 0) {
        updated.rescuedRoomMask &= ~(1u << (releasedSurvivorRoom-InitialRoomCount));
        --updated.rescuedSurvivors;
        for (auto& profile : updated.scavProfiles) {
            if (profile.assignedRoom != releasedSurvivorRoom) continue;
            const int person=static_cast<int>(&profile-updated.scavProfiles.data());
            updated.trading.ResetOwnerQuests(person);
            updated.relations.people[person]={};
            updated.story.rooms[releasedSurvivorRoom]={};
            const char* names[]={"seoyun_","jia_","narin_"};
            for(auto it=updated.relations.flags.begin();it!=updated.relations.flags.end();)
                if(it->rfind(names[person],0)==0)it=updated.relations.flags.erase(it);else ++it;
            for (auto item : profile.inventory.Items()) {
                item.slot = -100;
                while (!updated.storage.TryAdd(item))
                    if (!updated.storage.SetSlotCapacity(updated.storage.SlotCapacity()+10)) return false;
            }
            for (int slot=0; slot<ClothingSlotCount; ++slot)
                if ((profile.clothingMask & (1u<<slot)) &&
                    !StoreGarment(updated.storage,ClothingType(slot,profile.appearance==PlayerAppearance::Male,profile.clothingMask))) return false;
            profile.inventory = Inventory{};
            profile.clothingMask = 0;
            profile.unlocked = false;
            profile.assignedRoom = -1;
        }
        if (updated.appearance == PlayerAppearance::Female && !updated.scavProfiles[updated.activeScav].unlocked)
            updated.appearance = PlayerAppearance::Male;
    }
    updated.RestoreActiveProfile();
    if (!updated.Save()) { message=updated.message; return false; }
    *this=std::move(updated);
    return true;
}

std::vector<std::string> Hideout::RecoveryBackups() const
{
    std::vector<std::pair<std::filesystem::file_time_type,std::string>> files;
    std::error_code error;
    const auto root=RuntimePaths::SaveRoot();
    if(!std::filesystem::is_directory(root,error) || error) return {};
    for(std::filesystem::directory_iterator it(root,error),end; !error && it!=end; it.increment(error)) {
        if(!it->is_regular_file(error) || error) continue;
        const auto name=it->path().filename().string();
        if(name.rfind("hideout.",0)!=0 ||
            name.find(".backup") == std::string::npos ||
            it->path().extension()!=".txt") continue;
        const auto modified=it->last_write_time(error);
        if(error) { error.clear(); continue; }
        files.emplace_back(modified,name);
    }
    std::sort(files.begin(),files.end(),[](const auto& a,const auto& b) {
        return a.first>b.first;
    });
    std::vector<std::string> names;
    names.reserve(files.size());
    for(auto& file:files) names.push_back(std::move(file.second));
    return names;
}

bool Hideout::RestoreBackup(std::size_t index)
{
    const auto backups=RecoveryBackups();
    if(index>=backups.size()) {
        message="복구할 백업을 찾을 수 없습니다.";
        return false;
    }
    std::error_code error;
    const auto canonical=RuntimePaths::Save("hideout.txt");
    const auto backup=RuntimePaths::Save(backups[index]);
    std::filesystem::path preserved;
    if(std::filesystem::exists(canonical,error)) {
        if(error) {
            message="현재 저장 파일을 보호할 수 없습니다.";
            return false;
        }
        for(unsigned suffix=0;suffix<1000;++suffix) {
            const auto candidate=RuntimePaths::Save("hideout.corrupt."+std::to_string(suffix)+".txt");
            if(std::filesystem::exists(candidate,error)) {
                if(error) break;
                continue;
            }
            if(std::filesystem::copy_file(canonical,candidate,
                std::filesystem::copy_options::none,error)) {
                preserved=candidate;
                break;
            }
            if(error) break;
        }
        if(preserved.empty()) {
            message="손상된 저장 파일의 보존 복사본을 만들지 못했습니다.";
            return false;
        }
    } else if(error) {
        message="현재 저장 파일을 확인할 수 없습니다.";
        return false;
    }
    std::filesystem::path staged;
    for(unsigned suffix=0;suffix<1000;++suffix) {
        const auto candidate=RuntimePaths::Save("hideout.restore."+std::to_string(suffix)+".tmp");
        if(std::filesystem::exists(candidate,error)) {
            if(error) break;
            continue;
        }
        if(std::filesystem::copy_file(backup,candidate,
            std::filesystem::copy_options::none,error)) {
            staged=candidate;
            break;
        }
        if(error) break;
    }
    if(staged.empty()) {
        message="선택한 백업을 복원 준비 위치로 복사하지 못했습니다.";
        return false;
    }
    if(!MoveFileExW(staged.c_str(),canonical.c_str(),
        MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH)) {
        std::filesystem::remove(staged,error);
        message="선택한 백업을 저장 파일로 교체하지 못했습니다.";
        return false;
    }
    Load();
    if(!ready) {
        if(!preserved.empty())
            message="백업을 불러오지 못했습니다. 원본 손상 파일은 "+
                preserved.filename().string()+"에 보존했습니다.";
        return false;
    }
    return true;
}

void Hideout::Load()
{
    ready=false;
    message="저장 파일을 읽거나 변환하지 못했습니다. 원본은 보존했습니다.";
    std::error_code error;
    const bool exists = std::filesystem::exists(RuntimePaths::Save("hideout.txt"), error);
    if (error) { message = "은신처 저장 폴더를 읽을 수 없습니다."; return; }
    if (!exists) {
        loadout.SetSlotCapacity(InventorySlotsForGear(clothingMask));
        storage.SetSlotCapacity(80);
        for (auto& furniture : furnitureStorage) furniture.SetSlotCapacity(80);
        for (int type=0; type<11; ++type) if (stash[type]) {
            if (static_cast<ItemType>(type)==ItemType::Water) furnitureStorage[0].TryAdd({ItemType::Water,stash[type]});
            else storage.TryAdd({static_cast<ItemType>(type),stash[type]});
        }
        loadout.TryAdd({ItemType::Rifle,1,0,30,true,-1});
        loadout.TryAdd({ItemType::Magazine,1,0,30,false,12});
        loadout.TryAdd({ItemType::Magazine,1,0,0,false,13});
        ready = true;
        if (!SeedStarterSupplies(*this)) {
            ready = false;
            message = "은신처 기본 물자를 보관함에 배치하지 못했습니다.";
            return;
        }
        Save();
        return;
    }
    // Binary mode keeps seek positions exact for either LF or CRLF profiles.
    // Formatted extraction still treats both line endings as whitespace.
    std::ifstream file(RuntimePaths::Save("hideout.txt"),std::ios::binary);
    std::string header;
    int savedVersion=0;
    file >> header >> savedVersion;
    const int sourceVersion=savedVersion;
    if (header=="HIDEOUT" && savedVersion>29) {
        message="현재 게임에서 지원하지 않는 저장 버전입니다. 원본을 보존했습니다.";
        return;
    }
    std::istringstream normalized;
    std::istream* source=&file;
    bool legacyEquipmentFormat=header=="HIDEOUT" && savedVersion==25;
    if(header=="HIDEOUT" && savedVersion==24) {
        const auto position=file.tellg();
        const std::string payload{std::istreambuf_iterator<char>(file),{}};
        file.clear();file.seekg(position);
        // Both historical branches used 24. Distinguish their explicit section
        // markers instead of guessing from item counts or discarding records.
        legacyEquipmentFormat=payload.find("TRADING 2")!=std::string::npos &&
            payload.find("CHARACTERS")==std::string::npos;
    }
    if (legacyEquipmentFormat) {
        std::string converted,error;
        if (!LegacySave25::Normalize(file,converted,error)) {
            message="이전 저장 호환 처리 실패: "+error;
            return;
        }
        normalized.str(converted);
        source=&normalized;
        savedVersion=27;
    }
    std::istream& in=*source;
    if (header=="HIDEOUT" && (savedVersion>=10 && savedVersion<=29)) {
        Hideout next;
        int appearanceId = 0;
        bool valid = savedVersion < 12 || ((in >> appearanceId) && appearanceId >= 0 && appearanceId <= static_cast<int>(PlayerAppearance::Male));
        // Retired appearance ID 1 uses the default character and its compatible equipment. 
        next.appearance = appearanceId == static_cast<int>(PlayerAppearance::Male) ? PlayerAppearance::Male : PlayerAppearance::Female;
        if (savedVersion>=24) valid=valid &&
            (appearanceId==static_cast<int>(PlayerAppearance::Male) || appearanceId==static_cast<int>(PlayerAppearance::Female));
        valid=valid && static_cast<bool>(in >> next.clothingMask) && !(next.clothingMask & ~AllClothingMask);
        if (savedVersion>=14)
            valid=valid && static_cast<bool>(in >> next.rubles) && next.rubles>=0;
        if (savedVersion>=18)
            valid=valid && static_cast<bool>(in >> next.rescuedSurvivors) &&
                next.rescuedSurvivors>=0 && next.rescuedSurvivors<=MaxRescuedSurvivors;
        if (savedVersion>=19) {
            valid=valid && static_cast<bool>(in >> next.rescuedRoomMask) &&
                (next.rescuedRoomMask & ~((1u<<MaxRescuedSurvivors)-1u))==0;
            int occupied=0;
            for (int room=0;room<MaxRescuedSurvivors;++room)
                occupied+=(next.rescuedRoomMask>>room)&1u;
            valid=valid && occupied==next.rescuedSurvivors;
        } else {
            if (next.rescuedSurvivors>=0 && next.rescuedSurvivors<=MaxRescuedSurvivors)
                next.rescuedRoomMask=(1u<<next.rescuedSurvivors)-1u;
        }
        if (savedVersion>=21) {
            int locked=0;
            valid=valid && static_cast<bool>(in >> locked) && (locked==0 || locked==1);
            next.scavDeployLocked=locked!=0;
        }
        auto readInventory=[&](Inventory& inventory,bool isStorage,std::uint32_t gearMask=AllClothingMask+1u) {
            if (gearMask == AllClothingMask+1u) gearMask = next.clothingMask;
            int capacity=0,count=0;
            if (!(in >> capacity >> count) || count<0 || count>1000000) return false;
            if (isStorage) { if (capacity<80 || !inventory.SetSlotCapacity(capacity)) return false; }
            else if (capacity<0 || capacity>1000000 || !inventory.ConfigureGear(gearMask)) return false;
            for (int i=0;i<count;++i) {
                int type=-1,inserted=0,mode=0;
                ItemStack item{ItemType::Bandage,0};
                if (!(in >> type >> item.quantity >> item.slot >> item.rounds >> inserted >> mode) ||
                    type<0 || (savedVersion<17 && type>=static_cast<int>(ItemType::Food)) ||
                    mode<0 || mode>2 || inserted<0 || inserted>1) return false;
                if(type>=ItemTypeCount) {
                    if(item.quantity<1 || (savedVersion>=27 && !SkipItemContents(in)))return false;
                    continue;
                }
                item.type=static_cast<ItemType>(type); item.magazineInserted=inserted!=0; item.fireMode=static_cast<FireMode>(mode);
                if (item.quantity<1 || item.quantity>GetItemDefinition(item.type).maxStack ||
                    item.rounds<0 || item.rounds>MagazineCapacity(item.type) ||
                    (!IsWeapon(item.type) && item.magazineInserted) ||
                    (!IsWeapon(item.type) && !IsMagazine(item.type) && item.rounds) ||
                    (IsWeapon(item.type) && !item.magazineInserted && item.rounds) ||
                    item.slot == -100) return false;
                if (savedVersion>=27 && !ReadItemContents(in,item)) return false;
                if (savedVersion>=11) {
                    if (inventory.Covering(item.slot) || !inventory.TryAdd(item)) {
                        if (capacity==InventorySlotsForGear(gearMask) || isStorage) return false;
                        item.slot=-100;
                        if(!inventory.TryAdd(item)) {
                            while(!next.storage.TryAdd(item))
                                if(!next.storage.SetSlotCapacity(next.storage.SlotCapacity()+10))return false;
                        }
                    }
                } else {
                    if (inventory.TryAdd(item)) continue;
                    item.slot=-100;
                    if (inventory.TryAdd(item)) continue;
                    auto& overflow=next.storage;
                    while (!overflow.TryAdd(item)) {
                        if (!overflow.SetSlotCapacity(overflow.SlotCapacity()+10)) return false;
                    }
                }
            }
            return true;
        };
        valid=valid && readInventory(next.storage,true) && readInventory(next.loadout,false);
        if (savedVersion >= 16) {
            const int savedFurnitureCount=savedVersion>=18
                ? static_cast<int>(furnitureStorage.size()) : InitialRoomCount*FurnitureCount;
            for (int i=0; valid && i<savedFurnitureCount; ++i) {
                auto& furniture=next.furnitureStorage[i];
                valid=readInventory(furniture,true);
                const auto kind=static_cast<HideoutFurniture>(i%FurnitureCount);
                for (const auto& item : furniture.Items())
                    valid=valid && MatchesStorageFilter(FilterFor(kind),item.type);
            }
            for (int i=savedFurnitureCount;valid && i<static_cast<int>(furnitureStorage.size());++i)
                valid=static_cast<bool>(next.furnitureStorage[i].SetSlotCapacity(80));
        } else {
            for (auto& furniture : next.furnitureStorage)
                valid=valid && static_cast<bool>(furniture.SetSlotCapacity(80));
        }
        if (savedVersion == 15) {
            int capacity=0,count=0;
            valid=valid && static_cast<bool>(in >> capacity >> count) && capacity==BaseInventorySlots &&
                count>=0 && count<=BaseInventorySlots &&
                static_cast<bool>(next.furnitureStorage[0].SetSlotCapacity(80));
            for (int i=0; valid && i<count; ++i) {
                int type=-1,inserted=0,mode=0;
                ItemStack item{ItemType::Bandage,0};
                valid=static_cast<bool>(in >> type >> item.quantity >> item.slot >> item.rounds >> inserted >> mode) &&
                    type==static_cast<int>(ItemType::Water) && inserted==0 && mode>=0 && mode<=2 &&
                    item.quantity>0 && item.quantity<=GetItemDefinition(ItemType::Water).maxStack &&
                    item.rounds==0 && item.slot>=0 && item.slot<BaseInventorySlots;
                if (valid) {
                    item.type=ItemType::Water;
                    item.magazineInserted=false;
                    item.fireMode=static_cast<FireMode>(mode);
                    valid=!next.furnitureStorage[0].Covering(item.slot) && next.furnitureStorage[0].TryAdd(item);
                }
            }
        } else if (savedVersion < 16) {
            for (auto& furniture : next.furnitureStorage)
                valid=valid && static_cast<bool>(furniture.SetSlotCapacity(80));
        }
        std::array<float,BodyPartCount> body{};
        float hydration=0,stamina=0;
        for (auto& value:body) valid=static_cast<bool>(in >> value) && valid;
        valid=static_cast<bool>(in >> hydration >> stamina) && valid;
        if (valid && savedVersion>=20) {
            int count=0;
            valid=static_cast<bool>(in >> count) && count>=0 && count<=1000000;
            for (int i=0;valid && i<count;++i) {
                int type=-1,inserted=0,mode=0;
                ItemStack item{ItemType::Bandage,0};
                glm::vec3 position{};
                valid=static_cast<bool>(in >> type >> item.quantity >> item.rounds >> inserted >> mode
                    >> position.x >> position.y >> position.z) && type>=0 &&
                    inserted>=0 && inserted<=1 && mode>=0 && mode<=2 &&
                    std::isfinite(position.x) && std::isfinite(position.y) && std::isfinite(position.z);
                if (!valid) break;
                if(type>=ItemTypeCount) {valid=item.quantity>0 && (savedVersion<27 || SkipItemContents(in));continue;}
                item.type=static_cast<ItemType>(type);
                item.magazineInserted=inserted!=0;
                item.fireMode=static_cast<FireMode>(mode);
                Inventory check;
                check.SetSlotCapacity(80);
                if (savedVersion>=27) valid=ReadItemContents(in,item);
                valid=valid && item.quantity>0 && item.quantity<=GetItemDefinition(item.type).maxStack && check.TryAdd(item);
                if (valid) next.floorLoot.Spawn(position,item);
            }
        }
        if (valid && savedVersion>=22) {
            valid=next.trading.Read(in);
            int selected=0;
            valid=valid && static_cast<bool>(in >> selected) && selected>=0 && selected<3;
            next.activeScav=valid ? selected : 0;
            for (auto& profile:next.scavProfiles) {
                int unlocked=0,locked=0;
                valid=valid && static_cast<bool>(in >> unlocked >> locked >> profile.assignedRoom) &&
                    (unlocked==0||unlocked==1) && (locked==0||locked==1) && profile.assignedRoom>=-1 && profile.assignedRoom<HideoutRoomCount;
                profile.unlocked=unlocked!=0;profile.deployLocked=locked!=0;
                if(savedVersion>=23) {
                    int model=0;
                    valid=valid&&static_cast<bool>(in>>model>>profile.clothingMask>>profile.scale.x>>profile.scale.y>>profile.scale.z)&&
                        (model==static_cast<int>(PlayerAppearance::Female)||model==static_cast<int>(PlayerAppearance::Male))&&
                        !(profile.clothingMask&~AllClothingMask)&&
                        std::isfinite(profile.scale.x)&&std::isfinite(profile.scale.y)&&std::isfinite(profile.scale.z)&&
                        profile.scale.x>0&&profile.scale.x<=10&&profile.scale.y>0&&profile.scale.y<=10&&profile.scale.z>0&&profile.scale.z<=10;
                    profile.appearance=model==static_cast<int>(PlayerAppearance::Male)?PlayerAppearance::Male:PlayerAppearance::Female;
                }
            }
            next.scavDeployLocked=next.scavProfiles[next.activeScav].deployLocked;
        } else {
            next.trading.InitializeDefaults();
            for (int i=0;i<(std::min)(next.rescuedSurvivors,3);++i) {
                next.scavProfiles[i].unlocked=true;
                next.scavProfiles[i].assignedRoom=i<MaxRescuedSurvivors ? InitialRoomCount+i : -1;
            }
            if(next.appearance==PlayerAppearance::Female) {
                next.scavProfiles[0].unlocked=true;
                next.scavProfiles[0].deployLocked=next.scavDeployLocked;
            }
        }
        if(savedVersion<23) {
            // Older saves did not retain rescue looks. Their spawned rescue was
            // the female character with no clothing; keep the initial resident
            // (profile 0) separate from those rescued profiles.
            for(std::size_t i=1;i<next.scavProfiles.size();++i) {
                if(!next.scavProfiles[i].unlocked) continue;
                next.scavProfiles[i].appearance=PlayerAppearance::Female;
                next.scavProfiles[i].clothingMask=0;
                next.scavProfiles[i].scale=glm::vec3(1.f);
            }
        }
        if (savedVersion < 24) {
            next.scavProfiles[0].unlocked=true;
            next.scavProfiles[0].assignedRoom=1;
        }
        if (valid && savedVersion >= 24) {
            std::string section;
            int sectionVersion=0,activeId=-1;
            valid=static_cast<bool>(in >> section >> sectionVersion >> activeId
                >> next.activeScale.x >> next.activeScale.y >> next.activeScale.z) &&
                section=="CHARACTERS" && sectionVersion==1 && IsCharacterId(activeId) &&
                activeId==static_cast<int>(next.ActiveCharacterId());
            const auto validScale=[](const glm::vec3& value) {
                return std::isfinite(value.x)&&std::isfinite(value.y)&&std::isfinite(value.z)&&
                    value.x>0&&value.x<=10&&value.y>0&&value.y<=10&&value.z>0&&value.z<=10;
            };
            valid=valid && validScale(next.activeScale);
            for (int id=0;valid && id<4;++id) {
                if (id==activeId) continue;
                const bool pmc=id==0;
                auto& mask=pmc?next.pmcProfile.clothingMask:next.scavProfiles[id-1].clothingMask;
                auto& scale=pmc?next.pmcProfile.scale:next.scavProfiles[id-1].scale;
                auto& inventory=pmc?next.pmcProfile.inventory:next.scavProfiles[id-1].inventory;
                auto& health=pmc?next.pmcProfile.vitals:next.scavProfiles[id-1].vitals;
                int storedId=-1;
                valid=static_cast<bool>(in >> storedId >> mask >> scale.x >> scale.y >> scale.z) &&
                    storedId==id && !(mask & ~AllClothingMask) && validScale(scale) &&
                    readInventory(inventory,false,mask);
                std::array<float,BodyPartCount> personalBody{};
                float water=0,energy=0;
                for (float& value:personalBody) valid=static_cast<bool>(in >> value) && valid;
                valid=static_cast<bool>(in >> water >> energy) && valid;
                valid=valid && health.Restore(personalBody,water,energy);
            }
            bool rooms[HideoutRoomCount]{};
            rooms[0]=true;
            for (const auto& profile:next.scavProfiles) {
                if (!profile.unlocked) { valid=valid && profile.assignedRoom==-1; continue; }
                if (profile.assignedRoom<1 || profile.assignedRoom>=HideoutRoomCount) { valid=false; continue; }
                valid=valid && !rooms[profile.assignedRoom] &&
                    (profile.assignedRoom<InitialRoomCount || next.HasRescuedSurvivor(profile.assignedRoom));
                rooms[profile.assignedRoom]=true;
            }
            valid=valid && (next.appearance==PlayerAppearance::Male || next.scavProfiles[next.activeScav].unlocked);
        }
        if (valid && savedVersion >= 28) valid = next.relations.Read(in);
        if (valid && savedVersion >= 29) valid = next.story.Read(in);
        std::string end,extra;
        valid=valid && next.vitals.Restore(body,hydration,stamina) && static_cast<bool>(in >> end) && end=="END";
        if (in >> extra) valid=false;
        if (!valid) { ready=false; message="저장 파일이 손상되었습니다. 원본을 보존했습니다."; return; }
        next.ready=true; next.RefreshWeapons(); next.message="은신처를 불러왔습니다.";
        if (savedVersion < 24 && next.appearance == PlayerAppearance::Female)
            next.activeScale=next.scavProfiles[next.activeScav].scale;
        next.CaptureActiveProfile();
        if (savedVersion<13) {
            if (!StoreGarment(next.storage,ItemType::Trunks)) {message="구형 의류를 옮길 공간이 없습니다.";return;}
            if (next.appearance==PlayerAppearance::Male && (next.clothingMask & ClothingBit(ItemType::UnderShirt))) {
                if (!StoreGarment(next.storage,ItemType::UnderShirt)) {message="구형 상의를 옮길 공간이 없습니다.";return;}
                next.clothingMask &= ~ClothingBit(ItemType::UnderShirt);
            }
        }
        if (savedVersion<15) {
            const auto priorStorage=next.storage.Items();
            for (auto item : priorStorage) {
                if (item.type==ItemType::Water) item.slot=-100;
                if (item.type==ItemType::Water && next.furnitureStorage[0].TryAdd(item))
                    next.storage.Remove(item.id,item.quantity);
            }
        }
        if (savedVersion < 17 && !SeedStarterSupplies(next)) {
            ready=false;
            message="은신처 기본 물자를 보관함에 배치하지 못했습니다. 저장 파일은 보존했습니다.";
            return;
        }
        if (savedVersion < 20 && !next.ConsolidateEquipmentStorage()) {
            ready=false;
            message="구형 가구 보관함의 아이템을 옮길 공간을 확보하지 못했습니다. 저장 파일은 보존했습니다.";
            return;
        }
        file.close();
        if (sourceVersion < 29 && !BackupLegacySave(sourceVersion)) {
            message="기존 프로필 백업을 만들 수 없습니다. 원본 저장은 보존했습니다.";
            return;
        }
        if (sourceVersion < 29 && !next.Save()) {
            message=next.message;
            return;
        }
        *this=std::move(next); return;
    }
    in.clear(); in.seekg(0);
    Hideout next;
    next.stash.fill(0);
    std::string tag, end;
    int version = 0, equipped = 0, count = 0;
    bool valid = static_cast<bool>(in >> tag >> version >> next.rifles >> equipped >> next.magazine);
    valid = valid && tag == "HIDEOUT" && (version >= 1 && version <= 9) && next.rifles >= 0 && next.rifles <= MaxStored &&
        (equipped == 0 || equipped == 1) && next.magazine >= 0 && next.magazine <= 30 && (equipped || next.magazine == 0);
    const int stockCount = version == 1 ? 3 : version < 4 ? 7 : version < 5 ? 9 : version < 9 ? 10 : 11;
    for (int i = 0; i < stockCount; ++i) {
        auto& stock = next.stash[i];
        valid = static_cast<bool>(in >> stock) && valid;
        valid = valid && stock >= 0 && stock <= MaxStored;
    }
    if (version >= 8) {
        int placementCount = 0;
        valid = static_cast<bool>(in >> placementCount) && valid;
        valid = valid && placementCount >= 0 && placementCount <= StashColumns * StashRows;
        for (int i = 0; valid && i < placementCount; ++i) {
            StashPlacement placement{};
            valid = static_cast<bool>(in >> placement.type >> placement.x >> placement.y) &&
                placement.type >= 0 && placement.type <= stockCount;
            if (valid) {
                if (placement.type == stockCount) placement.type = ItemTypeCount; // Old rifle sentinel.
                if (placement.x < 0 || placement.x >= StashColumns || placement.y < 0 || placement.y >= StashRows) valid = false;
            }
        }
    }
    if (version >= 2) {
        int clothing = -1;
        valid = static_cast<bool>(in >> clothing) && valid;
        const int allowedMask = version < 4 ? 15 : version < 5 ? 63 : version < 9 ? 127 : static_cast<int>(AllClothingMask);
        valid = valid && clothing >= 0 && clothing <= allowedMask;
        if (valid) next.clothingMask = static_cast<std::uint32_t>(clothing);
    }
    if (version == 2) {
        // v2 footwear is now permanently worn; its IDs must not become underwear.
        next.clothingMask = (next.clothingMask & 3u) | 12u;
    }
    if (version < 4) next.clothingMask &= 15u;
    if (version < 5) {
        next.clothingMask &= (1u << 6) - 1;
    }
    if (valid) next.loadout.SetSlotCapacity(InventorySlotsForGear(next.clothingMask));
    valid = static_cast<bool>(in >> count) && valid;
    valid = valid && count >= 0 && count <= next.loadout.SlotCapacity();
    for (int i = 0; valid && i < count; ++i) {
        int type = -1, quantity = 0;
        valid = static_cast<bool>(in >> type >> quantity) && type >= 0 && type < stockCount && quantity > 0;
        if (valid) {
            valid = quantity <= (type == static_cast<int>(ItemType::Ammo) ? 60 : GetItemDefinition(static_cast<ItemType>(type)).maxStack);
            if (valid && !(version == 2 && type >= 5))
                if (!next.loadout.TryAdd({static_cast<ItemType>(type), quantity})) {
                    if (next.stash[type] > MaxStored - quantity) valid=false;
                    else next.stash[type] += quantity;
                }
        }
    }
    if (version >= 7) {
        std::array<float, BodyPartCount> body{};
        float hydration = 0, stamina = 0;
        for (auto& value : body) valid = static_cast<bool>(in >> value) && valid;
        valid = static_cast<bool>(in >> hydration >> stamina) && valid;
        if (valid) valid = next.vitals.Restore(body, hydration, stamina);
    }
    valid = static_cast<bool>(in >> end) && end == "END" && valid;
    std::string extra;
    if (in >> extra) valid = false;
    if (!valid) { ready = false; message = "은신처 저장 파일이 손상되었습니다. 원본은 보존했으며, 플레이 전에 복구해야 합니다."; return; }
    next.rifle = equipped != 0;
    if(next.appearance==PlayerAppearance::Female)next.scavProfiles[0].unlocked=true;
    // Preserve legacy overflow stock instead of silently discarding it.
    next.storage.SetSlotCapacity(80);
    for (auto& furniture : next.furnitureStorage) furniture.SetSlotCapacity(80);
    auto preserve=[&](ItemStack item) {
        while (!next.storage.TryAdd(item))
            if (!next.storage.SetSlotCapacity(next.storage.SlotCapacity()+10)) return false;
        return true;
    };
    for (int type=0;type<11;++type) if (next.stash[type] && !preserve({static_cast<ItemType>(type),next.stash[type]})) {
        ready=false; message="기존 창고를 재배치할 수 없습니다. 원본을 보존했습니다."; return;
    }
    const auto priorStorage=next.storage.Items();
    for (auto item : priorStorage) {
        if (item.type==ItemType::Water) item.slot=-100;
        if (item.type==ItemType::Water && next.furnitureStorage[0].TryAdd(item))
            next.storage.Remove(item.id,item.quantity);
    }
    if (!preserve({ItemType::Trunks,1})) return;
    if (next.rifles && !preserve({ItemType::Rifle,next.rifles})) {
        ready=false; message="기존 총기를 재배치할 수 없습니다. 원본을 보존했습니다."; return;
    }
    if (next.rifle) next.loadout.TryAdd({ItemType::Rifle, 1, 0, next.magazine, true, -1});
    next.ready = true;
    next.message = version < 9 ? "저장 데이터를 새 형식으로 변환했습니다." : "은신처를 불러왔습니다.";
    if (!SeedStarterSupplies(next)) {
        ready=false; message="은신처 기본 물자를 보관함에 배치하지 못했습니다. 저장 파일은 보존했습니다."; return;
    }
    file.close();
    if (!BackupLegacySave(version) || !next.Save()) {
        message="기존 프로필을 백업·이관하지 못했습니다. 원본 저장은 보존했습니다.";
        return;
    }
    *this = std::move(next);
}

void Hideout::RefreshWeapons()
{
    rifle = loadout.At(-1) || loadout.At(-2);
    const auto* weapon = loadout.At(-1) ? loadout.At(-1) : loadout.At(-2);
    magazine = weapon ? weapon->rounds : 0;
}

bool Hideout::DrinkWater(StackId id, bool fromStash)
{
    if (!ready) return false;
    Inventory* source = &loadout;
    if (fromStash) {
        if (id) {
            bool found=false;
            for (int room=0; room<HideoutRoomCount; ++room) {
                auto& fridge=FurnitureStorageAt(room,HideoutFurniture::Refrigerator);
                if (fridge.Find(id)) { source=&fridge; found=true; break; }
            }
            if (!found && storage.Find(id)) source=&storage;
        }
        else {
            for (int room=0; room<HideoutRoomCount; ++room) {
                auto& fridge=FurnitureStorageAt(room,HideoutFurniture::Refrigerator);
                if (fridge.Count(ItemType::Water)) { source=&fridge; break; }
            }
            if (source == &loadout && storage.Count(ItemType::Water)) source = &storage;
        }
    }
    if (!id) for (const auto& entry : source->Items()) if (entry.type == ItemType::Water) { id = entry.id; break; }
    const auto* item = source->Find(id);
    if (!item || item->type != ItemType::Water || !vitals.Drink()) { message = "물이 없거나 수분이 가득 찼습니다."; return false; }
    source->Remove(id, 1);
    MarkChanged();
    return true;
}

bool Hideout::HealBodyPart(BodyPart part, bool fromStash)
{
    if (!ready) return false;
    Inventory* source = &loadout;
    if (fromStash) {
        for (int room=0; room<HideoutRoomCount; ++room) {
            auto& medical=FurnitureStorageAt(room,HideoutFurniture::MedicalTable);
            if (medical.Count(ItemType::Bandage)) { source=&medical; break; }
        }
        if (source == &loadout && storage.Count(ItemType::Bandage)) source=&storage;
    }
    if (!source->Count(ItemType::Bandage) || !vitals.Heal(part)) { message = "붕대가 없거나 치료할 필요가 없습니다."; return false; }
    source->Take(ItemType::Bandage, 1);
    MarkChanged();
    return true;
}

bool Hideout::Depart(Hideout* protectedSnapshot)
{
    if (!ready || recoveryPendingSave) return false;
    const bool isScav = appearance == PlayerAppearance::Female;
    if (isScav && (scavDeployLocked || !scavProfiles[activeScav].unlocked || scavProfiles[activeScav].deployLocked)) {
        if (!scavProfiles[activeScav].unlocked) message = "아직 해금하지 않은 SCAV입니다.";
        else
        message = "이 SCAV는 대기 중입니다. PMC로 한 번 출격해야 다시 출격할 수 있습니다.";
        return false;
    }
    // Stage the complete departure before touching either the live profile or disk.
    Hideout departing = *this;
    if (isScav) {
        for (auto item : loadout.Items()) {
            item.id = 0;
            item.slot = -100;
            if (!departing.storage.TryAdd(item)) {
                message = "SCAV 출격 취소: 개인 장비를 보관할 창고 공간이 부족합니다. 창고를 정리하세요.";
                return false;
            }
        }
        // Worn clothes are represented by bits, not loadout stacks.
        for (int slot = 0; slot < ClothingSlotCount; ++slot) {
            if (!(clothingMask & (1u << slot))) continue;
            if (!departing.storage.TryAdd({ClothingType(slot,appearance==PlayerAppearance::Male,clothingMask), 1})) {
                message = "SCAV 출격 취소: 착용 의류를 보관할 창고 공간이 부족합니다. 창고를 정리하세요.";
                return false;
            }
        }
        departing.loadout = Inventory{};
        departing.clothingMask = ClothingBit(ItemType::Shirt) | ClothingBit(ItemType::Trousers)
            | ClothingBit(ItemType::UnderShirt) | ClothingBit(ItemType::Underpants)
            | ClothingBit(ItemType::Boots) | ClothingBit(ItemType::Vest);
        static std::mt19937 random(std::random_device{}());
        const int kit = std::uniform_int_distribution<int>(0, 2)(random);
        if (kit == 1) departing.clothingMask |= ClothingBit(ItemType::Helmet);
        if (kit == 2) departing.clothingMask |= ClothingBit(ItemType::Backpack);
        const int rounds = std::uniform_int_distribution<int>(10, 30)(random);
        if (!departing.loadout.ConfigureGear(departing.clothingMask) ||
            !departing.loadout.TryAdd({ItemType::Rifle, 1, 0, rounds, true, -1}) ||
            !departing.loadout.TryAdd({ItemType::Magazine, 1, 0, 30, false, 12}) ||
            !departing.loadout.TryAdd({ItemType::Bandage, kit + 1}) ||
            !departing.loadout.TryAdd({ItemType::Water, 1})) {
            message = "SCAV 지급 장비를 구성하지 못해 출격을 취소했습니다.";
            return false;
        }
        departing.RefreshWeapons();
        departing.scavDeployLocked = true;
        departing.scavProfiles[departing.activeScav].deployLocked = true;
    } else {
        // PMC departure resets the SCAV cooldown immediately, independent of
        // how that PMC raid ends.
        departing.scavDeployLocked = false;
        for (auto& profile : departing.scavProfiles) profile.deployLocked = false;
    }
    // Persist only safe stash contents. Raid gear is recovered on extraction;
    // closing the game during a raid must not duplicate the issued kit.
    if(!isScav) departing.trading.OnQuestDeparture(departing);
    Hideout away = departing;
    away.loadout = Inventory{};
    away.rifle = false;
    away.magazine = 0;
    away.clothingMask = 0;
    if(protectedSnapshot) {
        away.deferredWrites=false;
        *protectedSnapshot=std::move(away);
    } else if (!away.Save()) { message = away.message; return false; }
    *this = std::move(departing);
    return true;
}
bool Hideout::Recover(const Inventory& items, bool weapon, int rounds, std::uint32_t clothing,
    bool rescuedSurvivor, const Character* rescuedBody, PlayerAppearance rescuedAppearance,
    int rescuedProfile, const Inventory* rescuedInventory)
{
    (void)weapon; (void)rounds;
    if (recoveryPendingSave) {
        message="이미 반영한 정산이 저장 대기 중입니다. 결과 화면에서 저장을 다시 시도하세요.";
        return false;
    }
    if (!ready || (clothing & ~AllClothingMask)) {
        message="정산할 프로필 또는 장비 정보가 올바르지 않습니다."; return false;
    }
    if(rescuedSurvivor && ((rescuedAppearance!=PlayerAppearance::Female&&rescuedAppearance!=PlayerAppearance::Male)||
        (rescuedBody && ((rescuedBody->clothingMask&~AllClothingMask)||
            !std::isfinite(rescuedBody->scale.x)||!std::isfinite(rescuedBody->scale.y)||!std::isfinite(rescuedBody->scale.z)||
            rescuedBody->scale.x<=0||rescuedBody->scale.x>10||rescuedBody->scale.y<=0||rescuedBody->scale.y>10||
            rescuedBody->scale.z<=0||rescuedBody->scale.z>10)))) {
        message="구조 대상의 외형 정보를 저장할 수 없습니다.";
        return false;
    }
    auto updated=*this;
    updated.loadout=items;
    updated.clothingMask=clothing;
    if (!updated.loadout.ConfigureGear(clothing)) {
        message="회수한 장비를 휴대 공간에 배치할 수 없습니다."; return false;
    }
    if (rescuedSurvivor) {
        if (rescuedProfile < 0) {
            for (int i=0;i<static_cast<int>(updated.scavProfiles.size());++i)
                if (!updated.scavProfiles[i].unlocked) { rescuedProfile=i; break; }
        }
        if (rescuedProfile<0 || rescuedProfile>=static_cast<int>(updated.scavProfiles.size()) ||
            updated.scavProfiles[rescuedProfile].unlocked) {
            message="이미 합류했거나 유효하지 않은 구조 대상입니다."; return false;
        }
        int room=1;
        for (;room<HideoutRoomCount;++room) {
            bool occupied=false;
            for (const auto& profile:updated.scavProfiles)
                occupied |= profile.unlocked && profile.assignedRoom==room;
            if (!occupied) break;
        }
        if (room==HideoutRoomCount) { message="구조 인원이 사용할 빈 방이 없습니다."; return false; }
        auto& profile=updated.scavProfiles[rescuedProfile];
        profile.appearance=rescuedAppearance;
        profile.clothingMask=rescuedBody?rescuedBody->clothingMask:0;
        profile.scale=rescuedBody?rescuedBody->scale:glm::vec3(1.f);
        profile.inventory=rescuedInventory?*rescuedInventory:Inventory{};
        if (!profile.inventory.ConfigureGear(profile.clothingMask)) {
            message="구조 대상의 장비 구성이 올바르지 않습니다."; return false;
        }
        profile.vitals=PlayerVitals{};
        profile.unlocked=true;
        profile.assignedRoom=room;
        if (room>=InitialRoomCount && !updated.HasRescuedSurvivor(room)) {
            if (!SeedRoomSupplies(updated,room)) {
                message="새 방의 기본 물자를 배치하지 못했습니다."; return false;
            }
            updated.rescuedRoomMask|=1u<<(room-InitialRoomCount);
            ++updated.rescuedSurvivors; // Extra rooms, not total recruited profiles.
        }
    }
    if(updated.ActiveCharacterId()==CharacterId::KoreanSurvivor)
        updated.trading.CompleteRaidQuests(updated);
    // Apply once, then retry only the file write on the result screen.
    updated.recoveryPendingSave=true;
    const bool saved=updated.Save();
    *this=std::move(updated);
    return saved;
}

bool Hideout::SelectScav(int index)
{
    if (!ready || recoveryPendingSave || index<0 || index>=static_cast<int>(scavProfiles.size()) || !scavProfiles[index].unlocked) {
        message="선택할 수 없는 SCAV입니다.";
        return false;
    }
    auto updated=*this;
    updated.CaptureActiveProfile();
    updated.activeScav=index;
    updated.appearance=PlayerAppearance::Female;
    updated.RestoreActiveProfile();
    if (!updated.Save()) { message=updated.message; return false; }
    *this=std::move(updated);
    return true;
}
