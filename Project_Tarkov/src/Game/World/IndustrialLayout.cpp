#include "IndustrialZone.h"
#include "../../Core/AssetCatalog.h"
#include "../../Core/RuntimePaths.h"
#include <fstream>
#include <sstream>
#include <stdexcept>
#include <set>

namespace {
struct Layout {
    std::vector<IndustrialZone::Poi> points;
    std::vector<IndustrialZone::Region> regions;
    std::vector<glm::vec3> spawns,buildings,enemies;
    std::vector<IndustrialZone::Exit> exits;
};
const Layout& Data() {
    static const auto data=[] {
        Layout result;std::set<std::string> ids;
        std::ifstream input(RuntimePaths::Asset(AssetCatalog::IndustrialLocations));
        if(!input)throw std::runtime_error("Missing industrial locations.layout");
        std::string line;bool version=false;int checkpoints=0;
        while(std::getline(input,line)) {
            std::istringstream row(line);std::string tag,extra;
            if(!(row>>tag)||tag[0]=='#')continue;
            if(tag=="LAYOUT") {int v=0;if(version||!(row>>v)||v!=2||(row>>extra))throw std::runtime_error("Invalid LAYOUT header");version=true;continue;}
            if(!version)throw std::runtime_error("Missing LAYOUT 2 header");
            if(tag=="region") {
                IndustrialZone::Region r;
                if(!(row>>r.id>>r.kind>>r.minX>>r.minZ>>r.maxX>>r.maxZ)||(row>>extra)||
                    !std::isfinite(r.minX)||!std::isfinite(r.minZ)||!std::isfinite(r.maxX)||!std::isfinite(r.maxZ)||
                    r.minX>=r.maxX||r.minZ>=r.maxZ||!ids.insert("region/"+r.id).second ||
                    (r.kind!="commercial"&&r.kind!="residential"&&r.kind!="outskirts"&&r.kind!="military"&&r.kind!="forest"))
                    throw std::runtime_error("Invalid region: "+line);
                result.regions.push_back(std::move(r));continue;
            }
            IndustrialZone::Poi p;
            if(tag!="poi"||!(row>>p.type>>p.id>>p.position.x>>p.position.y>>p.position.z>>p.yaw)||
                !std::isfinite(p.position.x)||!std::isfinite(p.position.y)||!std::isfinite(p.position.z)||!std::isfinite(p.yaw)||
                !ids.insert("poi/"+p.id).second)throw std::runtime_error("Invalid POI: "+line);
            if(row>>p.prefab)if(row>>extra)throw std::runtime_error("Unexpected POI field: "+line);
            if(p.type=="spawn")result.spawns.push_back(p.position);
            else if(p.type=="exit")result.exits.push_back({nullptr,p.position,p.yaw,p.prefab=="indoor_exit"?2.5f:RaidConfig::ExtractRadius});
            else if(p.type=="enemy_spawn")result.enemies.push_back(p.position);
            else if(p.type=="building"||p.type=="power_plant"||p.type=="military_tent"){if(p.prefab!="facade_closed")result.buildings.push_back(p.position);}
            else if(p.type=="checkpoint_main")++checkpoints;
            else if(p.type!="checkpoint_minor")throw std::runtime_error("Unknown POI type: "+p.type);
            result.points.push_back(std::move(p));
        }
        if(result.spawns.empty()||result.exits.empty()||result.enemies.empty()||result.buildings.empty()||checkpoints!=1||result.regions.empty())
            throw std::runtime_error("Incomplete industrial layout");
        return result;
    }();return data;
}
}
namespace IndustrialZone {
const std::vector<Poi>& Points(){return Data().points;}
const std::vector<Region>& Regions(){return Data().regions;}
const Region* RegionAt(glm::vec3 p){for(const auto& r:Regions())if(p.x>=r.minX&&p.x<r.maxX&&p.z>=r.minZ&&p.z<r.maxZ)return &r;return nullptr;}
const Poi& MainCheckpoint(){for(const auto& p:Points())if(p.type=="checkpoint_main")return p;throw std::runtime_error("Missing checkpoint");}
const Poi* BuildingAt(glm::vec3 position){for(const auto& p:Points())if((p.type=="building"||p.type=="power_plant"||p.type=="military_tent")&&p.position==position)return &p;return nullptr;}
const Poi& SpawnAt(std::size_t index){for(const auto& p:Points())if(p.type=="spawn" && index--==0)return p;throw std::out_of_range("Spawn index");}
const Poi& EnemySpawnAt(std::size_t index){for(const auto& p:Points())if(p.type=="enemy_spawn" && index--==0)return p;throw std::out_of_range("Enemy spawn index");}
const std::vector<glm::vec3>& Spawns(){return Data().spawns;}
const std::vector<glm::vec3>& Buildings(){return Data().buildings;}
const std::vector<glm::vec3>& Enemies(){return Data().enemies;}
const std::vector<Exit>& Exits(){
    static const auto exits=[] {
        auto result=Data().exits;std::size_t i=0;
        for(const auto& p:Data().points)if(p.type=="exit")result[i++].name=p.id.c_str();
        return result;
    }();return exits;
}
}
