#include "UrbanScenery.h"
#include "../../Graphics/Renderer.h"
#include <algorithm>
#include <cmath>
#include <limits>
#include <glm/gtc/matrix_transform.hpp>
#include "IndustrialZone.h"
#include "SceneryLod.h"
#include "../../Core/RuntimePaths.h"
#include <fstream>
#include <sstream>
#include <set>
#include <stdexcept>

namespace {
using WorldGeometry::Block;
using WorldGeometry::Material;
using WorldGeometry::Shape;
struct DistrictDef {std::string id,kind;glm::vec3 center{0};float yaw=0;int seed=0;};

std::vector<Block> Geometry(const DistrictDef& def,int lod)
{
    std::vector<Block> blocks;
    auto add=[&](glm::vec3 center,glm::vec3 size,glm::vec3 color,Material material=Material::Concrete,Shape shape=Shape::Box) {
        Block block{def.center+BoxCollision::Rotate(center,def.yaw),size,color,shape,glm::vec3(0),material};
        block.worldYaw=def.yaw;blocks.push_back(block);
    };
    if(def.kind=="mountain") {
        add({0,26,0},{150,100+float(def.seed%4)*18,130},{.23f,.29f,.25f},Material::Ground,lod==2?Shape::Cone:Shape::Rock);
        if(lod==0)for(float side:{-1.f,1.f})add({side*45,18,16},{85,60,90},{.20f,.26f,.22f},Material::Ground,Shape::Rock);
        return blocks;
    }
    const bool homes=def.kind=="residential",horizon=def.kind=="skyline";
    if(!horizon && lod<2) {
        add({0,-.5f,0},{112,1,94},{.22f,.23f,.22f},Material::Asphalt);
        add({0,.08f,0},{92,.16f,72},{.45f,.43f,.38f});
        if(lod==0) {
            for(float side:{-1.f,1.f}) {
                add({0,.15f,side*38},{104,.18f,.8f},{.60f,.58f,.50f});
                for(int i=-4;i<=4;++i)add({i*10.f,.025f,side*43},{4,.03f,.16f},{.78f,.75f,.56f},Material::None);
                for(float x:{-45.f,45.f}) {
                    add({x,3,side*37},{.14f,6,.14f},{.19f,.23f,.22f},Material::Metal);
                    add({x,6,side*37},{2,.18f,.6f},{.86f,.72f,.39f},Material::Emissive);
                }
            }
        }
    }
    // Eight parcels per block; variation is stable across LODs and restarts.
    for(int parcel=0;parcel<8;++parcel) {
        const int variation=(def.seed*13+parcel*7)%5;
        const float x=-33.f+(parcel%4)*22.f,z=horizon?(parcel<4?-14.f:14.f):(parcel<4?-23.f:23.f);
        const float h=horizon?25.f+variation*9.f:homes?18.f+variation*3.f:8.f+variation*3.f;
        const float w=homes?18.f:17.f,d=horizon?19.f:21.f;
        const glm::vec3 color=homes?glm::vec3(.42f+variation*.015f,.40f,.34f):glm::vec3(.34f,.37f+variation*.012f,.37f);
        add({x,h*.5f,z},{w,h,d},color,homes?Material::Concrete:Material::Brick);
        if(lod==2)continue;
        add({x,h+.3f,z},{w+.6f,.6f,d+.6f},{.23f,.27f,.27f},Material::Metal);
        const int stride=lod==0?1:2;
        for(float side:{-1.f,1.f})for(int floor=1;floor<int(h/3);floor+=stride) {
            for(float window=-w*.5f+2;window<w*.5f-1;window+=lod==0?4.f:8.f) {
                add({x+window,floor*3.f,z+side*(d*.5f+.04f)},{2,1.4f,.06f},{.23f,.32f,.36f},Material::None);
                if(lod==0 && homes) {
                    add({x+window,floor*3.f-.75f,z+side*(d*.5f+.75f)},{2.5f,.14f,1.6f},{.40f,.39f,.34f});
                    add({x+window,floor*3.f-.3f,z+side*(d*.5f+1.5f)},{2.5f,.6f,.06f},{.24f,.27f,.26f},Material::Metal);
                }
            }
        }
        if(lod==0) {
            if(!homes && !horizon) {
                const float side=parcel<4?-1.f:1.f;
                add({x,2.8f,z+side*(d*.5f+1)},{w,.22f,2.2f},{.38f,.31f,.21f},Material::Canvas);
                add({x,3.6f,z+side*(d*.5f+.08f)},{w*.75f,.8f,.12f},{.61f,.54f,.32f},Material::None);
                add({x,1.4f,z+side*(d*.5f+.04f)},{w*.7f,2.3f,.08f},{.24f,.32f,.34f},Material::None);
            }
            add({x+3,h+1,z},{3,1.4f,2},{.24f,.28f,.28f},Material::Metal);
        }
    }
    return blocks;
}
}

int UrbanScenery::SelectLod(float distance,int previous)
{
    // Hysteresis keeps small camera movements from repeatedly rebuilding views.
    return SceneryLod::Select(distance,previous);
}

void UrbanScenery::Build()
{
    std::ifstream input(RuntimePaths::Asset("Maps/IndustrialZone/city.layout"));std::string tag,line;
    int version=0;if(!(input>>tag>>version)||tag!="CITY"||version!=1)throw std::runtime_error("Invalid city.layout header");
    std::set<std::string> ids;districts.clear();std::getline(input,line);
    while(std::getline(input,line)) {
        std::istringstream row(line);DistrictDef def;std::string extra;
        if(!(row>>tag)||tag[0]=='#')continue;
        if(tag!="block"||!(row>>def.id>>def.kind>>def.center.x>>def.center.z>>def.yaw>>def.seed)||(row>>extra)||
            !std::isfinite(def.center.x)||!std::isfinite(def.center.z)||!std::isfinite(def.yaw)||def.seed<0||def.seed>10000||
            !ids.insert(def.id).second ||
            (def.kind!="commercial" && def.kind!="residential" && def.kind!="skyline" && def.kind!="mountain"))
            throw std::runtime_error("Invalid city block: "+line);
        const float extent=def.kind=="mountain"?130.f:80.f;
        if(std::abs(def.center.x)-extent<RaidConfig::MapWidth*.5f+1 && std::abs(def.center.z)-extent<RaidConfig::MapLength*.5f+1)
            throw std::runtime_error("Scenery district overlaps playable raid: "+def.id);
        District district;district.center=def.center;
        district.low=glm::vec3((std::numeric_limits<float>::max)());district.high=-district.low;
        for(int lod=0;lod<3;++lod) {
            WorldGeometry::Bake(Geometry(def,lod),district.lod[lod]);
            for(const auto& batch:district.lod[lod]){district.low=glm::min(district.low,batch.low);district.high=glm::max(district.high,batch.high);}
        }
        districts.push_back(std::move(district));
    }
    // An empty scenery list is intentional when authored terrain supplies the skyline.
}
void UrbanScenery::Prepare(WorldMaterials& materials){for(auto& district:districts)for(auto& lod:district.lod)materials.Prepare(lod);}
void UrbanScenery::Render(WorldMaterials& materials,Shader& shader,Camera& camera,float width,float height,glm::vec3 offset)
{
    const auto model=glm::translate(glm::mat4(1),offset);
    for(auto& district:districts) {
        if(!Renderer::IsVisible(district.low,district.high,model))continue;
        const float distance=glm::length(glm::vec2(camera.position.x-offset.x-district.center.x,camera.position.z-offset.z-district.center.z));
        if(distance>980)continue;
        district.previousLod=SelectLod(distance,district.previousLod);
        materials.Render(district.lod[district.previousLod],shader,camera,width,height,offset);
    }
}
