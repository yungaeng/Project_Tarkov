#include "../../Project_Tarkov/src/Game/World/HideoutStairGuards.h"
#include "../../Project_Tarkov/src/Game/World/HideoutEmergencyExit.h"
#include "../../Project_Tarkov/src/Game/World/HideoutMap.h"
#include <cassert>
#include <iostream>

int main()
{
    CollisionWorld world;
    for (const auto& span : HideoutStairGuards::Spans())
        HideoutStairGuards::AppendCollision(span,world);
    for (int floor=-3;floor<=2;++floor) {
        const float y=floor*3.2f;
        // Walk, crouch and a low jump cannot cross either exposed landing edge.
        for (float lift : {0.f,.5f,1.f}) {
            glm::vec3 feet(28,y+lift,2);
            assert(world.MoveAxis(feet,.3f,1.7f,2,10));
            assert(feet.z<=3.611f);
            feet={28,y+lift,2};
            assert(world.MoveAxis(feet,.3f,.7f,0,10));
            assert(feet.x<=30.151f);
        }
        // The existing corridor connection stays open at every floor.
        glm::vec3 connection(25.5f,y,2);
        assert(!world.MoveAxis(connection,.3f,1.7f,0,2));
        assert(connection.x==27.5f);
        if (floor==2) continue;
        glm::vec3 turn(28.85f,y+1.6f,-5);
        assert(world.MoveAxis(turn,.3f,1.7f,2,-10));
        assert(turn.z>=-5.211f);
        // The two flight mouths are not sealed by the flat landing fence.
        glm::vec3 mouth(28,y,.5f);
        assert(!world.MoveAxis(mouth,.3f,1.7f,2,-1));
        // Slope containment follows the rail, including between segment seams.
        for (float z : {-1.f,-2.3f,-3.6f}) {
            const float rise=(-z-.2f)/4.2f*1.6f;
            glm::vec3 step(28,y+rise,z);
            assert(world.MoveAxis(step,.3f,1.7f,0,-5));
            assert(step.x>=27.564f);
        }
    }
    CollisionWorld door;
    std::vector<WorldGeometry::Block> parts;
    HideoutEmergencyExit::Append(door,parts);
    assert(parts.size()>30 && door.GetBoxes().size()==4);
    glm::vec3 approach(1.f,0,2.f);
    assert(door.MoveAxis(approach,.35f,1.8f,0,-3));
    assert(approach.x>=-.136f && HideoutMap::AtRaidDoor(approach));
    assert(HideoutMap::NearRaidDoor({1.4f,0,2}));
    assert(!HideoutMap::NearRaidDoor({3,0,2}) && !HideoutMap::AtRaidDoor({.5f,3.2f,2}));
    assert(!door.CanOccupy({-.53f,0,2},.1f,1.8f));
    std::cout << "Stair guards: six floors, exposed edges, crouch/jump, slope seams and open connections; emergency door collider and reachable interaction passed.\n";
}
