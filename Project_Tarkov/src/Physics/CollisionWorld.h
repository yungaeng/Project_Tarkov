#pragma once
#include <glm/vec3.hpp>
#include <glm/geometric.hpp>
#include "Raycast.h"
#include <vector>
#include <cmath>
#include <algorithm>
#include <limits>

struct StaticBox
{
    glm::vec3 min;
    glm::vec3 max;
};

// Axis-aligned static geometry. Character positions are at the centre of their feet.
class CollisionWorld
{
private:
    std::vector<StaticBox> boxes;
    std::vector<StaticBox> cameraBoxes;
    float (*groundSampler)(float,float)=nullptr;
    static float Component(const glm::vec3& v, int axis)
    {
        return axis == 0 ? v.x : axis == 1 ? v.y : v.z;
    }
    static void Translate(glm::vec3& v, int axis, float amount)
    {
        if (axis == 0) v.x += amount;
        else if (axis == 1) v.y += amount;
        else v.z += amount;
    }
    static StaticBox Bounds(const glm::vec3& feet, float radius, float height)
    {
        return { { feet.x - radius, feet.y, feet.z - radius },
                 { feet.x + radius, feet.y + height, feet.z + radius } };
    }
    static bool Overlaps(const StaticBox& a, const StaticBox& b, int axis)
    {
        return Component(a.max, axis) > Component(b.min, axis) &&
               Component(a.min, axis) < Component(b.max, axis);
    }

public:
    void AddBox(const StaticBox& box)
    {
        for (int axis = 0; axis < 3; ++axis)
            if (!std::isfinite(Component(box.min, axis)) ||
                !std::isfinite(Component(box.max, axis)) ||
                Component(box.min, axis) >= Component(box.max, axis))
                return;
        boxes.push_back(box);
    }
    // Rendered upper floors can obstruct the camera without changing the
    // walkable floor/stair collision used by characters.
    void AddCameraBox(const StaticBox& box)
    {
        for (int axis=0;axis<3;++axis)
            if (!std::isfinite(Component(box.min,axis)) || !std::isfinite(Component(box.max,axis)) ||
                Component(box.min,axis)>=Component(box.max,axis)) return;
        cameraBoxes.push_back(box);
    }
    void Clear() { boxes.clear();cameraBoxes.clear();groundSampler=nullptr; }
    void SetGroundSampler(float (*sample)(float,float)) {groundSampler=sample;}
    float GroundHeight(float x,float z) const {return groundSampler?groundSampler(x,z):-std::numeric_limits<float>::infinity();}
    bool RayGround(glm::vec3 origin,glm::vec3 direction,float limit,float& hit) const {
        if(!groundSampler || limit<=0)return false;
        const int count=(std::min)(4096,int(std::ceil(limit/.5f)));
        float previous=0;
        for(int i=0;i<=count;++i) {
            float t=limit*i/count;auto p=origin+direction*t;
            if(p.y<=GroundHeight(p.x,p.z)) {
                float lo=previous,hi=t;
                for(int n=0;n<12;++n){float mid=(lo+hi)*.5f;auto q=origin+direction*mid;if(q.y<=GroundHeight(q.x,q.z))hi=mid;else lo=mid;}
                hit=hi;return true;
            }
            previous=t;
        }
        return false;
    }
    const std::vector<StaticBox>& GetBoxes() const { return boxes; }
    const std::vector<StaticBox>& GetCameraBoxes() const { return cameraBoxes; }

    // Sweep a padded camera from its focus to the desired orbit position.
    // Expanding the boxes also keeps the near plane clear at wall corners.
    glm::vec3 ConstrainCamera(const glm::vec3& focus, const glm::vec3& desired,
        float radius = .25f) const
    {
        const auto offset = desired - focus;
        float distance = glm::length(offset);
        if (distance < .000001f) return focus;
        const auto direction = offset / distance;
        const glm::vec3 padding((std::max)(0.f, radius));
        const auto constrain=[&](const std::vector<StaticBox>& obstacles) {
            for (const auto& box : obstacles) {
                float hit = 0.f;
                if (RayBox(focus, direction, box.min - padding, box.max + padding, distance, hit))
                    distance = (std::min)(distance, (std::max)(0.f, hit - .01f));
            }
        };
        constrain(boxes);
        constrain(cameraBoxes);
        float terrainHit=0;
        if(RayGround(focus,direction,distance,terrainHit))distance=(std::min)(distance,(std::max)(0.f,terrainHit-radius));
        return focus + direction * distance;
    }

    // Touching a surface is allowed; only positive-volume intersections block a pose.
    bool CanOccupy(const glm::vec3& feet, float radius, float height) const
    {
        if(feet.y<GroundHeight(feet.x,feet.z)-.002f)return false;
        const auto body = Bounds(feet, radius, height);
        for (const auto& box : boxes)
            if (Overlaps(body, box, 0) && Overlaps(body, box, 1) && Overlaps(body, box, 2))
                return false;
        return true;
    }
    // Local AI probes evaluate the slope's support instead of testing below its surface.
    bool CanWalkTo(glm::vec3 feet,float radius,float height) const {
        const float ground=GroundHeight(feet.x,feet.z);
        if(ground-feet.y>.8f)return false;
        feet.y=(std::max)(feet.y,ground);
        return CanOccupy(feet,radius,height);
    }

    // Sweep the full distance on one axis, so thin walls cannot be skipped.
    bool MoveAxis(glm::vec3& feet, float radius, float height, int axis, float distance) const
    {
        const auto original=feet;
        const float oldGround=GroundHeight(feet.x,feet.z);
        const StaticBox body = Bounds(feet, radius, height);
        float allowed = distance;
        for (const auto& box : boxes)
        {
            if (!Overlaps(body, box, (axis + 1) % 3) ||
                !Overlaps(body, box, (axis + 2) % 3))
                continue;
            if (distance > 0 && Component(body.max, axis) <= Component(box.min, axis))
                allowed = (std::min)(allowed, Component(box.min, axis) - Component(body.max, axis));
            if (distance < 0 && Component(body.min, axis) >= Component(box.max, axis))
                allowed = (std::max)(allowed, Component(box.max, axis) - Component(body.min, axis));
        }
        Translate(feet, axis, allowed);
        const float ground=GroundHeight(feet.x,feet.z);
        if(axis==1 && distance<=0 && feet.y<ground) {
            feet.y=ground;return true;
        }
        if(axis!=1 && groundSampler) {
            const bool following=std::abs(original.y-oldGround)<.01f;
            if(ground>feet.y || (following && original.y-ground<=.35f)) {
                if(ground-original.y>.35f) {feet=original;return true;}
                auto adjusted=feet;adjusted.y=ground;
                if(!CanOccupy(adjusted,radius,height)){feet=original;return true;}
                feet=adjusted;
            }
        }
        return allowed != distance;
    }

    bool IsSupported(const glm::vec3& feet, float radius, float height) const
    {
        if(std::abs(feet.y-GroundHeight(feet.x,feet.z))<=.0001f)return true;
        const auto body = Bounds(feet, radius, height);
        for (const auto& box : boxes)
            if (Overlaps(body, box, 0) && Overlaps(body, box, 2) &&
                std::abs(feet.y - box.max.y) <= 0.0001f)
                return true;
        return false;
    }

    // Recover small spawn/teleport overlaps. Invalid enclosed spawns should be avoided.
    void ResolveOverlap(glm::vec3& feet, float radius, float height) const
    {
        feet.y=(std::max)(feet.y,GroundHeight(feet.x,feet.z));
        for (int pass = 0; pass < 8; ++pass)
        {
            bool resolved = false;
            for (const auto& box : boxes)
            {
                const auto body = Bounds(feet, radius, height);
                if (!Overlaps(body, box, 0) || !Overlaps(body, box, 1) || !Overlaps(body, box, 2))
                    continue;
                float smallest = 1.0e30f;
                int bestAxis = 1;
                for (int axis = 0; axis < 3; ++axis)
                {
                    const float negative = Component(box.min, axis) - Component(body.max, axis);
                    const float positive = Component(box.max, axis) - Component(body.min, axis);
                    const float push = std::abs(negative) < std::abs(positive) ? negative : positive;
                    if (std::abs(push) < std::abs(smallest)) { smallest = push; bestAxis = axis; }
                }
                Translate(feet, bestAxis, smallest);
                resolved = true;
            }
            if (!resolved) break;
        }
    }
};
