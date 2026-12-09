#include "../../Project_Tarkov/src/Game/Hideout/Hideout.h"
#include "../../Project_Tarkov/src/Game/Inventory/InventoryCommands.h"
#include "../../Project_Tarkov/src/Game/World/IndustrialZone.h"
#include "../../Project_Tarkov/src/Core/RuntimePaths.h"
#include "../../Project_Tarkov/src/Graphics/Renderer.h"
#include <cassert>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>

// Persistence tests never render or seed a raid.
const std::array<glm::vec3,5>& IndustrialZone::Buildings() {std::abort();}
void Renderer::Draw(Shader&,Mesh&,Camera&,glm::mat4,float,float,const glm::vec3&,bool,unsigned int,int,float,bool) {std::abort();}

static std::string Read(const std::filesystem::path& path) {
    std::ifstream in(path,std::ios::binary);return {std::istreambuf_iterator<char>(in),{}};
}
static void Write(const std::string& text) {
    std::ofstream out(RuntimePaths::Save("hideout.txt"),std::ios::binary|std::ios::trunc);out<<text;assert(out.good());
}
static void Report(const Hideout& h) {
    std::cout<<"ready="<<h.ready<<" rubles="<<h.rubles<<" rescued="<<h.rescuedSurvivors
        <<" rooms="<<h.rescuedRoomMask<<" active="<<static_cast<int>(h.ActiveCharacterId())<<'\n';
    std::cout<<"active_health:";
    for(float value:h.vitals.BodyHealth())std::cout<<' '<<value;
    std::cout<<" hydration="<<h.vitals.Hydration()<<" stamina="<<h.vitals.Stamina()<<'\n';
    for(int i=0;i<3;++i)std::cout<<"SCAV "<<i<<" unlocked="<<h.scavProfiles[i].unlocked
        <<" room="<<h.scavProfiles[i].assignedRoom<<" mask="<<h.scavProfiles[i].clothingMask
        <<" personal_items="<<h.scavProfiles[i].inventory.Items().size()<<'\n';
    for(const auto& q:h.trading.QuestProgresses())std::cout<<"quest "<<q.questId<<' '<<static_cast<int>(q.status)<<' '<<q.count<<'\n';
    for(int type=0;type<ItemTypeCount;++type) {
        const auto item=static_cast<ItemType>(type);int owned=h.storage.Count(item)+h.loadout.Count(item);
        for(const auto& f:h.furnitureStorage)owned+=f.Count(item);
        if(h.ActiveCharacterId()!=CharacterId::KoreanSurvivor)owned+=h.pmcProfile.inventory.Count(item);
        for(int i=0;i<3;++i)if(static_cast<int>(h.ActiveCharacterId())!=i+1)owned+=h.scavProfiles[i].inventory.Count(item);
        if(owned)std::cout<<"owned type="<<type<<" quantity="<<owned<<'\n';
    }
    std::cout<<"message="<<h.message<<'\n';
}
static std::string LegacyFixture() {
    std::ostringstream out;
    out<<"HIDEOUT 25\n2 0 543210 2 3 0\n80 1\n17 1 0 0 0 0\n0\n12 0\n";
    for(int i=0;i<16;++i)out<<"80 0\n";
    out<<"100 60 0 20 0 11 0 80 95\n0\nTRADING 2\n";
    for(int i=0;i<3;++i)out<<"4\n800 0\n";
    Trading::TradingSystem trading;
    out<<trading.QuestDefs().size()<<'\n';
    for(const auto& q:trading.QuestDefs())out<<q.id<<" 3 "<<q.required<<'\n';
    out<<"1\n1 0 1 0 4 1 1 1\n1 1 2 0 191 1 1 1\n1 0 3 0 270 1 1 1\n";
    out<<"0\n12 0\n4\n12 0\n191\n18 4\n11 1 -1 7 1 0\n0\n12 1 12 30 0 0\n0\n1 2 1 0 0 0\n0\n2 20 2 0 0 0\n0\n270\n12 0\nEND\n";
    return out.str();
}
int main(int argc,char** argv) {
    assert(std::getenv("TARKOV_SAVE_ROOT"));
    std::filesystem::create_directories(RuntimePaths::SaveRoot());
    if(argc>1 && std::string(argv[1])=="--load-existing") {
        assert(std::filesystem::is_regular_file(RuntimePaths::Save("hideout.txt")));
        Hideout h;h.Load();Report(h);return h.ready?0:1;
    }
    // The self-test rewrites only an explicitly isolated workspace test profile.
    assert(RuntimePaths::SaveRoot().generic_string().find("/.build/")!=std::string::npos);
    const auto original=LegacyFixture();Write(original);
    Hideout h;h.Load();assert(h.ready);
    assert(h.rubles==543210 && h.rescuedSurvivors==2 && h.rescuedRoomMask==3);
    assert(h.storage.Count(ItemType::Hotpants)==1 && h.loadout.Items().empty());
    assert(h.scavProfiles[1].inventory.Count(ItemType::Rifle)==1 && h.scavProfiles[1].inventory.Count(ItemType::Ammo)==20);
    assert(h.scavProfiles[1].inventory.Items().front().rounds==7);
    assert(h.scavProfiles[2].clothingMask==270 && h.scavProfiles[0].assignedRoom==1);
    assert(h.vitals.BodyHealth()[1]==60 && h.vitals.BodyHealth()[2]==0 && h.vitals.Hydration()==80);
    assert(h.trading.FindProgress(101)->status==Trading::QuestStatus::Completed);
    assert(Read(RuntimePaths::Save("hideout.v25.backup.txt"))==original);
    auto canonical=Read(RuntimePaths::Save("hideout.txt"));assert(canonical.rfind("HIDEOUT 28",0)==0);
    Hideout second;second.Load();assert(second.ready && second.Save());
    assert(Read(RuntimePaths::Save("hideout.txt"))==canonical);
    // A failed atomic migration must retain the old file, never a fresh profile.
    Write(original);std::filesystem::create_directory(RuntimePaths::Save("hideout.tmp"));
    Hideout failed;failed.Load();assert(!failed.ready && Read(RuntimePaths::Save("hideout.txt"))==original);
    assert(std::filesystem::remove(RuntimePaths::Save("hideout.tmp")));
    auto truncated=original.substr(0,original.size()-5);Write(truncated);
    Hideout invalid;invalid.Load();assert(!invalid.ready && Read(RuntimePaths::Save("hideout.txt"))==truncated);
    auto future=original;future.replace(0,10,"HIDEOUT 99");Write(future);
    Hideout unknown;unknown.Load();assert(!unknown.ready && Read(RuntimePaths::Save("hideout.txt"))==future);
    const auto recoveryBackups=unknown.RecoveryBackups();
    assert(!recoveryBackups.empty());
    assert(unknown.RestoreBackup(0) && unknown.ready);
    assert(Read(RuntimePaths::Save("hideout.txt")).rfind("HIDEOUT 28",0)==0);
    assert(Read(RuntimePaths::Save("hideout.corrupt.0.txt"))==future);
    // Current flat saves have no child-count fields, including trader stock.
    std::ostringstream flat;
    flat<<"HIDEOUT 26\n2 0 543210 2 3 0\n80 1\n17 1 0 0 0 0\n12 0\n";
    for(int i=0;i<16;++i)flat<<"80 0\n";
    flat<<"100 60 0 20 0 11 0 80 95\n0\nTRADING 1\n";
    for(int i=0;i<3;++i)flat<<"4\n800 0\n";
    Trading::TradingSystem defaults;
    flat<<defaults.QuestDefs().size()<<'\n';
    for(const auto& q:defaults.QuestDefs())flat<<q.id<<" 3 "<<q.required<<'\n';
    flat<<"1\n1 0 1 0 4 1 1 1\n1 1 2 0 191 1 1 1\n1 0 3 0 270 1 1 1\nCHARACTERS 1 0 1 1 1\n";
    for(int i=1;i<4;++i)flat<<i<<" 0 1 1 1\n12 0\n100 100 100 100 100 100 100 100 100\n";
    flat<<"END\n";
    for(int version:{24,26}) {
        auto previousSave=flat.str();previousSave.replace(0,10,"HIDEOUT "+std::to_string(version));Write(previousSave);
        Hideout previous;previous.Load();assert(previous.ready && previous.rubles==543210);
        assert(previous.storage.Count(ItemType::Hotpants)==1 && previous.vitals.Hydration()==80);
        assert(Read(RuntimePaths::Save("hideout.v"+std::to_string(version)+".backup.txt"))==previousSave);
        assert(Read(RuntimePaths::Save("hideout.txt")).rfind("HIDEOUT 28",0)==0);
    }
    auto legacy24=original;legacy24.replace(0,10,"HIDEOUT 24");Write(legacy24);
    Hideout sibling; sibling.Load();assert(sibling.ready && sibling.rubles==543210);
    assert(sibling.scavProfiles[1].inventory.Count(ItemType::Ammo)==20);
    // Legacy nested equipment must migrate with all contents and local slots.
    auto nested=original;
    const std::string plain="80 1\n17 1 0 0 0 0\n0\n";
    nested.replace(nested.find(plain),plain.size(),
        "80 2\n17 1 0 0 0 0\n0\n9 1 2 0 0 0\n2\n9 1 0 0 0 0\n1\n16 2 0 0 0 0\n0\n0 3 3 0 0 0\n0\n");
    Write(nested);Hideout packed;packed.Load();assert(packed.ready);
    const ItemStack* bag=nullptr;
    for(const auto& item:packed.storage.Items())if(item.type==ItemType::Backpack)bag=&item;
    assert(bag && bag->contents.size()==2 && bag->contents[0].contents.size()==1);
    assert(bag->contents[0].contents[0].type==ItemType::Food && bag->contents[0].contents[0].quantity==2);
    assert(bag->contents[1].slot==3 && bag->contents[1].quantity==3);
    auto packedSave=Read(RuntimePaths::Save("hideout.txt"));Hideout packedAgain;packedAgain.Load();
    assert(packedAgain.ready && packedAgain.Save() && Read(RuntimePaths::Save("hideout.txt"))==packedSave);
    // The same packed item must survive floor persistence and wearing/unwearing.
    auto dropped=*bag;packed.floorLoot.Spawn({1,.1f,2},dropped);assert(packed.Save());
    Hideout floor;floor.Load();assert(floor.ready && floor.floorLoot.WorldItems().size()==1);
    const auto& floorBag=floor.floorLoot.WorldItems().front().stack;
    assert(floorBag.contents[0].contents[0].type==ItemType::Food);
    Inventory carried;std::uint32_t bagMask=0;assert(carried.ConfigureGear(bagMask));
    assert(carried.Wear(floorBag,bagMask));ItemStack detached{ItemType::Backpack,1};
    assert(carried.DetachClothing(ItemType::Backpack,bagMask,detached));
    assert(detached.contents.size()==2 && detached.contents[0].contents[0].quantity==2);
    auto invalidNested=nested;auto record=invalidNested.find("0 3 3 0 0 0");
    invalidNested.replace(record,11,"0 3 0 0 0 0");Write(invalidNested);
    Hideout overlap;overlap.Load();assert(!overlap.ready && Read(RuntimePaths::Save("hideout.txt"))==invalidNested);
    // Legacy trouser variants must survive ordinary inventory interactions.
    Inventory gear;std::uint32_t mask=0;
    assert(gear.ConfigureGear(mask) && gear.TryAdd({ItemType::Hotpants,1}));
    assert(gear.EquipClothing(gear.Items().front().id,mask) && (mask&HotpantsStyleBit));
    assert(gear.UnequipClothing(ItemType::Trousers,mask) && !(mask&HotpantsStyleBit));
    assert(gear.Count(ItemType::Hotpants)==1 && gear.Count(ItemType::Trousers)==0);
    std::cout<<"Save compatibility passed: v25 items/profiles/quests/injuries, v24 import, v26 migration, v27 nested round trip/floor/equipment, exact backups, failed writes, truncation, unknown versions and clothing variants.\n";
}
