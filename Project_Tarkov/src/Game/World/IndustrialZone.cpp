#include "IndustrialZone.h"
#include "CoastalCity.h"
namespace IndustrialZone {
void Build(CollisionWorld& world,std::vector<Block>& blocks) {CoastalCity::Build(world,blocks);}
}
