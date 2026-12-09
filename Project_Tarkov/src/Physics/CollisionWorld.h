#pragma once
// 기존 CollisionWorld.h 의 동작은 그대로 두고 두 가지를 추가한 교체본입니다.
//  1) BuildIndex(): XZ 균일 격자. 박스가 수천 개가 되는 도시 맵에서 충돌 질의를 O(전체 박스) → O(주변 박스)로 줄입니다.
//  2) AddGate()/SetGateEnabled(): 런타임에 켜고 끄는 충돌 박스. 호감도 하락 시 방 문 잠금, 엔딩 전 검문소 차단 등에 사용합니다.
// 주의: 질의용 방문 표식(stamp)이 mutable 이므로 한 CollisionWorld 를 여러 스레드가 동시에 질의하면 안 됩니다.
#include <glm/vec3.hpp>
#include <glm/geometric.hpp>
#include "Raycast.h"
#include <vector>
#include <cmath>
#include <cstdint>
#include <algorithm>
#include <limits>
#include <functional>
#include <utility>

struct StaticBox
{
    glm::vec3 min;
    glm::vec3 max;
};

// Axis-aligned static geometry. Character positions are at the centre of their feet.
class CollisionWorld
{
private:
    struct Gate { StaticBox box; bool enabled = true; };

    std::vector<StaticBox> boxes;
    std::vector<StaticBox> cameraBoxes;
    std::vector<Gate> gates;
    std::function<float(float,float)> groundSampler;

    // ---- XZ 격자 인덱스 (비어 있으면 선형 탐색으로 폴백) ----
    float cellSize = 0.f, originX = 0.f, originZ = 0.f;
    int gridW = 0, gridD = 0;
    std::vector<std::vector<int>> grid;
    mutable std::vector<std::uint32_t> stamp;
    mutable std::uint32_t stampNow = 0;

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
    static bool ValidBox(const StaticBox& box)
    {
        for (int axis = 0; axis < 3; ++axis)
            if (!std::isfinite(Component(box.min, axis)) ||
                !std::isfinite(Component(box.max, axis)) ||
                Component(box.min, axis) >= Component(box.max, axis))
                return false;
        return true;
    }

    int CellX(float x) const { return std::clamp(int(std::floor((x - originX) / cellSize)), 0, gridW - 1); }
    int CellZ(float z) const { return std::clamp(int(std::floor((z - originZ) / cellSize)), 0, gridD - 1); }
    void NextStamp() const
    {
        if (++stampNow == 0) { std::fill(stamp.begin(), stamp.end(), 0u); stampNow = 1; }
    }

    // query 와 겹칠 수 있는 박스를 방문합니다. f 가 true 를 반환하면 즉시 중단하고 true 를 반환합니다.
    // f 안에서 다시 Visit 를 호출하면 안 됩니다(방문 표식 공유).
    template <class F>
    bool Visit(const StaticBox& query, F&& f) const
    {
        if (grid.empty()) {
            for (const auto& box : boxes) if (f(box)) return true;
        } else {
            const int x0 = CellX(query.min.x), x1 = CellX(query.max.x);
            const int z0 = CellZ(query.min.z), z1 = CellZ(query.max.z);
            NextStamp();
            for (int z = z0; z <= z1; ++z)
                for (int x = x0; x <= x1; ++x)
                    for (int index : grid[std::size_t(z) * gridW + x]) {
                        if (stamp[index] == stampNow) continue;
                        stamp[index] = stampNow;
                        if (f(boxes[index])) return true;
                    }
        }
        for (const auto& gate : gates)
            if (gate.enabled && f(gate.box)) return true;
        return false;
    }

public:
    void AddBox(const StaticBox& box)
    {
        if (!ValidBox(box)) return;
        boxes.push_back(box);
        grid.clear();   // 인덱스가 낡았으므로 폴백. 맵 생성이 끝나면 BuildIndex()를 다시 호출하세요.
    }
    // Rendered upper floors can obstruct the camera without changing the
    // walkable floor/stair collision used by characters.
    void AddCameraBox(const StaticBox& box)
    {
        if (!ValidBox(box)) return;
        cameraBoxes.push_back(box);
    }

    // 켜고 끌 수 있는 충돌 박스. 반환값은 SetGateEnabled 에 쓰는 id(실패하면 -1).
    int AddGate(const StaticBox& box, bool enabled = true)
    {
        if (!ValidBox(box)) return -1;
        gates.push_back({ box, enabled });
        return int(gates.size()) - 1;
    }
    void SetGateEnabled(int id, bool enabled)
    {
        if (id >= 0 && id < int(gates.size())) gates[id].enabled = enabled;
    }
    bool GateEnabled(int id) const { return id >= 0 && id < int(gates.size()) && gates[id].enabled; }

    // 모든 AddBox 가 끝난 뒤 한 번 호출합니다. 셀 크기는 캐릭터 몸집의 수 배(기본 8m)가 적당합니다.
    void BuildIndex(float size = 8.f)
    {
        grid.clear(); stamp.clear(); stampNow = 0;
        if (boxes.empty() || !(size > 0.5f)) return;
        float minX = std::numeric_limits<float>::max(), minZ = minX;
        float maxX = std::numeric_limits<float>::lowest(), maxZ = maxX;
        for (const auto& b : boxes) {
            minX = (std::min)(minX, b.min.x); maxX = (std::max)(maxX, b.max.x);
            minZ = (std::min)(minZ, b.min.z); maxZ = (std::max)(maxZ, b.max.z);
        }
        cellSize = size;
        // 셀 수가 너무 많아지지 않도록 셀 크기를 키웁니다(최대 약 100만 셀).
        while (((maxX - minX) / cellSize + 1.f) * ((maxZ - minZ) / cellSize + 1.f) > 1.0e6f) cellSize *= 2.f;
        originX = minX; originZ = minZ;
        gridW = int(std::floor((maxX - minX) / cellSize)) + 1;
        gridD = int(std::floor((maxZ - minZ) / cellSize)) + 1;
        grid.assign(std::size_t(gridW) * gridD, {});
        stamp.assign(boxes.size(), 0u);
        for (int i = 0; i < int(boxes.size()); ++i) {
            const auto& b = boxes[i];
            for (int z = CellZ(b.min.z); z <= CellZ(b.max.z); ++z)
                for (int x = CellX(b.min.x); x <= CellX(b.max.x); ++x)
                    grid[std::size_t(z) * gridW + x].push_back(i);
        }
    }
    bool HasIndex() const { return !grid.empty(); }

    void Clear() { boxes.clear();cameraBoxes.clear();gates.clear();grid.clear();stamp.clear();groundSampler=nullptr; }
    void SetGroundSampler(std::function<float(float,float)> sample) {groundSampler=std::move(sample);}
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
        const auto constrain=[&](const StaticBox& box) {
            float hit = 0.f;
            if (RayBox(focus, direction, box.min - padding, box.max + padding, distance, hit))
                distance = (std::min)(distance, (std::max)(0.f, hit - .01f));
        };
        for (const auto& box : boxes) constrain(box);
        for (const auto& gate : gates) if (gate.enabled) constrain(gate.box);   // 잠긴 문도 카메라를 막습니다
        for (const auto& box : cameraBoxes) constrain(box);
        float terrainHit=0;
        if(RayGround(focus,direction,distance,terrainHit))distance=(std::min)(distance,(std::max)(0.f,terrainHit-radius));
        return focus + direction * distance;
    }

    // Touching a surface is allowed; only positive-volume intersections block a pose.
    bool CanOccupy(const glm::vec3& feet, float radius, float height) const
    {
        if(feet.y<GroundHeight(feet.x,feet.z)-.002f)return false;
        const auto body = Bounds(feet, radius, height);
        return !Visit(body, [&](const StaticBox& box) {
            return Overlaps(body, box, 0) && Overlaps(body, box, 1) && Overlaps(body, box, 2);
        });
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
        StaticBox sweep = body;   // 이동 방향으로 확장한 질의 범위
        if (distance > 0) Translate(sweep.max, axis, distance);
        else Translate(sweep.min, axis, distance);
        Visit(sweep, [&](const StaticBox& box) {
            if (!Overlaps(body, box, (axis + 1) % 3) ||
                !Overlaps(body, box, (axis + 2) % 3))
                return false;
            if (distance > 0 && Component(body.max, axis) <= Component(box.min, axis))
                allowed = (std::min)(allowed, Component(box.min, axis) - Component(body.max, axis));
            if (distance < 0 && Component(body.min, axis) >= Component(box.max, axis))
                allowed = (std::max)(allowed, Component(box.max, axis) - Component(body.min, axis));
            return false;   // 가장 가까운 박스를 찾아야 하므로 끝까지 방문
        });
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
        return Visit(body, [&](const StaticBox& box) {
            return Overlaps(body, box, 0) && Overlaps(body, box, 2) &&
                   std::abs(feet.y - box.max.y) <= 0.0001f;
        });
    }

    // Recover small spawn/teleport overlaps. Invalid enclosed spawns should be avoided.
    void ResolveOverlap(glm::vec3& feet, float radius, float height) const
    {
        feet.y=(std::max)(feet.y,GroundHeight(feet.x,feet.z));
        for (int pass = 0; pass < 8; ++pass)
        {
            bool resolved = false;
            // 밀려나는 거리만큼 여유를 둔 범위를 매 패스마다 다시 질의합니다(할당 없이 콜백 안에서 바로 처리).
            Visit(Bounds(feet, radius + 1.f, height + 1.f), [&](const StaticBox& box) {
                const auto body = Bounds(feet, radius, height);
                if (!Overlaps(body, box, 0) || !Overlaps(body, box, 1) || !Overlaps(body, box, 2))
                    return false;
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
                return false;
            });
            if (!resolved) break;
        }
    }
};
