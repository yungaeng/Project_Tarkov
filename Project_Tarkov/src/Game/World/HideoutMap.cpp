#include "../Hideout/Hideout.h"
#include "../../Graphics/WorldGeometry.h"
#include "IndustrialDetails.h"
#include <algorithm>

#include "HideoutMap.h"
#include "CampLocations.h"
#include "HideoutLayout.h"
#include "HideoutStairGuards.h"
#include "HideoutEmergencyExit.h"
#include "SceneLights.h"
#include "../../Graphics/HideoutModels.h"
namespace HideoutMap {
void Build(CollisionWorld& world, std::vector<WorldGeometry::Batch>& batches,
    int availableRoomCount, std::uint32_t rescuedRoomMask, int activeBedRoom, bool includeScenery) {
    availableRoomCount=std::clamp(availableRoomCount,2,4);
    if (rescuedRoomMask==0 && availableRoomCount>Hideout::InitialRoomCount)
        rescuedRoomMask=(1u<<(availableRoomCount-Hideout::InitialRoomCount))-1u;
    for (int room=Hideout::InitialRoomCount;room<Hideout::HideoutRoomCount;++room)
        if (rescuedRoomMask&(1u<<(room-Hideout::InitialRoomCount)))
            availableRoomCount=(std::max)(availableRoomCount,room+1);
    world.Clear();
    std::vector<WorldGeometry::Block> blocks;
    // The terrace overlooks the raid map below; scenery has no hideout collision.
    if (includeScenery) {
        CollisionWorld sceneryWorld;
        IndustrialZone::Build(sceneryWorld, blocks);
        IndustrialZone::AddDetails(sceneryWorld, blocks);
        for (auto& block : blocks) block.center += CampLocations::raidToHideout;
    }
    const auto shellStart=blocks.size();
    HideoutLayout::AppendShell(rescuedRoomMask,world,blocks);
    const auto shellEnd=blocks.size();
    for(auto i=shellStart;i<shellEnd;++i) {
        auto& pane=blocks[i];
        if(pane.shape==WorldGeometry::Shape::Box && pane.size.z<.05f && pane.size.x>1.7f && pane.size.y>1.1f && pane.center.z<-7.8f) {
            pane.material=WorldGeometry::Material::Glass;pane.color={.65f,.74f,.78f};
        }
    }
    // Surround the playable apartment with repeated residential floors.
    // These copies are scenery and do not add inaccessible room interactions.
    for(int floor:{-3,-2,-1,1,2}) {
        for(auto i=shellStart;i<shellEnd;++i) {
            auto block=blocks[i];
            block.center.y+=floor*3.2f;
            blocks.push_back(block);
            if (floor>0 && block.shape==WorldGeometry::Shape::Box &&
                block.rotation==glm::vec3(0))
                world.AddCameraBox({block.center-block.size*.5f,block.center+block.size*.5f});
        }
    }
    for(int room=0;room<availableRoomCount;++room) {
        if(room>=Hideout::InitialRoomCount && !(rescuedRoomMask&(1u<<(room-Hideout::InitialRoomCount)))) continue;
        HideoutLayout::AppendFurniture(room,activeBedRoom!=-2 && room!=activeBedRoom,world,blocks);
    }
    auto lamp=[&](glm::vec3 position,float length) {
        blocks.push_back({position+glm::vec3(0,.055f,0),{length+.16f,.09f,.38f},{.22f,.25f,.24f},WorldGeometry::Shape::Box,glm::vec3(0),WorldGeometry::Material::Metal});
        blocks.push_back({position,{length,.025f,.25f},{1,.78f,.48f},WorldGeometry::Shape::Box,glm::vec3(0),WorldGeometry::Material::Emissive});
    };
    for(int room=0;room<4;++room) if(SceneLights::RoomLit(room,rescuedRoomMask))lamp(SceneLights::RoomLamp(room),1.15f);
    const auto corridorLampStart=blocks.size();
    for(int i=0;i<3;++i)lamp(SceneLights::CorridorLamp(i),.85f);
    const auto corridorLampEnd=blocks.size();
    // Exposed concrete switchback staircase beside the building's right wall.
    // The corridor entrance stays fixed beside room four.
    const glm::vec3 concrete(.48f,.47f,.41f),metal(.24f,.28f,.26f);
    auto box=[&](glm::vec3 center,glm::vec3 size,glm::vec3 color,float tilt=0.f) {
        WorldGeometry::Block block;
        block.center=center;block.size=size;block.color=color;block.rotation.x=tilt;
        blocks.push_back(block);
    };
    // Preserve the original flight locations; widen treads and their rails only.
    constexpr float flightWidth=1.62f;
    auto landing=[&](float z,float y,bool farEnd) {
        box({28.85f,y-.15f,z},{3.4f,.3f,1.2f},concrete);
        // Only the far exposed edge is fenced; flight mouths stay open.
        if(farEnd) {
            for(int post=0;post<=10;++post)
                box({27.2f+post*.33f,y+.5f,z-.58f},{.045f,1.f,.045f},metal);
            box({28.85f,y+1.02f,z-.58f},{3.4f,.055f,.055f},metal);
        }
        for(float x:{27.2f,30.5f}) {
            box({x,y+1.02f,z},{.055f,.055f,1.2f},metal);
            for(int post=0;post<=3;++post)
                box({x,y+.5f,z-.58f+post*.386f},{.045f,1.f,.045f},metal);
        }
    };
    constexpr int steps=12;
    constexpr float flight=4.2f,halfFloor=1.6f;
    for(int floor=-3;floor<=1;++floor) {
        const float y=floor*3.2f;
        landing(-5.f,y+halfFloor,true);

        for(int lane=0;lane<2;++lane) {
            const float x=lane==0?28.f:29.7f;
            const float direction=lane==0?-1.f:1.f;
            const float startZ=lane==0?-.2f:-4.4f;
            const float startY=lane==0?y:y+halfFloor;
            const float endY=startY+halfFloor;
            const float endZ=startZ+direction*flight;
            const float tilt=lane==0?20.85f:-20.85f;
            box({x,(startY+endY)*.5f-.14f,(startZ+endZ)*.5f},{flightWidth,.16f,4.49f},concrete,tilt);
            for(int step=0;step<steps;++step) {
                const float t=(step+.5f)/steps;
                const float z=startZ+direction*flight*t;
                const float height=startY+halfFloor*(step+1)/steps;
                box({x,height-.08f,z},{flightWidth,.16f,flight/steps+.015f},concrete);
                for(float side:{-flightWidth*.5f+.025f,flightWidth*.5f-.025f})
                    box({x+side,height+.45f,z},{.04f,.9f,.04f},metal);
            }
            for(float side:{-flightWidth*.5f+.025f,flightWidth*.5f-.025f})
                box({x+side,(startY+endY)*.5f+1.f,(startZ+endZ)*.5f},{.055f,.055f,4.49f},metal,tilt);
        }
    }

    // One continuous slab per floor joins the corridor and near landing.
    for(int floor=-3;floor<=2;++floor) {
        const float y=floor*3.2f;
        box({28.275f,y-.15f,1.9f},{4.55f,.3f,4.2f},concrete);
        // Upper landing slabs roof the exchange as well as the corridor.
        if(floor>0) world.AddCameraBox({{26.f,y-.3f,-.2f},{30.55f,y,4.f}});
        box({28.275f,y+.3f,4.f},{4.55f,.6f,.18f},concrete);
        box({28.275f,y+1.05f,4.f},{4.55f,.08f,.08f},metal);
        box({30.55f,y+.3f,1.9f},{.18f,.6f,4.2f},concrete);
        box({30.55f,y+1.05f,1.9f},{.08f,.08f,4.2f},metal);
        for(int post=0;post<=6;++post) {
            box({26.f+post*(4.55f/6.f),y+.8f,4.f},{.055f,.5f,.055f},metal);
            box({30.55f,y+.8f,-.2f+post*.7f},{.055f,.5f,.055f},metal);
        }
    }
    world.AddBox({{26.f,-.3f,-.2f},{30.55f,0.f,4.f}});
    world.AddBox({{26.f,0.f,3.95f},{30.65f,6.f,4.1f}});
    world.AddBox({{30.5f,0.f,-.2f},{30.65f,6.f,4.f}});
    // Invisible entrance barrier prevents walking or jumping onto the stairs.
    world.AddBox({{24.f,0.f,-.1f},{30.65f,6.f,1.1f}});
    // The restored top fence stands on the existing upper landing slab.
    world.AddBox({{26.f,6.1f,-.2f},{30.55f,6.4f,4.f}});
    const bool imported=HideoutModels::Available();
    const auto guardStart=blocks.size();
    if(imported) {
        // The imported stair flight ends here but omits its last landing.
        blocks.push_back({{28.275f,6.25f,1.9f},{4.55f,.3f,4.2f},concrete,
            WorldGeometry::Shape::Box,glm::vec3(0),WorldGeometry::Material::Concrete});
    }
    HideoutStairGuards::Append(world,blocks);
    const auto guardEnd=blocks.size();
    const auto emergencyStart=blocks.size();
    HideoutEmergencyExit::Append(world,blocks);
    if(imported) {
        // Keep gameplay collision/anchors, locked room doors and restored
        // exit/fences. Replace only their old apartment/stair visual proxies.
        std::vector<WorldGeometry::Block> visual(blocks.begin(),blocks.begin()+shellStart);
        for(auto i=shellStart;i<shellEnd;++i) {
            const auto& b=blocks[i];
            if(b.center.z==0 && std::abs(b.size.x-1.86f)<.01f && std::abs(b.size.y-2.5f)<.01f && b.size.z>.1f)
                visual.push_back(b);
        }
        visual.insert(visual.end(),blocks.begin()+emergencyStart,blocks.end());
        visual.insert(visual.end(),blocks.begin()+guardStart,blocks.begin()+guardEnd);
        visual.insert(visual.end(),blocks.begin()+corridorLampStart,blocks.begin()+corridorLampEnd);
        // Interaction props are authored independently of the apartment mesh.
        for(int room=0;room<availableRoomCount;++room) {
            std::vector<WorldGeometry::Block> props;CollisionWorld unused;
            HideoutLayout::AppendFurniture(room,true,unused,props);
            for(const auto& b:props)if(b.center.x>room*6.f+4.5f)visual.push_back(b);
        }
        WorldGeometry::Bake(visual,batches);
        HideoutModels::Append(batches,availableRoomCount,rescuedRoomMask,activeBedRoom);
    } else WorldGeometry::Bake(blocks,batches);
    world.BuildIndex();
}
}
