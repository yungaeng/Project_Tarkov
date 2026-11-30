#pragma once
#include "../../Physics/CollisionWorld.h"
#include <vector>
#include "../../Graphics/WorldGeometry.h"

// Shared measured edges of the existing stair model, in runtime metres.
namespace HideoutStairGuards {
inline constexpr float Height = 1.25f;
inline constexpr float Thickness = .10f;
struct Span { glm::vec3 from, to; };
inline std::vector<Span> Spans()
{
    std::vector<Span> spans;
    for (int floor = -3; floor <= 2; ++floor) {
        const float y = floor * 3.2f;
        // Corridor connection and the two stair mouths remain open.
        spans.push_back({{26.f,y,3.96f},{30.50f,y,3.96f}});
        spans.push_back({{30.50f,y,-.2f},{30.50f,y,3.96f}});
        spans.push_back({{26.f,y,-.2f},{27.19f,y,-.2f}});
        if (floor == 2) continue;
        const float half = y + 1.6f;
        spans.push_back({{27.20f,half,-5.56f},{30.50f,half,-5.56f}});
        for (float x : {27.20f,30.50f})
            spans.push_back({{x,half,-5.56f},{x,half,-4.40f}});
        // Existing sloped handrails receive a continuous collision envelope.
        for (int lane = 0; lane < 2; ++lane) {
            const float x = lane == 0 ? 28.f : 29.7f;
            const float startZ = lane == 0 ? -.2f : -4.4f;
            const float endZ = lane == 0 ? -4.4f : -.2f;
            const float startY = lane == 0 ? y : half;
            for (float side : {-.785f,.785f})
                spans.push_back({{x+side,startY,startZ},{x+side,startY+1.6f,endZ}});
        }
    }
    return spans;
}
inline void AppendCollision(const Span& span, CollisionWorld& world)
{
    // Short overlapping segments follow the stair slope without a tall AABB
    // sealing a flight mouth. Flat edges use one continuous collider.
    const int count = std::abs(span.to.y-span.from.y) > .01f ? 24 : 1;
    const glm::vec3 pad(Thickness*.5f);
    for (int i = 0; i < count; ++i) {
        const auto a = span.from + (span.to-span.from)*(float(i)/count);
        const auto b = span.from + (span.to-span.from)*(float(i+1)/count);
        auto low = glm::min(a,b)-pad;
        auto high = glm::max(a,b)+pad;
        high.y += Height;
        world.AddBox({low,high});
    }
}

inline void Append(CollisionWorld& world,std::vector<WorldGeometry::Block>& blocks) {
    // Additive runtime guards survive both the imported-model and fallback paths.
    // Their bases meet the slab; only exposed edges are enclosed.
    const glm::vec3 guardColor(.12f,.15f,.14f);
    auto guardBox=[&](glm::vec3 p,glm::vec3 size,glm::vec3 rotation=glm::vec3(0)) {
        blocks.push_back({p,size,guardColor,WorldGeometry::Shape::Box,rotation,WorldGeometry::Material::PaintedSteel});
    };
    for (const auto& span : HideoutStairGuards::Spans()) {
        AppendCollision(span,world);
        const auto delta=span.to-span.from;
        const float horizontal=glm::length(glm::vec2(delta.x,delta.z));
        const bool sloped=std::abs(delta.y)>.01f;
        // Imported flights already have posts and top rails; reinforce them
        // with low/mid rails. Flat landing edges need the complete new fence.
        const glm::vec3 rotation(sloped ? -glm::degrees(std::atan2(delta.y,delta.z)) : 0.f,
            sloped ? 0.f : glm::degrees(std::atan2(delta.x,delta.z)),0);
        for (float height : {.12f,.63f,HideoutStairGuards::Height})
            guardBox((span.from+span.to)*.5f+glm::vec3(0,height,0),
                {.055f,.055f,glm::length(delta)+.05f},rotation);
        const int posts=(std::max)(1,int(std::ceil(horizontal/.25f)));
        for (int post=0;post<=posts;++post) {
            const auto p=span.from+delta*(float(post)/posts);
            guardBox(p+glm::vec3(0,HideoutStairGuards::Height*.5f,0),
                {.04f,HideoutStairGuards::Height,.04f});
            if (!sloped && post%4==0)
                guardBox(p+glm::vec3(0,.015f,0),{.13f,.03f,.13f});
        }
    }
}
}
