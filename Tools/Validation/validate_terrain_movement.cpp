#include "Game/World/RaidTerrain.h"
#include "Game/Character/Character.h"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>

static void Check(bool ok,const char* message){if(!ok)throw std::runtime_error(message);}
int main(){
 try {
  CollisionWorld world;world.SetGroundSampler(RaidTerrain::Height);
  std::filesystem::create_directories(".build/character-backlog-20261202");
  std::ofstream report(".build/character-backlog-20261202/terrain.csv");
  report<<"start_x,start_z,height,moved_metres,landed_y,ray_error\n";
  std::vector<glm::vec3> starts;
  for(int x=-190;x<=190&&starts.size()<3;x+=10)for(int z=-190;z<=190&&starts.size()<3;z+=10){
   const float height=world.GroundHeight(float(x),float(z));
   const float slope=std::abs(world.GroundHeight(float(x),float(z+1))-height);
   const glm::vec3 candidate(float(x),0,float(z));
   if(height>1.f&&slope>.03f&&std::none_of(starts.begin(),starts.end(),[&](auto p){return glm::length(p-candidate)<90.f;}))starts.push_back(candidate);
  }
  Check(starts.size()==3,"three sloped terrain probes not found");
  for(const auto start:starts){
   Character body;body.SetCollisionWorld(&world);body.position=start;
   body.position.y=world.GroundHeight(start.x,start.z);const float initialHeight=body.position.y;
   Check(std::isfinite(initialHeight),"invalid initial terrain height");
   body.SetMovement({.3f,0,1},3.f);
   for(int frame=0;frame<150;++frame){
    body.Update(1.f/60);
    const float ground=world.GroundHeight(body.position.x,body.position.z);
    Check(std::isfinite(ground)&&body.position.y>=ground-.001f,"actor below terrain");
   }
   const float moved=glm::length(glm::vec2(body.position.x-start.x,body.position.z-start.z));
   Check(moved>.5f,"terrain traversal blocked");body.StopMovement();
   for(int frame=0;frame<60;++frame)body.Update(1.f/60);
   Check(body.Jump(),"terrain jump rejected");
   for(int frame=0;frame<180;++frame)body.Update(1.f/60);
   Check(body.IsGrounded(),"terrain landing failed");
   const float ground=world.GroundHeight(body.position.x,body.position.z);float hit=0;
   Check(world.RayGround(body.position+glm::vec3(0,3,0),{0,-1,0},10,hit),"terrain ray missed");
   const float error=std::abs(3-hit);
   Check(error<.002f&&std::abs(body.position.y-ground)<.002f,"terrain ray/landing mismatch");
   report<<start.x<<','<<start.z<<','<<initialHeight<<','<<moved<<','<<body.position.y<<','<<error<<'\n';
  }
  std::cout<<"Terrain physics passed: three real height-field locations, traversal, jump, landing and ground ray. Visual foot contact not evaluated.\n";
 }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
