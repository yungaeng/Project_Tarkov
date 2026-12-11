#pragma once
#include "../../Graphics/WorldMaterials.h"
#include <array>

// Non-interactive city continuation outside the playable raid boundary.
// Each district owns genuinely different near/middle/far meshes.
class UrbanScenery {
    struct District {
        std::array<std::vector<WorldGeometry::Batch>,3> lod;
        glm::vec3 low{0},high{0},center{0};
        int previousLod=-1;
    };
    std::vector<District> districts;
public:
    void Build();
    void Prepare(WorldMaterials& materials);
    void Render(WorldMaterials& materials,Shader& shader,Camera& camera,float width,float height,glm::vec3 offset=glm::vec3(0));
    static int SelectLod(float distance,int previous=-1);
};
