#pragma once
// 기존 CollisionWorld.h 의 동작은 그대로 두고 두 가지를 추가한 교체본입니다.
//  1) BuildIndex(): XZ 균일 격자. 박스가 수천 개가 되는 도시 맵에서 충돌 질의를 O(전체 박스) → O(주변 박스)로 줄입니다.
//  2) AddGate()/SetGateEnabled(): 런타임에 켜고 끄는 충돌 박스. 호감도 하락 시 방 문 잠금, 엔딩 전 검문소 차단 등에 사용합니다.
// 주의: 질의용 방문 표식(stamp)이 mutable 이므로 한 CollisionWorld 를 여러 스레드가 동시에 질의하면 안 됩니다.
#include <glm/vec3.hpp>
#include <glm/geometric.hpp>
#include "OrientedBox.h"
#include <vector>
#include <cmath>
#include <cstdint>
#include <algorithm>
#include <limits>
#include <functional>
#include <utility>

// Indexed AABB and yaw-oriented static geometry. Character positions are at the centre of their feet.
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
    bool RayObstacles(glm::vec3 origin,glm::vec3 direction,float limit,float& hit,glm::vec3 padding=glm::vec3(0)) const {
        if(limit<=0)return false;
        const auto end=origin+direction*limit;
        const StaticBox query{glm::min(origin,end)-padding-glm::vec3(.001f),glm::max(origin,end)+padding+glm::vec3(.001f)};
        bool found=false;float nearest=limit;
        Visit(query,[&](const StaticBox& box){float distance=0;if(RayStaticBox(origin,direction,box,nearest,distance,padding)){nearest=distance;found=true;}return false;});
        if(found)hit=nearest;return found;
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
            if (RayStaticBox(focus,direction,box,distance,hit,padding))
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
            return BoxCollision::CylinderIntersects(feet,radius,height,box);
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
        glm::vec3 movement(0);Translate(movement,axis,distance);
        Visit(sweep,[&](const StaticBox& box) {
            const float candidate=distance*BoxCollision::SweepCylinder(feet,radius,height,box,movement);
            allowed=distance>0?(std::min)(allowed,candidate):(std::max)(allowed,candidate);
            return false;
        });
        if(axis!=1 && allowed!=distance)allowed=std::copysign((std::max)(0.f,std::abs(allowed)-.0001f),allowed);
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
        const auto body=Bounds(feet-glm::vec3(0,.0001f,0),radius,.0002f);
        return Visit(body,[&](const StaticBox& box){return std::abs(feet.y-box.max.y)<=.0001f && BoxCollision::CylinderIntersects(feet-glm::vec3(0,.0001f,0),radius,.0002f,box);});
    }

    // Step onto real stair treads/curbs, only from a supported standing pose.
    // Each leg is swept so a step never teleports through a wall or low ceiling.
    void MoveWalkingAxis(glm::vec3& feet,float radius,float height,int axis,float distance,bool allowStep) const
    {
        const auto original=feet;
        const bool supported=allowStep&&IsSupported(original,radius,height);
        const bool blocked=MoveAxis(feet,radius,height,axis,distance);
        if(!blocked||!supported||std::abs(distance)<.000001f)return;
        auto raised=original;constexpr float rise=.28f;
        if(MoveAxis(raised,radius,height,1,rise))return;
        MoveAxis(raised,radius,height,axis,distance);
        MoveAxis(raised,radius,height,1,-rise-.03f);
        if(raised.y-original.y>rise+.001f||raised.y<original.y-.031f||
            !IsSupported(raised,radius,height)||!CanOccupy(raised,radius,height))return;
        if(std::abs(Component(raised,axis)-Component(original,axis))>
           std::abs(Component(feet,axis)-Component(original,axis))+.000001f)feet=raised;
    }

    // Preserve the supported step path, but use a full horizontal sweep when
    // world-axis movement jams against a rotated wall. Sliding follows the
    // actual contact plane instead of requiring X and Z to move independently.
    void MoveWalkingHorizontal(glm::vec3& feet,float radius,float height,glm::vec3 movement,bool allowStep) const
    {
        movement.y=0;
        const auto original=feet;
        const bool supported=allowStep&&IsSupported(original,radius,height);
        MoveWalkingAxis(feet,radius,height,0,movement.x,allowStep);
        MoveWalkingAxis(feet,radius,height,2,movement.z,allowStep);
        const float expected=glm::dot(movement,movement);
        auto progress=[&](const glm::vec3& p){return glm::dot(p-original,movement);};
        if(expected<1e-12f || progress(feet)>=expected-1e-9f)return;
        auto slide=[&](glm::vec3 position){
            auto remaining=movement;
            for(int pass=0;pass<4 && glm::dot(remaining,remaining)>1e-12f;++pass){
                const auto body=Bounds(position,radius,height),end=Bounds(position+remaining,radius,height);
                const StaticBox query{glm::min(body.min,end.min),glm::max(body.max,end.max)};
                float fraction=1;glm::vec3 normal(0);
                Visit(query,[&](const StaticBox& box){
                    glm::vec3 hitNormal(0);const float hit=BoxCollision::SweepCylinder(position,radius,height,box,remaining,&hitNormal);
                    if(hit<fraction){fraction=hit;normal=hitNormal;}return false;
                });
                if(fraction>=1){position+=remaining;break;}
                // A small gap keeps floating point contact from becoming an
                // overlap at city coordinates hundreds of metres from origin.
                const float advance=(std::max)(0.f,fraction-.0001f/glm::length(remaining));
                position+=remaining*advance;
                remaining*=1-advance;
                if(glm::dot(normal,normal)<.5f)break;
                position+=normal*.0001f;
                const float inward=glm::dot(remaining,normal);
                if(inward>=-1e-9f)break;
                remaining-=normal*inward;
            }
            return position;
        };
        auto followGround=[&](glm::vec3& p){
            const float oldGround=GroundHeight(original.x,original.z),ground=GroundHeight(p.x,p.z);
            if(ground>p.y || (std::abs(original.y-oldGround)<.01f && original.y-ground<=.35f)){
                if(ground-original.y>.35f)return false;
                p.y=ground;
            }
            return CanOccupy(p,radius,height);
        };
        auto candidate=slide(original);
        auto travelled=[&](const glm::vec3& p){const auto d=p-original;return d.x*d.x+d.z*d.z;};
        if(followGround(candidate)&&travelled(candidate)>travelled(feet)+1e-9f)feet=candidate;
        if(!supported)return;
        auto raised=original;constexpr float rise=.28f;
        if(MoveAxis(raised,radius,height,1,rise))return;
        raised=slide(raised);
        MoveAxis(raised,radius,height,1,-rise-.03f);
        if(raised.y-original.y>rise+.001f || raised.y<original.y-.031f ||
           !IsSupported(raised,radius,height)||!CanOccupy(raised,radius,height))return;
        if(progress(raised)>progress(feet)+1e-9f)feet=raised;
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
                glm::vec3 push(0);
                if(!BoxCollision::CylinderTranslation(feet,radius,height,box,push))return false;
                if(push.y==0 && glm::dot(push,push)>0)push+=glm::normalize(push)*.0001f;
                feet+=push;
                resolved = true;
                return false;
            });
            if (!resolved) break;
        }
    }
};
