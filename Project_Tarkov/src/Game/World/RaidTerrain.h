#pragma once
#include "CoastalCity.h"
#include <array>
#include <algorithm>
namespace RaidTerrain {
inline const std::array<std::vector<glm::vec3>,7>& Trails(){static const std::array<std::vector<glm::vec3>,7> paths{};return paths;}
inline float Height(float x,float z){return CoastalCity::Height(x,z);}
inline float Raw(float x,float z){return Height(x,z);}
inline glm::vec3 Normal(float x,float z){x=std::clamp(x,-249.f,249.f);z=std::clamp(z,-359.f,359.f);return glm::normalize(glm::vec3(Height(x-.25f,z)-Height(x+.25f,z),.5f,Height(x,z-.25f)-Height(x,z+.25f)));}
}
