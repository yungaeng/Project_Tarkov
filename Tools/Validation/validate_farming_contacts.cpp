// Production CharacterVisual / OpenGL integration fixture. Never loads a save.
#include "Animation/SkeletalAnimation.h"
#include "Animation/FarmingContact.h"
#include <array>
#include <functional>
#include <memory>
#include <string>
#include <vector>
#include "Animation/CharacterVisual.h"
#include "Game/Character/Character.h"
#include "Graphics/Renderer.h"
#include "Core/RuntimePaths.h"
#include "Physics/CollisionWorld.h"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include <stb_image_write.h>
static constexpr int W=1000,H=800;
static void Require(bool value,const char* message){if(!value)throw std::runtime_error(message);}
struct CoastalCityValidation {
static glm::vec3 World(CharacterVisual& v,Character& c,const char* node){return glm::vec3(v.ModelMatrix(c)*glm::vec4(v.animation.NodePosition(node),1));}
static float Bottom(CharacterVisual& v,Character& c,const char* joint=nullptr){
 const auto model=v.ModelMatrix(c);auto anchor=joint?World(v,c,joint):glm::vec3(0);float result=1e9f;
 for(const auto& vertex:v.animation.Vertices()){
  const auto p=glm::vec3(model*glm::vec4(vertex.position.x,vertex.position.y,vertex.position.z,1));
  Require(std::isfinite(p.x)&&std::isfinite(p.y)&&std::isfinite(p.z),"nonfinite skin");
  if(!joint||(std::abs(p.x-anchor.x)<.14f&&std::abs(p.z-anchor.z)<.16f&&std::abs(p.y-anchor.y)<.18f))result=(std::min)(result,p.y);
 }return result;
}
static int Run(int argc,char** argv){
 const auto out=std::filesystem::absolute(argc>1?argv[1]:".build/farming-contacts-20261212/runtime");std::filesystem::create_directories(out);
 _putenv_s("TARKOV_SAVE_ROOT",(out/"isolated-save").string().c_str());
 Require(glfwInit(),"GLFW init");glfwWindowHint(GLFW_VISIBLE,GLFW_FALSE);glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR,3);glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR,3);glfwWindowHint(GLFW_OPENGL_PROFILE,GLFW_OPENGL_CORE_PROFILE);
 auto* window=glfwCreateWindow(W,H,"Farming contact integration",nullptr,nullptr);Require(window!=nullptr,"window");glfwMakeContextCurrent(window);Require(gladLoadGLLoader((GLADloadproc)glfwGetProcAddress),"GL loader");
 int failures=0,cases=0,captures=0,frames=0;
 const bool quick=argc>2&&std::string(argv[2])=="quick";
 const bool floorOnly=argc>2&&std::string(argv[2])=="floor";
 const bool restOnly=argc>2&&std::string(argv[2])=="rest";
 try{
 Renderer::Init();Shader shader;Require(shader.LoadFromFile("Shaders/cube.vs","Shaders/cube.fs"),"shader");Mesh cube;cube.CreateCube();
 std::ofstream graphics(out/"graphics.txt");graphics<<glGetString(GL_VENDOR)<<'\n'<<glGetString(GL_RENDERER)<<'\n'<<glGetString(GL_VERSION)<<'\n';
 std::ofstream csv(out/"metrics.csv");csv<<"actor,target,scenario,fit,hand_error_m,support_drift_m,actor_bottom_m,target_bottom_m,knee_bottom_m,foot_bottom_m,gl_error,pass\n";
 const char* roles[]={"GoldenMerchant","FacilitiesEngineer","KoreanSurvivor"};CharacterVisualState living;living.hasWeapon=living.equipped=false;
 auto init=[&](CharacterVisual& v,Character& c,int role){c.rotation.y=0;c.clothingMask=ClothingBit(ItemType::Shirt)|ClothingBit(ItemType::Trousers)|ClothingBit(ItemType::Boots);v.Init(role==1?PlayerAppearance::Female:PlayerAppearance::Male,std::string("Models/Player/")+roles[role]+"/");};
 auto capture=[&](CharacterVisual& actor,Character& body,CharacterVisual* other,Character* target,bool bed,const std::string& label,int view){
  Camera cam;auto center=other?(World(actor,body,"Hips")+World(*other,*target,"Hips"))*.5f:World(actor,body,"Hips");center.y=bed?.9f:.65f;
  const glm::vec3 offsets[]={{2.8f,1.8f,3.3f},{3.4f,.8f,0},{0,2.8f,-3.2f}};cam.position=center+offsets[view];cam.front=glm::normalize(center-cam.position);cam.fieldOfView=48;
  Renderer::BeginFrame();glViewport(0,0,W,H);Renderer::PrepareFrame(shader,cam,W,H);
  Renderer::Draw(shader,cube,cam,glm::scale(glm::translate(glm::mat4(1),{0,-.04f,0}),{8,.08f,8}),W,H,{.25f,.3f,.3f});
  if(bed)Renderer::Draw(shader,cube,cam,glm::scale(glm::translate(glm::mat4(1),{0,.58f,0}),{1.38f,.18f,2.06f}),W,H,{.5f,.48f,.44f});
  if(other)other->Render(*target,shader,cam,W,H,{1,1,1},false);actor.Render(body,shader,cam,W,H,{1,1,1},false);glFinish();
  std::vector<unsigned char> pixels(W*H*3);glReadPixels(0,0,W,H,GL_RGB,GL_UNSIGNED_BYTE,pixels.data());stbi_flip_vertically_on_write(1);Require(stbi_write_png((out/(label+"-"+std::to_string(view)+".png")).string().c_str(),W,H,3,pixels.data(),W*3)!=0,"capture");++captures;
 };
 for(int a=0;a<(quick?1:3);++a){
  if(!restOnly){Character body;CharacterVisual visual;init(visual,body,a);body.SetLooting(true);visual.SetHideoutKneelPose(true);visual.Update(0,body,living);
   std::ofstream pose(out/(std::string(roles[a])+"-half-kneel-local.txt"));pose.precision(9);
   for(const auto& matrix:visual.animation.LocalPose()){for(int r=0;r<4;++r)for(int c=0;c<4;++c)pose<<matrix[r][c]<<' ';pose<<'\n';}
   const float knee=Bottom(visual,body,"LeftLeg"),foot=Bottom(visual,body,"RightFoot"),bottom=Bottom(visual,body);const auto supports=visual.FarmingSupports(body);float drift=0;
   for(int f=0;f<180;++f){visual.Update(1.f/60,body,living);const auto now=visual.FarmingSupports(body);for(int i=0;i<4;++i)drift=(std::max)(drift,glm::length(now[i]-supports[i]));++frames;}
   for(int view=0;view<3;++view)capture(visual,body,nullptr,nullptr,false,std::string(roles[a])+"-half-kneel",view);
   const auto error=glGetError();const bool ok=std::abs(knee-foot)<.01f&&std::abs(knee-.005f)<.02f&&bottom>=-.005f&&drift<.001f&&error==0;
   csv<<roles[a]<<",none,half-kneel,1,0,"<<drift<<','<<bottom<<",0,"<<knee<<','<<foot<<','<<error<<','<<ok<<std::endl;++cases;if(!ok)++failures;std::cout<<roles[a]<<" half-kneel knee="<<knee<<" foot="<<foot<<" ok="<<ok<<std::endl;
  }
  if(!floorOnly){Character body;CharacterVisual visual;init(visual,body,a);visual.SetHideoutBedPose(true,.67f,{0,.67f,0});visual.Update(0,body,living);float bottom=1e9f,drift=0;const auto initial=World(visual,body,"Hips");
   for(int f=0;f<180;++f){visual.Update(1.f/60,body,living);bottom=(std::min)(bottom,Bottom(visual,body));drift=(std::max)(drift,glm::length(World(visual,body,"Hips")-initial));++frames;}
   for(int view=0;view<3;++view)capture(visual,body,nullptr,nullptr,true,std::string(roles[a])+"-bed-rest",view);
   const auto error=glGetError();const bool ok=std::abs(bottom-.67f)<.002f&&drift<.001f&&error==0;csv<<roles[a]<<",none,bed-rest,1,0,"<<drift<<','<<bottom<<",0,0,0,"<<error<<','<<ok<<std::endl;++cases;if(!ok)++failures;std::cout<<roles[a]<<" bed-rest bottom="<<bottom<<" ok="<<ok<<std::endl;
  }
  if(restOnly)continue;
  for(int b=0;b<(quick?1:3);++b)for(int scene=-1;scene<(floorOnly?0:4);++scene){
   Character body,target;CharacterVisual actor,other;init(actor,body,a);init(other,target,b);const bool bed=scene>=0;const float support=bed?.67f:0.f;
   target.position={0,support,0};CharacterVisualState dead=living;dead.dead=scene!=1;dead.scriptedCorpsePose=scene!=1;
   other.SetRoomTwoLootPose(scene==1?1:scene>=2?scene+3:0);
   if(scene==1){target.position.z-=.25f;target.rotation.y=180;}
   other.Update(scene<=0?10.f:0.f,target,dead);if(scene<=0)other.CenterDeathPoseOnSurface(target,{0,support,0});
   body.SetLooting(true);
   if(scene>=1){body.position={0,support,scene==1?.1f:0};body.rotation.y=180;actor.SetRoomTwoLootPose(scene+1);actor.Update(0,body,living);if(scene==1)actor.FitRoomTwoLootHands(body,target,other);}
   else{body.position=actor.FitLootPose(body,target,other,[](const glm::vec3&,float,const std::array<glm::vec3,4>&){return true;},180,support);body.rotation.y=actor.FittedLootYaw();actor.Update(0,body,living);}
   const auto origin=body.position;const auto initialSupports=actor.FarmingSupports(body);
   const auto supported=[&](const glm::vec3& candidate){if(!bed)return true;const auto shift=candidate-origin;for(auto p:initialSupports){p+=shift;if(std::abs(p.x)>.69f||std::abs(p.z)>1.03f)return false;}return true;};
   bool fit=actor.BeginFarmingPair(body,target,other,supported,!bed);
   // RaidScene retries both sides and the opposite end before rejecting loot.
   if(!bed&&!fit)for(float approach:{90.f,-90.f,0.f,135.f,-135.f,45.f,-45.f}){
    body.position=actor.FitLootPose(body,target,other,[](const glm::vec3&,float,const std::array<glm::vec3,4>&){return true;},approach,support);body.rotation.y=actor.FittedLootYaw();actor.Update(0,body,living);
    if(actor.BeginFarmingPair(body,target,other,{},true)){fit=true;break;}
   }
   float handError=0,drift=0,minActor=1e9f,minTarget=1e9f;const auto planted=actor.FarmingSupports(body);
   for(int f=0;f<240;++f){
    other.Update(1.f/60,target,dead);actor.Update(1.f/60,body,living);actor.UpdateFarmingPair(body,target,other);++frames;
    const auto now=actor.FarmingSupports(body);for(int i=0;i<4;++i)drift=(std::max)(drift,glm::length(now[i]-planted[i]));
    const auto targetModel=other.ModelMatrix(target);const auto normal=glm::transpose(glm::inverse(glm::mat3(targetModel)));
    for(int i=0;i<2;++i){const auto expected=glm::vec3(targetModel*glm::vec4(actor.farmingGrips[i],1))+FarmingContact::Unit(normal*actor.farmingGripNormals[i])*.02f;const auto wrist=World(actor,body,i==0?"RightHand":"LeftHand");const float distance=glm::length(wrist-expected);if(distance>handError+.03f)std::cout<<"HAND "<<roles[a]<<"/"<<roles[b]<<" scene="<<scene<<" frame="<<f<<" side="<<i<<" wrist="<<wrist.x<<","<<wrist.y<<","<<wrist.z<<" target="<<expected.x<<","<<expected.y<<","<<expected.z<<std::endl;handError=(std::max)(handError,distance);}
    if(f%30==0){minActor=(std::min)(minActor,Bottom(actor,body));minTarget=(std::min)(minTarget,Bottom(other,target));}
   }
   const auto label=std::string(roles[a])+"-"+roles[b]+"-"+(bed?"bed-"+std::to_string(scene+1):"corpse");
   for(int view=0;view<3;++view)capture(actor,body,&other,&target,bed,label,view);
   const auto error=glGetError();const bool ok=fit&&handError<.035f&&drift<.002f&&minActor>support-.025f&&minTarget>support-.025f&&minActor<support+.025f&&minTarget<support+.025f&&error==0;
   csv<<roles[a]<<','<<roles[b]<<','<<(bed?"bed-"+std::to_string(scene+1):"corpse")<<','<<fit<<','<<handError<<','<<drift<<','<<minActor<<','<<minTarget<<",0,0,"<<error<<','<<ok<<std::endl;++cases;if(!ok)++failures;
   std::cout<<label<<" fit="<<fit<<" hand="<<handError<<" drift="<<drift<<" bottom="<<minActor<<","<<minTarget<<" ok="<<ok<<std::endl;
  }
 }
 }catch(const std::exception& e){std::cerr<<e.what()<<std::endl;++failures;}
 std::ofstream result(out/"result.json");result<<"{\"cases\":"<<cases<<",\"failures\":"<<failures<<",\"frames\":"<<frames<<",\"captures\":"<<captures<<",\"productionOpenGL\":true,\"userSavesLoaded\":false,\"fullRaidPlaythrough\":false}";
 glfwDestroyWindow(window);glfwTerminate();return failures?1:0;
}
};
int main(int argc,char** argv){return CoastalCityValidation::Run(argc,argv);}
