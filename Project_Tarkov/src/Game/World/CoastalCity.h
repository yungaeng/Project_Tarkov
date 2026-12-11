#pragma once
#include "../../Physics/CollisionWorld.h"
#include "../../Graphics/WorldGeometry.h"
#include <string>
#include <vector>

namespace CoastalCity {
struct WalkIn {std::string id;glm::vec3 position{};float yaw=0,scale=1;int type=2;float floorHeight=.18f;};
const std::vector<WalkIn>& WalkIns();
float Height(float x,float z);
bool IsLand(float x,float z);
bool ExitOpen(const std::string& id,float elapsed);
float NextExitChange(const std::string& id,float elapsed);
void Build(CollisionWorld& world,std::vector<WorldGeometry::Block>& blocks);
void AddDetails(CollisionWorld& world,std::vector<WorldGeometry::Block>& blocks);
void AppendMeshes(std::vector<WorldGeometry::Batch>& batches);
}
