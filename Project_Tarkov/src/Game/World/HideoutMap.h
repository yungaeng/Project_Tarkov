#pragma once
#include "../../Graphics/WorldGeometry.h"
#include "../../Physics/CollisionWorld.h"
#include <cstdint>
namespace HideoutMap {
inline bool AtRaidDoor(const glm::vec3& p) {
    return p.x>=-.2f && p.x<=.55f && p.z>=1.45f && p.z<=2.55f && p.y>=-.15f && p.y<=.35f;
}
inline bool NearRaidDoor(const glm::vec3& p) {
    return p.x>=-.2f && p.x<1.8f && p.z>.8f && p.z<3.2f && p.y>=-.15f && p.y<=.35f;
}

void Build(CollisionWorld& world, std::vector<WorldGeometry::Batch>& batches, int availableRoomCount = 2, std::uint32_t rescuedRoomMask = 0, int activeBedRoom = -1, bool includeScenery = true);
inline float TradingStairwellX(int) { return 28.f; }
inline bool NearTradingStairwell(float x,float z,int availableRoomCount) {
    const float stairX=TradingStairwellX(availableRoomCount);
    return x>stairX-1.5f && x<stairX+.9f && z>.8f && z<2.8f;
}
}
