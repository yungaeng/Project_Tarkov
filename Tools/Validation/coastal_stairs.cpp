#include "Game/World/CoastalCity.h"
#include "Game/World/IndustrialZone.h"
#include "Game/Character/Character.h"
#include <iostream>
#include <fstream>
#include <stdexcept>

static bool WalkTo(Character& actor,const IndustrialZone::Poi& house,glm::vec3 local,float speed){
    const auto target=IndustrialZone::ToWorld(house,local);
    for(int i=0;i<900;++i){
        auto direction=target-actor.position;direction.y=0;
        if(glm::length(direction)<.015f){actor.StopMovement();return true;}
        actor.SetMovement(direction,(std::min)(speed,glm::length(direction)*120));actor.Update(1.f/120);
    }
    actor.StopMovement();return false;
}
int main(){try{
    CollisionWorld world;std::vector<WorldGeometry::Block> blocks;CoastalCity::Build(world,blocks);world.BuildIndex();
    int passed=0,failed=0;
    for(const auto& w:CoastalCity::WalkIns())if(w.type==3){
        IndustrialZone::Poi house;house.position=w.position;house.yaw=w.yaw;
        if(world.CanOccupy(IndustrialZone::ToWorld(house,{0,.18f,9}),.35f,1.8f))throw std::runtime_error("rear entry still open "+w.id);
        Character arrival;arrival.SetCollisionWorld(&world);arrival.position=IndustrialZone::ToWorld(house,{0,0,-10.5f});arrival.Update(.1f);
        if(!WalkTo(arrival,house,{0,.18f,-7.5f},2.5f))throw std::runtime_error("front entry blocked "+w.id);
        for(bool crouch:{false,true})for(float offset:{-.2f,0.f,.2f}){
            Character actor;actor.SetCollisionWorld(&world);actor.SetCrouching(crouch);
            actor.position=IndustrialZone::ToWorld(house,{-.72f+offset,.18f,2.1f});actor.Update(.1f);
            const glm::vec3 route[]={{-.72f+offset,1.88f,6.1f},{.72f+offset,1.88f,6.1f},{.72f+offset,3.58f,1.6f},
                {.72f+offset,1.88f,6.1f},{-.72f+offset,1.88f,6.1f},{-.72f+offset,.18f,2.1f}};
            bool ok=true;int segment=0;
            for(const auto& point:route){
                if(!WalkTo(actor,house,point,crouch?2.5f:4.2f)){ok=false;break;}
                if(segment==2&&actor.position.y<3.5f){ok=false;break;}++segment;
            }
            actor.StopMovement();actor.Update(.3f);
            auto local=IndustrialZone::ToLocal(house,actor.position);
            if(ok&&std::abs(local.y-.18f)<.03f)++passed;
            else{++failed;std::cout<<"STUCK "<<w.id<<" crouch="<<crouch<<" offset="<<offset<<" segment="<<segment<<" local="<<local.x<<","<<local.y<<","<<local.z<<'\n';}
        }
    }
    const bool ok=failed==0&&passed==114;
    std::ofstream report(".build/coastal-city-20261211/stairs-validation.json");
    report<<"{\"passed\":"<<(ok?"true":"false")<<",\"roundTrips\":"<<passed<<",\"failed\":"<<failed<<",\"houses\":19,\"stances\":[\"standing\",\"crouched\"],\"lateralOffsetsMeters\":[-0.2,0,0.2]}\n";
    std::cout<<"stair round trips passed="<<passed<<" failed="<<failed<<'\n';return ok?0:1;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
