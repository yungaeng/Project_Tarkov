#pragma once
#include "../../Graphics/Camera.h"
#include "../../Physics/CollisionWorld.h"

inline Camera BedInspectionCamera(const CollisionWorld& world,glm::vec3 bed)
{
    // The old .9m focus put the padded sweep inside the .67m mattress,
    // collapsing eye and target to one point and producing a NaN view matrix.
    const auto focus=bed+glm::vec3(0,1.25f,0);
    Camera result;result.fieldOfView=40;
    float best=-1;
    for(float yaw:{90.f,0.f,180.f,270.f}){
        const float a=glm::radians(yaw),pitch=glm::radians(22.f);
        const auto desired=focus+3.f*glm::vec3(std::cos(pitch)*std::sin(a),std::sin(pitch),std::cos(pitch)*std::cos(a));
        const auto eye=world.ConstrainCamera(focus,desired);
        const float distance=glm::length(eye-focus);
        if(distance<=best || distance<.1f)continue;
        best=distance;result.position=eye;result.front=(focus-eye)/distance;result.up={0,1,0};
    }
    if(best<0){result.position=focus;result.front={0,0,1};}
    return result;
}
