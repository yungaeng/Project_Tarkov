#include "Game/World/CoastalCity.h"
#include "Game/World/IndustrialZone.h"
#include "Game/Character/Character.h"
#include <iostream>
#include <fstream>
#include <stdexcept>

static bool WalkTo(Character& actor,glm::vec3 target){
    for(int i=0;i<1200;++i){
        auto direction=target-actor.position;direction.y=0;
        if(glm::length(direction)<.04f){actor.StopMovement();return true;}
        actor.SetMovement(direction,(std::min)(2.5f,glm::length(direction)*120));actor.Update(1.f/120);
    }
    actor.StopMovement();return false;
}
int main(){try{
    for(float yaw:{0.f,23.f,45.f,90.f,137.f}){
        CollisionWorld thin;thin.SetGroundSampler([](float,float){return 0.f;});
        thin.AddBox(BoxCollision::Make({0,1,0},{10,2,.04f},yaw));thin.BuildIndex();
        auto feet=BoxCollision::Rotate({0,0,-2},yaw);
        thin.MoveWalkingHorizontal(feet,.35f,1.8f,BoxCollision::Rotate({0,0,8},yaw),true);
        auto local=BoxCollision::Rotate(feet,-yaw);
        if(local.z>-.36f || !thin.CanOccupy(feet,.35f,1.8f))throw std::runtime_error("thin wall tunnelling");
        // A round footprint fits this 0.8m opening at every wall angle.
        CollisionWorld doorway;doorway.SetGroundSampler([](float,float){return 0.f;});
        for(float side:{-1.f,1.f})doorway.AddBox(BoxCollision::Make(BoxCollision::Rotate({side*2.2f,1,0},yaw),{3.6f,2,.2f},yaw));
        doorway.BuildIndex();Character walker;walker.SetCollisionWorld(&doorway);walker.position=BoxCollision::Rotate({0,0,-1.5f},yaw);walker.Update(.1f);
        if(!WalkTo(walker,BoxCollision::Rotate({0,0,1.5f},yaw)))throw std::runtime_error("round footprint doorway");
    }
    CollisionWorld world;std::vector<WorldGeometry::Block> blocks;CoastalCity::Build(world,blocks);world.BuildIndex();
    int passed=0,failed=0;
    for(const auto& w:CoastalCity::WalkIns()){
        const bool house=w.type==3;
        if(!house&&w.id.find("shop_lobby_")!=0)continue;
        IndustrialZone::Poi p;p.position=w.position;p.yaw=w.yaw;
        const float depth=(house?9.f:8.f)*w.scale;
        for(float end:{-1.f,1.f}){
            if(house&&end>0)continue;
            const float half=(house||end>0?1.2f:2.f)*w.scale;
            for(bool crouch:{false,true})for(float side:{-1.f,1.f})for(float reach:{.4f,1.f}){
                Character actor;actor.SetCollisionWorld(&world);actor.SetCrouching(crouch);
                actor.position=IndustrialZone::ToWorld(p,{side*(half+reach),0,end*(depth+.8f)});actor.Update(.1f);
                auto target=IndustrialZone::ToWorld(p,{0,w.floorHeight,end*(depth-1.6f)});
                bool ok=WalkTo(actor,target);
                // House partitions continue to the facade: leave their narrow
                // central hallway before turning toward the exterior wall.
                if(ok&&house)ok=WalkTo(actor,IndustrialZone::ToWorld(p,{0,0,end*(depth+.8f)}));
                if(ok){target=IndustrialZone::ToWorld(p,{side*(std::max)(0.f,half-.5f),0,end*(depth+.8f)});ok=WalkTo(actor,target);}
                if(ok)ok=WalkTo(actor,IndustrialZone::ToWorld(p,{side*(half+reach),0,end*(depth+.8f)}));
                if(ok)++passed;else{
                    ++failed;const auto local=IndustrialZone::ToLocal(p,actor.position);
                    if(failed<25)std::cout<<"STUCK "<<w.id<<" end="<<end<<" crouch="<<crouch<<" side="<<side<<" reach="<<reach<<" local="<<local.x<<","<<local.y<<","<<local.z<<'\n';

                }
            }
        }
    }
    const bool ok=passed>100&&failed==0;
    std::ofstream report(".build/coastal-city-20261211/doors-validation.json");report<<"{\"passed\":"<<(ok?"true":"false")<<",\"roundTrips\":"<<passed<<",\"failed\":"<<failed<<"}\n";
    std::cout<<"angled doorway round trips passed="<<passed<<" failed="<<failed<<'\n';return ok?0:1;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
