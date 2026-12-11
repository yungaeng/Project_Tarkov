#pragma once
#include "../../Physics/CollisionWorld.h"
#include "../../Graphics/WorldGeometry.h"
#include "../Config/RaidConfig.h"
#include <array>
#include <vector>
#include <string>

// North is -Z. Positions use meters; RaidTerrain supplies the ground surface.
namespace IndustrialZone
{
    using WorldGeometry::Block;
    using WorldGeometry::Shape;
    struct Exit { const char* name; glm::vec3 position;float yaw=0;float radius=RaidConfig::ExtractRadius; };
    inline bool Contains(const Exit& exit,glm::vec3 position) {
        const auto delta=BoxCollision::Rotate(position-exit.position,-exit.yaw);
        return std::abs(delta.x)<=exit.radius && std::abs(delta.z)<=exit.radius && std::abs(delta.y)<2.f;
    }
    struct Poi { std::string type,id,prefab;glm::vec3 position{};float yaw=0; };
    struct Region { std::string id,kind;float minX=0,minZ=0,maxX=0,maxZ=0; };
    const std::vector<Poi>& Points();
    const std::vector<Region>& Regions();
    const Region* RegionAt(glm::vec3 position);
    const Poi& MainCheckpoint();
    const Poi* BuildingAt(glm::vec3 position);
    const Poi& SpawnAt(std::size_t index);
    const Poi& EnemySpawnAt(std::size_t index);
    inline glm::vec3 ToWorld(const Poi& poi,glm::vec3 local){return poi.position+BoxCollision::Rotate(local,poi.yaw);}
    inline glm::vec3 ToLocal(const Poi& poi,glm::vec3 world){return BoxCollision::Rotate(world-poi.position,-poi.yaw);}
    inline StaticBox CollisionBox(const Poi& poi,glm::vec3 center,glm::vec3 size){return BoxCollision::Make(ToWorld(poi,center),size,poi.yaw);}
    const std::vector<glm::vec3>& Spawns();
    const std::vector<Exit>& Exits();
    const std::vector<glm::vec3>& Buildings();
    const std::vector<glm::vec3>& Enemies();

    void Build(CollisionWorld& world, std::vector<Block>& blocks);
}
