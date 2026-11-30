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
    inline glm::vec3 Fire(std::size_t i) {return camps[i]+glm::vec3(3,1.23f,1);}
    inline std::array<glm::vec3,7> Fires(glm::vec3 offset=glm::vec3(0)) {
        std::array<glm::vec3,7> result;for(std::size_t i=0;i<7;++i)result[i]=Fire(i)+offset;return result;
    }
}
