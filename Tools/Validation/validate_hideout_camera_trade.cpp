#include "../../Project_Tarkov/src/Physics/CollisionWorld.h"
#include "../../Project_Tarkov/src/Game/Hideout/Hideout.h"
#include <cassert>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <sstream>

// Persistence is round-tripped in memory; this test must never write a profile.
bool Hideout::Save(bool) { std::abort(); }
void LootSystem::Spawn(glm::vec3, ItemStack) { std::abort(); }

int main()
{
    CollisionWorld world;
    const glm::vec3 focus(0,1.6f,0), desired(0,1.65f,2.4f);
    assert(glm::length(world.ConstrainCamera(focus,desired)-desired)<.0001f);
    // A thin wall stops the whole sweep, including the camera's padded volume.
    world.AddBox({{-2,0,1},{2,3,1.01f}});
    auto camera=world.ConstrainCamera(focus,desired);
    assert(camera.z>.7f && camera.z<.75f);
    assert(world.CanOccupy(camera-glm::vec3(0,.25f,0),.25f,.5f));
    assert(world.ConstrainCamera(focus,glm::vec3(0,1.6f,.4f)).z==.4f);
    assert(glm::length(world.ConstrainCamera(focus,focus)-focus)==0);
    // Orbit in the opposite direction and through the padded edge of a corner.
    world.Clear();
    world.AddBox({{-2,0,-1.01f},{2,3,-1}});
    assert(world.ConstrainCamera(focus,glm::vec3(0,1.6f,-3)).z>-.75f);
    world.Clear();
    world.AddBox({{.2f,0,1},{1,3,1.1f}});
    assert(world.ConstrainCamera(focus,desired).z<.75f);
    world.Clear();
    world.AddBox({{-2,2,-2},{2,2.1f,2}});
    assert(world.ConstrainCamera(focus,glm::vec3(0,4,0)).y<1.75f);

    Hideout hideout;
    auto& trading=hideout.trading;
    auto& stock=trading.GetTrader(Trading::TraderId::WeaponAmmo).stash;
    for(int i=0;i<Trading::TraderCount;++i)
        assert(trading.GetTrader(static_cast<Trading::TraderId>(i)).stash.SlotCapacity()==800);
    stock=Inventory{};
    assert(stock.SetSlotCapacity(800));
    assert(stock.TryAdd({ItemType::Rifle,1}));
    assert(stock.TryAdd({ItemType::Bandage,1}));
    assert(hideout.storage.SetSlotCapacity(80));
    assert(hideout.storage.TryAdd({ItemType::Water,1}));
    Trading::TradeSession session;
    assert(trading.StageFromTrader(session,0,0,0));
    // Buy and sell items share cells; partial footprint overlap is also rejected.
    assert(!trading.StageFromPlayer(session,hideout,0,2,0));
    assert(session.sell.empty() && hideout.storage.Count(ItemType::Water)==1);
    assert(trading.StageFromPlayer(session,hideout,0,3,0));
    assert(!trading.StageFromTrader(session,0,3,1));
    assert(!trading.StageFromTrader(session,0,Trading::StageColumns,0));
    assert(!trading.StageFromTrader(session,0,0,Trading::StageRows));
    assert(trading.StageFromTrader(session,0,0,Trading::StageRows-1));
    trading.Rollback(session,hideout.storage);
    assert(session.buy.empty() && session.sell.empty());
    assert(stock.Count(ItemType::Rifle)==1 && stock.Count(ItemType::Bandage)==1);
    assert(hideout.storage.Count(ItemType::Water)==1);

    // Keep old serialized capacities and slot positions valid, then expand them.
    for(int i=0;i<Trading::TraderCount;++i)
        assert(trading.GetTrader(static_cast<Trading::TraderId>(i)).stash.SetSlotCapacity(80));
    std::stringstream legacy;
    assert(trading.Write(legacy));
    Trading::TradingSystem restored;
    assert(restored.Read(legacy));
    for(int i=0;i<Trading::TraderCount;++i)
        assert(restored.GetTrader(static_cast<Trading::TraderId>(i)).stash.SlotCapacity()==800);
    auto& expanded=restored.GetTrader(Trading::TraderId::WeaponAmmo).stash;
    assert(expanded.Count(ItemType::Rifle)==1);
    ItemStack bottom{ItemType::Bandage,1}; bottom.slot=799;
    assert(expanded.TryAdd(bottom));
    std::stringstream current;
    assert(restored.Write(current));
    Trading::TradingSystem roundtrip;
    assert(roundtrip.Read(current));
    assert(roundtrip.GetTrader(Trading::TraderId::WeaponAmmo).stash.At(799));
    std::cout<<"Hideout camera sweep, shared trade grid, rollback and save migration passed.\n";
}
