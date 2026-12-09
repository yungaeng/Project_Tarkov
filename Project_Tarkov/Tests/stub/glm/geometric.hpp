#pragma once
#include "vec3.hpp"
namespace glm { inline float length(vec3 v){return std::sqrt(v.x*v.x+v.y*v.y+v.z*v.z);} }
