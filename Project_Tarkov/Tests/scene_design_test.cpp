// Regression source only; not run during implementation.
#include "Physics/CollisionWorld.h"
#include "Game/Raid/EndingPath.h"
#include "Game/World/SceneryLod.h"
#include <cassert>

int main()
{
    CollisionWorld world;
    world.AddBox(BoxCollision::Make({0,1,0},{.2f,2,6},45));world.BuildIndex();
    assert(world.CanOccupy({1.5f,0,-1.5f},.1f,1.8f)); // Inside broad AABB, outside rotated wall.
    assert(!world.CanOccupy({1,0,1},.1f,1.8f));
    glm::vec3 feet(-3,0,0);
    assert(world.MoveAxis(feet,.1f,1.8f,0,6));assert(feet.x>-.5f && feet.x<0);
    float hit=0;assert(world.RayObstacles({-3,1,0},{1,0,0},6,hit));assert(hit>2.5f && hit<3);
    const int gate=world.AddGate(BoxCollision::Make({5,1,0},{.2f,2,4},30));
    assert(world.RayObstacles({3,1,0},{1,0,0},4,hit));
    world.SetGateEnabled(gate,false);assert(!world.RayObstacles({3,1,0},{1,0,0},4,hit));

    IndustrialZone::Poi poi{"building","rotated","shop",{10,0,20},90};
    const auto point=IndustrialZone::ToWorld(poi,{0,0,2});
    assert(glm::length(point-glm::vec3(12,0,20))<.0001f);
    assert(glm::length(IndustrialZone::ToLocal(poi,point)-glm::vec3(0,0,2))<.0001f);

    EndingPath route;route.SetPoints({{0,0,2},{0,0,5},{0,0,9}});
    assert(!route.Arrive({0,0,9}) && !route.Complete());
    assert(route.Arrive({0,0,2}));assert(!route.Arrive({1,0,5}));
    assert(route.Arrive({0,0,5}));assert(!route.Complete());
    assert(route.Arrive({0,0,9}) && route.Complete());
    assert(SceneryLod::Select(100)==0 && SceneryLod::Select(300)==1 && SceneryLod::Select(700)==2);
    assert(SceneryLod::Select(225,0)==0 && SceneryLod::Select(235,0)==1);
    assert(SceneryLod::Select(475,2)==2 && SceneryLod::Select(465,2)==1);
}
