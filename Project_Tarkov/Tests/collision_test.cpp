// g++ -std=c++17 -ITests/stub -IGame/World Tests/collision_test.cpp -o collision_test
#include "CollisionWorld.h"
#include <iostream>
#include <random>
static int failures=0;
#define CHECK(c,m) do{ if(!(c)){++failures; std::cout<<"FAIL: "<<m<<"\n";} }while(0)
static bool Same(const glm::vec3&a,const glm::vec3&b){return std::abs(a.x-b.x)<1e-5f&&std::abs(a.y-b.y)<1e-5f&&std::abs(a.z-b.z)<1e-5f;}
static float Flat(float,float){return 0.f;}
int main(){
    std::mt19937 rng(7);
    auto R=[&](float lo,float hi){return std::uniform_real_distribution<float>(lo,hi)(rng);};
    CollisionWorld linear;
    for(int i=0;i<3000;++i){
        float x=R(-200,200),z=R(-200,200),w=R(0.3f,6),d=R(0.3f,6),h=R(0.5f,5);
        if(i%50==0){w=R(20,80);d=R(0.5f,2);}      // 긴 벽
        linear.AddBox({{x,0.f,z},{x+w,h,z+d}});
    }
    linear.SetGroundSampler(Flat);
    CollisionWorld indexed=linear; indexed.BuildIndex(8.f);
    CHECK(indexed.HasIndex()&&!linear.HasIndex(),"index state");
    int moved=0,blocked=0,resolveWorse=0,resolveBetter=0;
    for(int n=0;n<20000;++n){
        glm::vec3 p{R(-210,210),R(0,2),R(-210,210)};
        float radius=R(0.2f,0.5f),height=R(1.0f,1.9f);
        CHECK(linear.CanOccupy(p,radius,height)==indexed.CanOccupy(p,radius,height),"CanOccupy "<<n);
        CHECK(linear.IsSupported(p,radius,height)==indexed.IsSupported(p,radius,height),"IsSupported "<<n);
        for(int axis=0;axis<3;++axis){
            float dist=R(-1.5f,1.5f);
            auto a=p,b=p;
            bool ra=linear.MoveAxis(a,radius,height,axis,dist),rb=indexed.MoveAxis(b,radius,height,axis,dist);
            CHECK(ra==rb&&Same(a,b),"MoveAxis "<<n<<" axis "<<axis);
            (ra?blocked:moved)++;
        }
        auto a=p,b=p;
        linear.ResolveOverlap(a,radius,height);indexed.ResolveOverlap(b,radius,height);
        // 겹친 박스를 처리하는 순서가 달라 위치가 다를 수 있으므로, "선형 결과가 풀렸다면 격자 결과도 풀렸는가"로 비교합니다.
        const bool linearFree=linear.CanOccupy(a,radius,height),indexedFree=indexed.CanOccupy(b,radius,height);
        if(linearFree&&!indexedFree) ++resolveWorse;
        if(!linearFree&&indexedFree) ++resolveBetter;
    }
    std::cout<<"ResolveOverlap: 격자가 더 나쁨 "<<resolveWorse<<"회, 더 좋음 "<<resolveBetter<<"회\n";
    CHECK(resolveWorse<=20000/50,"ResolveOverlap 품질이 선형보다 눈에 띄게 나쁨");
    // 게이트: 켜면 막고 끄면 통과, 카메라 제한에도 반영
    CollisionWorld w; w.SetGroundSampler(Flat); w.BuildIndex();
    int gate=w.AddGate({{1,0,-1},{1.2f,2.5f,1}},true);
    glm::vec3 feet{0,0,0};
    bool hit=w.MoveAxis(feet,.3f,1.8f,0,3.f);
    CHECK(hit&&feet.x<0.71f,"켜진 게이트가 이동을 막아야 함: x="<<feet.x);
    CHECK(w.ConstrainCamera({0,1,0},{4,1,0}).x<1.0f,"켜진 게이트는 카메라도 막아야 함");
    w.SetGateEnabled(gate,false);
    feet={0,0,0};
    hit=w.MoveAxis(feet,.3f,1.8f,0,3.f);
    CHECK(!hit&&std::abs(feet.x-3.f)<1e-5f,"꺼진 게이트는 통과: x="<<feet.x);
    w.SetGateEnabled(gate,true);
    CHECK(!w.CanOccupy({1.1f,0,0},.3f,1.8f),"게이트 내부 점유 불가");
    std::cout<<(failures==0?"ALL COLLISION TESTS PASSED":"COLLISION TESTS FAILED")<<" (moved "<<moved<<", blocked "<<blocked<<")\n";
    return failures?1:0;
}
