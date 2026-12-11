#include "Game/World/IndustrialZone.h"
#include "Game/World/CoastalCity.h"
#include "Game/Character/Character.h"
#include "Game/Raid/EndingPath.h"
#include "Core/RuntimePaths.h"
#include <iostream>
#include <stdexcept>

static void Check(bool ok,const std::string& text){if(!ok)throw std::runtime_error(text);}
static void Move(Character& c,glm::vec3 dir,float seconds){c.SetMovement(dir,2);for(int i=0;i<int(seconds*120);++i)c.Update(1.f/120);c.StopMovement();}
int main(){try{
    CollisionWorld world;std::vector<WorldGeometry::Block> blocks;CoastalCity::Build(world,blocks);CoastalCity::AddDetails(world,blocks);world.BuildIndex();
    int slopes=0;
    for(int z=-325;z<260&&slopes<20;z+=12)for(int x=-230;x<230&&slopes<20;x+=12) {
        glm::vec3 start(float(x),world.GroundHeight(float(x),float(z)),float(z)),end=start+glm::vec3(5,0,0);end.y=world.GroundHeight(end.x,end.z);
        if(start.y<.5f||end.y-start.y<.7f||end.y-start.y>2.5f)continue;
        bool clear=true;for(int k=0;k<=50;++k){auto p=start+glm::vec3(k*.1f,0,0);p.y=world.GroundHeight(p.x,p.z);if(!world.CanOccupy(p,.35f,1.8f)){clear=false;break;}}
        if(!clear)continue;
        Character walker;walker.SetCollisionWorld(&world);walker.position=start;walker.Update(.1f);Move(walker,{1,0,0},2.5f);
        Check(glm::length(glm::vec2(walker.position.x-end.x,walker.position.z-end.z))<.05f&&std::abs(walker.position.y-world.GroundHeight(walker.position.x,walker.position.z))<.01f,"foothill walking/support");++slopes;
    }
    Check(slopes>=10,"not enough traversable uphill probes");std::cout<<"PASS "<<slopes<<" uphill walking probes\n";
    int tents=0;
    for(const auto& p:IndustrialZone::Points())if(p.prefab.find("military_tent_")==0){
        for(float side:{-1.f,1.f}){
            Character c;c.SetCollisionWorld(&world);c.position=IndustrialZone::ToWorld(p,{0,0,side*7.4f});c.Update(.1f);
            Move(c,BoxCollision::Rotate({0,0,-side},p.yaw),1.6f);
            auto q=IndustrialZone::ToLocal(p,c.position);Check(side*q.z<5,"tent entrance blocked "+p.id);}
        ++tents;
    }
    Check(tents==6,"tent test coverage");std::cout<<"PASS 12 tent entrances\n";
    int houses=0,doors=0;
    for(const auto& w:CoastalCity::WalkIns())if(w.type==3){
        IndustrialZone::Poi p;p.position=w.position;p.yaw=w.yaw;Character c;c.SetCollisionWorld(&world);c.position=IndustrialZone::ToWorld(p,{-.72f,.18f,2.2f});c.Update(.1f);
        for(float floor:{.18f,3.58f})for(float z:{-4.2f,1.2f})for(float side:{-1.f,1.f})for(float direction:{-1.f,1.f})for(float offset:{-.2f,0.f,.2f}){
            Character visitor;visitor.SetCollisionWorld(&world);visitor.position=IndustrialZone::ToWorld(p,{side*1.6f-direction*1.2f,floor,z+offset});visitor.Update(.1f);
            Move(visitor,BoxCollision::Rotate({direction,0,0},w.yaw),1.2f);
            auto q=IndustrialZone::ToLocal(p,visitor.position);
            Check(direction*(q.x-side*1.6f)>.8f,"room doorway blocked "+w.id+" floor="+std::to_string(floor)+" z="+std::to_string(z)+" side="+std::to_string(side)+" x="+std::to_string(q.x));++doors;
        }
        Move(c,BoxCollision::Rotate({0,0,1},w.yaw),2.05f);auto q=IndustrialZone::ToLocal(p,c.position);std::cout<<w.id<<" first "<<q.x<<","<<q.y<<","<<q.z<<'\n';Check(q.y>1.7&&q.z>5.8,"flight 1");
        c.position=IndustrialZone::ToWorld(p,{-.72f,1.88f,6.2f});c.Update(.02f);Move(c,BoxCollision::Rotate({1,0,0},w.yaw),.72f);Move(c,BoxCollision::Rotate({0,0,-1},w.yaw),2.05f);q=IndustrialZone::ToLocal(p,c.position);std::cout<<"second "<<q.x<<","<<q.y<<","<<q.z<<'\n';Check(q.y>3.5&&q.z<2.5,"flight 2");++houses;
    }
    auto gate=IndustrialZone::MainCheckpoint();EndingPath route;route.Load(RuntimePaths::Asset("Maps/IndustrialZone/checkpoint.route"),gate,[&](float x,float z){return world.GroundHeight(x,z);});Character actor;actor.SetCollisionWorld(&world);actor.position=IndustrialZone::ToWorld(gate,{0,0,2});actor.position.y=world.GroundHeight(actor.position.x,actor.position.z);actor.Update(.1f);
    for(int i=0;i<6000&&!route.Complete();++i){while(route.Arrive(actor.position)){}if(route.Complete())break;auto delta=route.Target()-actor.position;delta.y=0;actor.SetMovement(delta,(std::min)(2.f,glm::length(delta)*60));actor.Update(1.f/60);}
    auto end=IndustrialZone::ToLocal(gate,actor.position);std::cout<<"ending "<<end.x<<","<<end.y<<","<<end.z<<'\n';Check(route.Complete(),"ending route blocked");
    for(auto p:IndustrialZone::Spawns())Check(world.CanOccupy(p,.35f,1.8f),"blocked spawn");
    for(auto p:IndustrialZone::Enemies()){p.y=world.GroundHeight(p.x,p.z);Check(world.CanOccupy(p,.35f,1.8f),"blocked scav "+std::to_string(p.x)+","+std::to_string(p.z));}
    std::cout<<"PASS "<<houses<<" houses, "<<doors<<" room doorway traversals and ending route\n";return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
