// Real Release game objects, hidden OpenGL window, fresh isolated save only.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <Windows.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>
#include "Animation/SkeletalAnimation.h"
#include "Core/Input.h"
#include "Game/Raid/RaidScene.h"
#include "Scene/SceneManager.h"
#include "Core/Window.h"
#include "Core/AssetLifetime.h"
#include "Game/World/CoastalCity.h"
#include "Game/World/HideoutLayout.h"
#include "Game/Hideout/HideoutScene.h"
#include "Game/Raid/EndingScene.h"
#include "Game/UI/MainMenuScene.h"
#include "Core/WorldClock.h"
#include "Graphics/Renderer.h"
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include <stb_image_write.h>

static void Check(bool value,const std::string& message){if(!value)throw std::runtime_error(message);}
static void Move(Character& c,glm::vec3 direction,float seconds,float speed=2){c.SetMovement(direction,speed);for(int i=0;i<int(seconds*120);++i)c.Update(1.f/120);c.StopMovement();}

struct CoastalCityValidation {
static int Run(){
    const auto out=std::filesystem::absolute(".build/coastal-city-20261211");std::filesystem::create_directories(out);
    auto saves=out/"isolated-save";for(int i=1;std::filesystem::exists(saves);++i)saves=out/("isolated-save-"+std::to_string(i));
    _putenv_s("TARKOV_SAVE_ROOT",saves.string().c_str());
    _putenv_s("TARKOV_ASSET_ROOT",std::filesystem::absolute("Project_Tarkov/x64/Release/Assets").string().c_str());
    _putenv_s("TARKOV_RAID_PORTRAIT","0");
    int result=0;std::string failure;int captures=0,houses=0;
    Check(glfwInit(),"GLFW init");glfwWindowHint(GLFW_VISIBLE,GLFW_FALSE);
    Window window;Check(window.Create("coastal-city-hidden-validation"),"hidden OpenGL window");Renderer::Init();Input::Init(window.GetNative());
    try {
        SceneManager manager;Hideout fresh;Check(fresh.StartNewGame(),"isolated new profile");
        RaidScene scene(manager,std::move(fresh));scene.Init();
        auto& world=scene.collisionWorld;Check(world.HasIndex(),"collision index missing");
        scene.HandleEscape();Check(scene.pauseMenuOpen,"ESC menu did not open");
        const float remaining=scene.raid.remaining;scene.Update(.5f);Check(scene.raid.remaining==remaining,"pause advanced raid");
        scene.Render();Check(glGetError()==GL_NO_ERROR,"pause menu render");
        scene.HandleEscape();Check(!scene.pauseMenuOpen,"ESC menu did not close");
        scene.rescuePromptOpen=true;scene.HandleEscape();Check(!scene.rescuePromptOpen&&!scene.pauseMenuOpen,"ESC rescue priority");
        std::cout<<"PASS ESC menu open/close, pause and prompt dismissal\n";
        for(int variant=0;variant<3;++variant){
            Character target,searcher;target.position={0,0,0};target.rotation.y=0;
            CharacterVisual targetVisual,searchVisual;
            targetVisual.Init(CharacterId::KoreanSurvivor,PlayerAppearance::Male);
            searchVisual.Init(CharacterId::KoreanSurvivor,PlayerAppearance::Male);
            CharacterVisualState dead;dead.dead=true;dead.scriptedCorpsePose=variant==0;dead.equipped=variant==2;
            for(int i=0;i<240;++i)targetVisual.Update(1.f/60,target,dead);
            const auto clear=[](const glm::vec3&,float,const std::array<glm::vec3,4>&){return true;};
            bool fitted=false;
            for(float approach:{180.f,90.f,-90.f,0.f}){
                searcher.position=searchVisual.FitLootPose(searcher,target,targetVisual,clear,approach);
                searcher.rotation.y=searchVisual.FittedLootYaw();searcher.SetLooting(true);
                if(searchVisual.BeginFarmingPair(searcher,target,targetVisual,{},true)){fitted=true;break;}
            }
            Check(fitted,"no clear floor looting pose variant="+std::to_string(variant));
            float minimum=100.f;
            for(int frame=0;frame<144;++frame){
                searchVisual.Update(1.f/60,searcher);searchVisual.UpdateFarmingPair(searcher,target,targetVisual);
                const auto ours=searchVisual.FarmingCapsules(searcher),theirs=targetVisual.FarmingCapsules(target);
                for(size_t i=0;i<ours.size();++i)if(i!=7&&i!=8&&i!=12&&i!=13)for(const auto& other:theirs)
                    minimum=(std::min)(minimum,FarmingContact::Between(ours[i],other).gap);
            }
            std::cout<<"Loot body clearance "<<minimum<<'\n';Check(minimum>=.005f,"looting bodies intersect during loop");
            {
                Camera view;view.position={3,2.7f,3};view.front=glm::normalize(glm::vec3(0,.5f,0)-view.position);view.fieldOfView=45;
                int w,h;glfwGetFramebufferSize(window.GetNative(),&w,&h);
                Renderer::BeginFrame();Renderer::PrepareFrame(scene.shader,view,float(w),float(h));
                targetVisual.Render(target,scene.shader,view,float(w),float(h));
                searchVisual.Render(searcher,scene.shader,view,float(w),float(h));glFinish();
                std::vector<unsigned char> pixels(w*h*3);glPixelStorei(GL_PACK_ALIGNMENT,1);glReadPixels(0,0,w,h,GL_RGB,GL_UNSIGNED_BYTE,pixels.data());
                stbi_flip_vertically_on_write(true);Check(stbi_write_png((out/("runtime-loot-clearance-"+std::to_string(variant)+".png")).string().c_str(),w,h,3,pixels.data(),w*3)!=0,"loot capture");++captures;
            }
            Check(!searchVisual.BeginFarmingPair(searcher,target,targetVisual,[](const glm::vec3&){return false;},true),"blocked looting placement accepted");
        }
        Check(IndustrialZone::Spawns().size()==5,"spawn count");Check(IndustrialZone::Exits().size()==4,"exit count");
        Check(world.GetBoxes().size()>7000,"exported collision missing");
        for(const auto& p:IndustrialZone::Spawns())Check(world.CanOccupy(p,.35f,1.8f),"blocked player spawn");
        for(const auto& p:IndustrialZone::Enemies()){
            auto feet=p;feet.y=world.GroundHeight(p.x,p.z);
            Check(world.CanOccupy(feet,.35f,1.8f),"blocked scav anchor: "+std::to_string(p.x)+","+std::to_string(p.z));
            for(const auto& s:IndustrialZone::Spawns())Check(glm::length(glm::vec2(p.x-s.x,p.z-s.z))>=45,"scav too close to spawn");
        }
        Check(scene.combat.Enemies().size()==10,"ten scavs did not spawn");
        for(const auto& w:CoastalCity::WalkIns())if(w.type==3){
            IndustrialZone::Poi poi;poi.position=w.position;poi.yaw=w.yaw;
            Character c;c.SetCollisionWorld(&world);c.position=IndustrialZone::ToWorld(poi,{0,0,-10.5f});c.Update(.1f);
            Move(c,BoxCollision::Rotate({0,0,1},w.yaw),4.6f);
            Check(IndustrialZone::ToLocal(poi,c.position).z>-2,"house front entrance blocked "+w.id);
            c.position=IndustrialZone::ToWorld(poi,{-.72f,.18f,2.2f});c.Update(.1f);
            Move(c,BoxCollision::Rotate({0,0,1},w.yaw),2.05f);
            auto local=IndustrialZone::ToLocal(poi,c.position);
            std::cout<<w.id<<" stairs 1 "<<local.x<<","<<local.y<<","<<local.z<<'\n';
            if(local.y<1.7f){
                std::cout<<"supported "<<world.IsSupported(c.position,.35f,1.8f)<<'\n';
                for(float rise:{.17f,.22f,.28f,.35f}){auto p=c.position;p.y+=rise;std::cout<<"raise "<<rise<<" occupy "<<world.CanOccupy(p,.35f,1.8f)<<'\n';}
                auto p=c.position;world.MoveAxis(p,.35f,1.8f,1,.28f);const auto forward=BoxCollision::Rotate({0,0,1},w.yaw);world.MoveAxis(p,.35f,1.8f,0,forward.x/60);world.MoveAxis(p,.35f,1.8f,2,forward.z/60);world.MoveAxis(p,.35f,1.8f,1,-.31f);auto q=IndustrialZone::ToLocal(poi,p);std::cout<<"step candidate "<<q.x<<","<<q.y<<","<<q.z<<" support "<<world.IsSupported(p,.35f,1.8f)<<" occupy "<<world.CanOccupy(p,.35f,1.8f)<<'\n';
            }
            Check(local.y>1.7f&&local.z>5.8f,"first stair flight blocked "+w.id);
            c.position=IndustrialZone::ToWorld(poi,{-.72f,1.88f,6.2f});c.Update(.02f);
            Move(c,BoxCollision::Rotate({1,0,0},w.yaw),.72f);
            Move(c,BoxCollision::Rotate({0,0,-1},w.yaw),2.05f);
            local=IndustrialZone::ToLocal(poi,c.position);
            std::cout<<w.id<<" stairs 2 "<<local.x<<","<<local.y<<","<<local.z<<'\n';
            Check(local.y>3.5f&&local.z<2.5f,"upper stair/landing blocked "+w.id);
            Check(world.CanOccupy(IndustrialZone::ToWorld(poi,{5,3.58f,-4}),.35f,1.8f),"upper room inaccessible "+w.id);++houses;
        }
        for(float t:{0.f,299.99f,300.f,599.99f,600.f,899.99f,900.f,1199.99f,1200.f,1499.99f}){
            int count=0;for(const auto& e:IndustrialZone::Exits())count+=CoastalCity::ExitOpen(e.name,t);Check(count>=2,"exit availability gap");
        }
        // Exercise the actual RaidScene closure/reset code with the player in X1.
        const auto& x1=IndustrialZone::Exits()[0];scene.player->position=x1.position;scene.raid.remaining=900.01f;scene.raid.extraction=7.9f;
        scene.Update(.02f);Check(scene.raid.extractionState==ExtractionState::Closed&&scene.raid.extraction==0,"closure did not reset extraction");
        scene.raid.remaining=1500;scene.Update(.01f);Check(scene.raid.extractionState==ExtractionState::CountingDown,"open exit did not restart countdown");
        scene.raid.extraction=0;
        scene.player->position=IndustrialZone::Spawns()[0];scene.raid.extractionState=ExtractionState::Outside;
        auto capture=[&](const std::string& name,glm::vec3 eye,glm::vec3 target){
            scene.freeLook=name!="runtime-player-view" && name!="runtime-shop-entry" && name.find("runtime-stairs-")!=0;
            if(scene.freeLook){scene.previewCamera.position=eye;scene.previewCamera.front=glm::normalize(target-eye);scene.previewCamera.up={0,1,0};scene.previewCamera.fieldOfView=65;}
            else scene.FollowCamera(scene.camera);
            scene.Render();glFinish();Check(glGetError()==GL_NO_ERROR,"OpenGL error "+name);
            int w,h;glfwGetFramebufferSize(window.GetNative(),&w,&h);std::vector<unsigned char> pixels(w*h*3);glPixelStorei(GL_PACK_ALIGNMENT,1);glReadPixels(0,0,w,h,GL_RGB,GL_UNSIGNED_BYTE,pixels.data());
            stbi_flip_vertically_on_write(true);Check(stbi_write_png((out/(name+".png")).string().c_str(),w,h,3,pixels.data(),w*3)!=0,"capture save");++captures;
        };
        auto gate=IndustrialZone::MainCheckpoint();auto port=*std::find_if(IndustrialZone::Points().begin(),IndustrialZone::Points().end(),[](const IndustrialZone::Poi& p){return p.id=="CP7";});
        capture("runtime-player-view",{},{});
        {
            const auto& w=*std::find_if(CoastalCity::WalkIns().begin(),CoastalCity::WalkIns().end(),[](const CoastalCity::WalkIn& p){return p.id.find("shop_lobby_")==0;});
            IndustrialZone::Poi shop;shop.position=w.position;shop.yaw=w.yaw;
            const auto previousPosition=scene.player->position;const auto previousCamera=scene.camera;
            scene.player->SetCrouching(false);scene.player->position=IndustrialZone::ToWorld(shop,{-2*w.scale-1,0,-8*w.scale-.8f});scene.player->Update(.1f);
            const auto target=IndustrialZone::ToWorld(shop,{0,w.floorHeight,-8*w.scale+1.6f});
            for(int frame=0;frame<1200;++frame){auto direction=target-scene.player->position;direction.y=0;if(glm::length(direction)<.04f)break;
                scene.player->SetMovement(direction,(std::min)(2.5f,glm::length(direction)*120));scene.player->Update(1.f/120);}
            Check(glm::length(glm::vec2(scene.player->position.x-target.x,scene.player->position.z-target.z))<.04f,"actual RaidScene angled shop entrance blocked");
            scene.player->StopMovement();scene.player->Update(.1f);
            scene.camera.front=BoxCollision::Rotate({0,0,1},w.yaw);scene.camera.up={0,1,0};
            for(int frame=0;frame<40;++frame)scene.playerVisual.Update(1.f/60,*scene.player);
            capture("runtime-shop-entry",{},{});
            scene.player->position=previousPosition;scene.camera=previousCamera;
        }
        {
            const auto& w=*std::find_if(CoastalCity::WalkIns().begin(),CoastalCity::WalkIns().end(),[](const CoastalCity::WalkIn& p){return p.type==3;});
            IndustrialZone::Poi house;house.position=w.position;house.yaw=w.yaw;
            const auto previousPosition=scene.player->position;const auto previousCamera=scene.camera;
            for(bool crouch:{false,true}){
                scene.player->SetCrouching(crouch);scene.player->position=IndustrialZone::ToWorld(house,{-.92f,.18f,2.1f});scene.player->Update(.1f);
                Move(*scene.player,BoxCollision::Rotate({0,0,1},w.yaw),.7f);
                scene.camera.front=BoxCollision::Rotate({0,0,1},w.yaw);scene.camera.up={0,1,0};
                for(int frame=0;frame<40;++frame)scene.playerVisual.Update(1.f/60,*scene.player);
                capture(crouch?"runtime-stairs-crouched":"runtime-stairs-standing",{},{});
                if(crouch){
                    scene.camera.front=BoxCollision::Rotate({1,0,0},w.yaw);
                    scene.FollowCamera(scene.camera);
                    Check(glm::length(scene.camera.position-(scene.player->position+glm::vec3(0,scene.player->GetEyeHeight(),0)))<.85f,"stair camera compression not reproduced");
                    capture("runtime-stairs-wall-camera",{},{});
                }
            }
            scene.player->position=previousPosition;scene.player->SetCrouching(false);scene.camera=previousCamera;
            capture("runtime-house-rear-closed",IndustrialZone::ToWorld(house,{0,2,14}),IndustrialZone::ToWorld(house,{0,2,8}));
        }
        capture("runtime-overview",{100,210,250},{0,0,-20});
        capture("runtime-coast-curve",{20,160,350},{-30,0,40});
        capture("runtime-coast-west",{-220,2,-7},{-650,25,-100});
        capture("runtime-distant-mountains",{170,3,-190},{1200,60,-1100});
        capture("runtime-sea-horizon",{0,2,220},{-400,2,760});
        capture("runtime-avenue",IndustrialZone::ToWorld(gate,{0,2.5f,24}),IndustrialZone::ToWorld(gate,{0,2.5f,150}));
        capture("runtime-port",IndustrialZone::ToWorld(port,{35,23,-16}),IndustrialZone::ToWorld(port,{0,3,38}));
        capture("runtime-valley-gate",IndustrialZone::ToWorld(gate,{0,2,32}),IndustrialZone::ToWorld(gate,{0,8,-18}));
        capture("runtime-rounded-hill",{93,55,-83},{37,13,-140});
        capture("runtime-forest-foothills",{-105,CoastalCity::Height(-105,-250)+1.7f,-250},{-105,CoastalCity::Height(-105,-310)+1,-310});
        auto tent=*std::find_if(IndustrialZone::Points().begin(),IndustrialZone::Points().end(),[](const IndustrialZone::Poi& p){return p.prefab=="military_tent_command";});
        capture("runtime-command-tent",IndustrialZone::ToWorld(tent,{0,1.65f,-5.4f}),IndustrialZone::ToWorld(tent,{0,1.65f,4}));
        // Drive the real ending movement until its bend-triggered fade starts.
        scene.player->position=IndustrialZone::ToWorld(gate,{0,0,2});scene.player->position.y=world.GroundHeight(scene.player->position.x,scene.player->position.z);
        scene.hideout.story.checkpointOpen=true;world.SetGateEnabled(scene.checkpointGate,false);Check(scene.BeginEndingWalk(),"ending route load");
        for(int i=0;i<6000&&scene.endingPhase==RaidScene::EndingPhase::Walking;++i)scene.UpdateCheckpoint(1.f/60);
        Check(scene.endingPhase==RaidScene::EndingPhase::Fading,"ending route blocked before fade");
        Check(IndustrialZone::ToLocal(gate,scene.player->position).z<-35,"fade began before road bend");
        scene.endingFade=.35f;
        capture("runtime-beyond-gate",IndustrialZone::ToWorld(gate,{0,2,-20}),IndustrialZone::ToWorld(gate,{-12,3,-43}));
        scene.endingPhase=RaidScene::EndingPhase::None;scene.endingFade=0;
        // Read back the actual shader: head pixels disappear in first person,
        // while the remaining body continues to render for all player rigs.
        for(int id=0;id<4;++id){
            Character body;body.rotation.y=0;CharacterVisual visual;
            visual.Init(static_cast<CharacterId>(id),AppearanceFor(static_cast<CharacterId>(id)));
            for(int frame=0;frame<60;++frame)visual.Update(1.f/60,body);
            const auto head=glm::vec3(visual.ModelMatrix(body)*glm::vec4(visual.animation.NodePosition("Head"),1))+glm::vec3(0,.1f,0);
            Camera view;view.position=head+glm::vec3(0,0,1.2f);view.front={0,0,-1};view.fieldOfView=45;
            int width,height;glfwGetFramebufferSize(window.GetNative(),&width,&height);
            auto render=[&](bool first){
                Renderer::BeginFrame();glClearColor(0,0,0,1);glClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT);
                Renderer::PrepareFrame(scene.shader,view,float(width),float(height));visual.Render(body,scene.shader,view,float(width),float(height),{1,1,1},first);glFinish();
                std::vector<unsigned char> pixels(width*height*3);glPixelStorei(GL_PACK_ALIGNMENT,1);glReadPixels(0,0,width,height,GL_RGB,GL_UNSIGNED_BYTE,pixels.data());return pixels;
            };
            const auto before=render(false),after=render(true);int visibleHead=0,hiddenHead=0,visibleBody=0;
            for(int y=0;y<height;++y)for(int x=0;x<width;++x){const int i=(y*width+x)*3;
                const bool crop=std::abs(x-width/2)<20&&std::abs(y-height/2)<20;
                if(crop && before[i]+before[i+1]+before[i+2]>9)++visibleHead;
                if(crop && after[i]+after[i+1]+after[i+2]>9)++hiddenHead;
                if(after[i]+after[i+1]+after[i+2]>9)++visibleBody;
            }
            std::cout<<"first person rig "<<id<<" head "<<visibleHead<<" -> "<<hiddenHead<<" body "<<visibleBody<<'\n';
            Check(visibleHead>200&&hiddenHead<visibleHead/10&&visibleBody>100,"first-person head mask regression");
        }
        scene.Shutdown();
        Hideout profile;Check(profile.StartNewGame(),"isolated bed profile");profile.scavProfiles[0].unlocked=true;profile.scavProfiles[0].assignedRoom=1;
        HideoutScene home(manager,std::move(profile));home.Init();
        for(int room=0;room<2;++room)for(float hour:{15.f,21.95f}){
            WorldClock::Configure(hour,1440);const auto before=home.camera;
            home.BeginHideoutBedPoseTest(room,room==0?0:-1);Check(home.hideoutBedPoseActive,"bed pose did not start");
            for(int frame=0;frame<30;++frame)home.Update(1.f/60);
            Check(home.hideoutBedPoseActive,"bed pose unexpectedly ended");
            const auto matrix=home.camera.GetViewMatrix();for(int i=0;i<4;++i)for(int j=0;j<4;++j)Check(std::isfinite(matrix[i][j]),"nonfinite bed camera");
            Check(home.collisionWorld.CanOccupy(home.camera.position-glm::vec3(0,.25f,0),.25f,.5f),"bed camera intersects furniture");
            home.Render();glFinish();Check(glGetError()==GL_NO_ERROR,"bed render error");
            int width,height;glfwGetFramebufferSize(window.GetNative(),&width,&height);std::vector<unsigned char> pixels(width*height*3);glPixelStorei(GL_PACK_ALIGNMENT,1);glReadPixels(0,0,width,height,GL_RGB,GL_UNSIGNED_BYTE,pixels.data());
            int lit=0;for(int y=height/3;y<height*2/3;++y)for(int x=width/3;x<width*2/3;++x){const int i=(y*width+x)*3;if(pixels[i]+pixels[i+1]+pixels[i+2]>9)++lit;}Check(lit>100,"black bed camera frame");
            stbi_flip_vertically_on_write(true);const auto name="runtime-bed-"+std::to_string(room)+(hour>20?"-night.png":"-day.png");
            Check(stbi_write_png((out/name).string().c_str(),width,height,3,pixels.data(),width*3)!=0,"bed capture");++captures;
            home.EndHideoutBedPoseTest();Check(glm::length(home.camera.position-before.position)<.001f,"bed camera not restored");
        }
        home.Shutdown();
        // Ending cleanup is exercised only in this isolated save root. An
        // unrelated file must survive; no profile may be recreated by the menu.
        std::ofstream(RuntimePaths::Save("unrelated-test.txt"))<<"keep";
        std::ofstream(RuntimePaths::Save("hideout.v29.backup.test.txt"))<<"old run";
        Hideout completed;EndingScene ending(manager,std::move(completed));ending.Init();ending.CommitLoad();Check(ending.saved,"ending cleanup failed");
        Check(!std::filesystem::exists(RuntimePaths::Save("hideout.txt")),"ending retained current save");
        Check(!std::filesystem::exists(RuntimePaths::Save("hideout.v29.backup.test.txt")),"ending retained backup");
        Check(std::filesystem::exists(RuntimePaths::Save("unrelated-test.txt")),"ending deleted unrelated file");
        ending.returnRequested=true;ending.Update(.016f);Check(dynamic_cast<MainMenuScene*>(manager.pendingScene.get())!=nullptr,"ending did not request main menu");
        Check(!std::filesystem::exists(RuntimePaths::Save("hideout.txt")),"main menu recreated completed save");ending.Shutdown();manager.pendingScene.reset();
    }catch(const std::exception& e){result=1;failure=e.what();std::cerr<<failure<<'\n';}
    std::ofstream report(out/"runtime-validation.json");report<<"{\"passed\":"<<(result==0?"true":"false")<<",\"captures\":"<<captures<<",\"housesTraversed\":"<<houses<<",\"failure\":\""<<failure<<"\",\"isolatedSave\":true}";
    Input::Shutdown();AssetLifetime::Clear();window.Destroy();return result;
}
};
int main(){return CoastalCityValidation::Run();}
