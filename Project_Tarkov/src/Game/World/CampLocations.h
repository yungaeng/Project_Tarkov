#pragma once
#include <array>
#include <glm/glm.hpp>
namespace CampLocations {
    // Hideout-local origin: the same industrial world lies 16m below and 270m south.
    inline const glm::vec3 raidToHideout{0,-16,270};
    inline const std::array<glm::vec3,7> camps{{
        {-174,0,-145},{-174,0,-31},{-170,0,145},{174,0,-112},
        {-94,0,-159},{-56,0,157},{194,0,1}
    }};
    inline glm::vec3 FireBase(std::size_t i) { return camps[i]+glm::vec3(3,0,2.35f); }
}
