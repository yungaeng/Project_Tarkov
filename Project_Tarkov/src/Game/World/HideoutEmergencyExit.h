#pragma once
#include "../../Graphics/WorldGeometry.h"
#include "../../Physics/CollisionWorld.h"
namespace HideoutEmergencyExit {
inline void Append(CollisionWorld& world,std::vector<WorldGeometry::Block>& blocks) {
    // The former left-hand raid zone is now a physical wall with a closed emergency door.
    // Wall aperture is real; the closed leaf has its own collider and proximity transition.
    auto exitPart=[&](glm::vec3 p,glm::vec3 size,glm::vec3 color,WorldGeometry::Material material,bool solid=false) {
        blocks.push_back({p,size,color,WorldGeometry::Shape::Box,glm::vec3(0),material});
        if(solid)world.AddBox({p-size*.5f,p+size*.5f});
    };
    using Material=WorldGeometry::Material;
    // Match the existing apartment shell paint rather than tinting a rust/concrete scan.
    const glm::vec3 wallPaint(.65f,.62f,.53f),doorPaint=wallPaint,trim=wallPaint,hardware(.55f,.58f,.57f);
    for(float z:{.675f,3.325f}) exitPart({-.65f,1.45f,z},{.22f,2.9f,1.35f},wallPaint,Material::None,true);
    exitPart({-.65f,2.55f,2},{.22f,.7f,1.3f},wallPaint,Material::None,true);
    exitPart({-.52f,1.1f,2},{.07f,2.16f,1.18f},doorPaint,Material::PaintedSteel,true);
    for(float z:{1.37f,2.63f}) exitPart({-.49f,1.1f,z},{.1f,2.2f,.07f},trim,Material::PaintedSteel);
    exitPart({-.49f,2.21f,2},{.1f,.075f,1.33f},trim,Material::PaintedSteel);
    exitPart({-.49f,.018f,2},{.16f,.036f,1.3f},hardware,Material::PaintedSteel);
    for(float z:{1.47f,2.53f}) exitPart({-.477f,1.1f,z},{.018f,1.94f,.018f},trim,Material::PaintedSteel);
    for(float y:{.14f,2.06f}) exitPart({-.477f,y,2},{.018f,.018f,1.08f},trim,Material::PaintedSteel);
    exitPart({-.47f,1.02f,1.53f},{.025f,.20f,.065f},hardware,Material::PaintedSteel);
    exitPart({-.41f,1.04f,1.60f},{.13f,.035f,.21f},hardware,Material::PaintedSteel);
    for(float y:{.35f,1.1f,1.85f}) {
        blocks.push_back({{-.44f,y,2.59f},{.045f,.12f,.045f},hardware,WorldGeometry::Shape::Cylinder,glm::vec3(0),Material::PaintedSteel});
        exitPart({-.472f,y,2.56f},{.025f,.12f,.09f},hardware,Material::PaintedSteel);
    }
    exitPart({-.43f,2.02f,2.31f},{.105f,.095f,.30f},hardware,Material::PaintedSteel);
    exitPart({-.34f,2.105f,2.34f},{.075f,.025f,.29f},hardware,Material::PaintedSteel);
    exitPart({-.40f,2.16f,2.49f},{.16f,.025f,.05f},hardware,Material::PaintedSteel);
    exitPart({-.46f,2.51f,2},{.065f,.32f,1.02f},trim,Material::PaintedSteel);
    exitPart({-.422f,2.51f,2},{.015f,.27f,.96f},{.008f,.21f,.055f},Material::Emissive);
    auto logoLine=[&](float y0,float z0,float y1,float z1,float width=.018f) {
        const float dy=y1-y0,dz=z1-z0;
        blocks.push_back({{-.409f,(y0+y1)*.5f,(z0+z1)*.5f},{.009f,std::sqrt(dy*dy+dz*dz),width},{.8f,1,.85f},WorldGeometry::Shape::Box,{glm::degrees(std::atan2(dz,dy)),0,0},Material::Emissive});
    };
    // Original vector pictogram: doorway, running person and direction arrow; no text glyphs.
    logoLine(2.42f,1.88f,2.61f,1.88f);logoLine(2.61f,1.88f,2.61f,1.72f);logoLine(2.61f,1.72f,2.42f,1.72f);
    blocks.push_back({{-.409f,2.585f,2.055f},{.047f,.009f,.047f},{.8f,1,.85f},WorldGeometry::Shape::Cylinder,{0,0,90},Material::Emissive});
    logoLine(2.55f,2.08f,2.49f,2.015f,.027f);
    logoLine(2.54f,2.065f,2.535f,1.94f);logoLine(2.54f,2.065f,2.49f,2.15f);
    logoLine(2.49f,2.015f,2.42f,1.94f,.023f);logoLine(2.49f,2.015f,2.425f,2.13f,.023f);
    logoLine(2.60f,2.30f,2.43f,2.30f,.022f);logoLine(2.43f,2.30f,2.49f,2.36f,.022f);logoLine(2.43f,2.30f,2.49f,2.24f,.022f);
}
}
