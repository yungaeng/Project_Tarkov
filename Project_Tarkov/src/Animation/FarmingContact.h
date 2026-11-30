#pragma once
#include <glm/glm.hpp>
#include <algorithm>
#include <cmath>

// Small pose-space collision primitives, in world metres. Skin deformation is
// visual only; capsules guide best-effort spacing and never veto playback.
namespace FarmingContact {
struct Capsule {
    glm::vec3 a{0}, b{0}; float radius = .05f;
    glm::vec3 depthAxis{0,0,1}; float depthScale = 1.f;
    float RadiusAlong(const glm::vec3& normal) const
    {
        const float projection = glm::dot(normal,depthAxis);
        return radius*std::sqrt((std::max)(0.f,1.f-(1.f-depthScale*depthScale)*projection*projection));
    }
};
struct Contact { glm::vec3 a{0}, b{0}; float gap = 0; };
inline Contact Between(const Capsule& first, const Capsule& second)
{
    const auto d1 = first.b-first.a, d2 = second.b-second.a, r = first.a-second.a;
    const float a = glm::dot(d1,d1), e = glm::dot(d2,d2), f = glm::dot(d2,r);
    float s = 0, t = 0;
    if (a <= 1e-8f) t = e > 1e-8f ? std::clamp(f/e,0.f,1.f) : 0.f;
    else {
        const float c = glm::dot(d1,r);
        if (e <= 1e-8f) s = std::clamp(-c/a,0.f,1.f);
        else {
            const float b = glm::dot(d1,d2), denominator = a*e-b*b;
            if (denominator > 1e-8f) s = std::clamp((b*f-c*e)/denominator,0.f,1.f);
            t = (b*s+f)/e;
            if (t < 0) { t = 0; s = std::clamp(-c/a,0.f,1.f); }
            else if (t > 1) { t = 1; s = std::clamp((b-c)/a,0.f,1.f); }
        }
    }
    const auto p = first.a+d1*s, q = second.a+d2*t;
    const auto difference = p-q;
    const float distance = glm::length(difference);
    const auto normal = distance > 1e-6f ? difference/distance : glm::vec3(1,0,0);
    return {p,q,distance-first.RadiusAlong(normal)-second.RadiusAlong(normal)};
}
inline glm::vec3 Unit(const glm::vec3& value, const glm::vec3& fallback = glm::vec3(0,1,0))
{
    const float length = glm::length(value);
    return length > 1e-6f ? value/length : fallback;
}
struct SkinContact {
    glm::vec3 center{0}, normal{0,1,0};
    float radius = .07f, depth = 0, velocity = 0, target = 0;
    void Advance(float seconds)
    {
        // Exact critically damped spring, so a long frame cannot explode.
        const float dt = std::clamp(seconds,0.f,.1f), omega = 24.f;
        const float displacement = depth-target, j = velocity+omega*displacement;
        const float decay = std::exp(-omega*dt);
        depth = std::clamp(target+(displacement+j*dt)*decay,0.f,.008f);
        velocity = (velocity-omega*j*dt)*decay;
        if (depth == 0 && target == 0) velocity = 0;
    }
};
}
