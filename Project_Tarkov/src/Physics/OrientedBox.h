#pragma once
#include "Raycast.h"
#include <glm/glm.hpp>
#include <array>
#include <algorithm>
#include <cmath>
#include <limits>

struct StaticBox {
    glm::vec3 min,max; // World AABB for broad-phase indexing.
    glm::vec3 center{0},half{0};
    float yaw=0;
    bool oriented=false;
};

namespace BoxCollision {
inline glm::vec3 Rotate(glm::vec3 p,float degrees) {
    const float a=glm::radians(degrees),c=std::cos(a),s=std::sin(a);
    return {c*p.x+s*p.z,p.y,-s*p.x+c*p.z};
}
inline glm::vec3 Center(const StaticBox& b){return b.oriented?b.center:(b.min+b.max)*.5f;}
inline glm::vec3 Half(const StaticBox& b){return b.oriented?b.half:(b.max-b.min)*.5f;}
inline StaticBox Make(glm::vec3 center,glm::vec3 size,float yaw=0) {
    const auto half=size*.5f,u=Rotate({1,0,0},yaw),v=Rotate({0,0,1},yaw);
    const glm::vec3 extent(std::abs(u.x)*half.x+std::abs(v.x)*half.z,half.y,std::abs(u.z)*half.x+std::abs(v.z)*half.z);
    return {center-extent,center+extent,center,half,yaw,true};
}
inline std::array<glm::vec3,5> Axes(const StaticBox& b) {
    const float yaw=b.oriented?b.yaw:0.f;
    return {{{1,0,0},{0,1,0},{0,0,1},Rotate({1,0,0},yaw),Rotate({0,0,1},yaw)}};
}
inline float Radius(const StaticBox& b,glm::vec3 n) {
    const auto half=Half(b);const float yaw=b.oriented?b.yaw:0.f;
    return half.x*std::abs(glm::dot(Rotate({1,0,0},yaw),n))+half.y*std::abs(n.y)+half.z*std::abs(glm::dot(Rotate({0,0,1},yaw),n));
}
inline bool Intersects(const StaticBox& body,const StaticBox& box) {
    const auto delta=Center(body)-Center(box);
    for(auto n:Axes(box))if(std::abs(glm::dot(delta,n))>=Radius(body,n)+Radius(box,n)-.000001f)return false;
    return true;
}
// Continuous SAT: exact moving AABB versus yaw-oriented box (no tunnelling).
inline float SweepFraction(const StaticBox& body,const StaticBox& box,glm::vec3 movement,glm::vec3* contactNormal=nullptr) {
    const auto delta=Center(body)-Center(box);float enter=0,leave=1,normalEntry=-std::numeric_limits<float>::infinity();glm::vec3 normal(0);
    for(auto n:Axes(box)) {
        const float separation=glm::dot(delta,n),speed=glm::dot(movement,n),radius=Radius(body,n)+Radius(box,n);
        // Touching faces moving apart cannot collide later on this axis.
        // Use the same tolerance as Intersects; otherwise roundoff at a stair
        // tread can prevent the upward leg of stepping (or jumping).
        if(std::abs(separation)>=radius-.000001f && separation*speed>0)return 1;
        if(std::abs(speed)<.0000001f){if(std::abs(separation)>=radius-.000001f)return 1;continue;}
        float a=(-radius-separation)/speed,b=(radius-separation)/speed;if(a>b)std::swap(a,b);
        if(a>normalEntry){normalEntry=a;normal=speed>0?-n:n;}
        enter=(std::max)(enter,a);leave=(std::min)(leave,b);if(enter>leave)return 1;
    }
    if(leave<=.0000001f || enter>1)return 1;
    if(contactNormal)*contactNormal=normal;
    return std::clamp(enter,0.f,1.f);
}
inline bool MinimumTranslation(const StaticBox& body,const StaticBox& box,glm::vec3& push) {
    const auto delta=Center(body)-Center(box);float least=(std::numeric_limits<float>::max)();
    for(auto n:Axes(box)) {
        const float separation=glm::dot(delta,n),overlap=Radius(body,n)+Radius(box,n)-std::abs(separation);
        if(overlap<=.000001f)return false;
        if(overlap<least){least=overlap;push=n*(separation<0?-overlap:overlap);}
    }
    return true;
}
inline bool ContainsFootprint(const StaticBox& box,glm::vec3 center,float half) {
    const auto c=Center(box),h=Half(box);
    for(float x:{-half,half})for(float z:{-half,half}) {
        const auto p=Rotate(center+glm::vec3(x,0,z)-c,box.oriented?-box.yaw:0.f);
        if(std::abs(p.x)>h.x || std::abs(p.z)>h.z)return false;
    }
    return true;
}

// A character has a round horizontal footprint. A world-aligned square catches
// its corners on rotated door jambs even when the visible body has room.
inline bool CylinderIntersects(glm::vec3 feet,float radius,float height,const StaticBox& box) {
    const auto center=Center(box),half=Half(box);
    if(feet.y>=center.y+half.y-.000001f || feet.y+height<=center.y-half.y+.000001f)return false;
    const auto p=Rotate(feet-center,box.oriented?-box.yaw:0.f);
    const float dx=(std::max)(0.f,std::abs(p.x)-half.x),dz=(std::max)(0.f,std::abs(p.z)-half.z);
    return dx*dx+dz*dz<(radius-.000001f)*(radius-.000001f);
}
inline bool CylinderTranslation(glm::vec3 feet,float radius,float height,const StaticBox& box,glm::vec3& push) {
    if(!CylinderIntersects(feet,radius,height,box))return false;
    const auto center=Center(box),half=Half(box);const float yaw=box.oriented?box.yaw:0.f;
    const auto p=Rotate(feet-center,-yaw);
    glm::vec3 delta(p.x-std::clamp(p.x,-half.x,half.x),0,p.z-std::clamp(p.z,-half.z,half.z));
    float horizontal=0;
    if(glm::dot(delta,delta)>1e-12f){const float length=glm::length(delta);horizontal=radius-length;delta/=length;}
    else if(half.x-std::abs(p.x)<half.z-std::abs(p.z)){horizontal=radius+half.x-std::abs(p.x);delta={p.x<0?-1.f:1.f,0,0};}
    else{horizontal=radius+half.z-std::abs(p.z);delta={0,0,p.z<0?-1.f:1.f};}
    const float up=center.y+half.y-feet.y,down=feet.y+height-(center.y-half.y);
    if((std::min)(up,down)<horizontal)push={0,up<down?up:-down,0};
    else push=Rotate(delta*horizontal,yaw);
    return true;
}
inline float SweepCylinder(glm::vec3 feet,float radius,float height,const StaticBox& box,glm::vec3 movement,glm::vec3* normal=nullptr) {
    const auto center=Center(box),half=Half(box);const float yaw=box.oriented?box.yaw:0.f;
    if(std::abs(movement.y)>0){
        // Vertical motion retains the continuous height sweep, filtered by the
        // actual round footprint rather than the corners of its broad phase.
        auto probe=feet;probe.y=center.y;
        if(!CylinderIntersects(probe,radius,.001f,box))return 1;
        const StaticBox body{feet-glm::vec3(radius,0,radius),feet+glm::vec3(radius,height,radius)};
        return SweepFraction(body,box,movement,normal);
    }
    if(feet.y>=center.y+half.y-.000001f || feet.y+height<=center.y-half.y+.000001f)return 1;
    const auto p=Rotate(feet-center,-yaw),v=Rotate(movement,-yaw);
    const float speed=v.x*v.x+v.z*v.z;if(speed<1e-16f)return 1;
    glm::vec3 correction(0);
    if(CylinderTranslation(feet,radius,height,box,correction) && std::abs(correction.y)<1e-8f){
        const auto n=glm::normalize(correction);
        if(glm::dot(movement,n)<-1e-9f){if(normal)*normal=n;return 0;}
    }
    float best=1;glm::vec3 bestNormal(0);
    auto accept=[&](float t,glm::vec3 n){
        if(t>=-.00001f && t<best && glm::dot(v,n)<-1e-9f){best=(std::max)(0.f,t);bestNormal=n;}
    };
    for(float side:{-1.f,1.f}){
        if(std::abs(v.x)>1e-10f){const float t=(side*(half.x+radius)-p.x)/v.x;const float z=p.z+v.z*t;if(std::abs(z)<=half.z)accept(t,{side,0,0});}
        if(std::abs(v.z)>1e-10f){const float t=(side*(half.z+radius)-p.z)/v.z;const float x=p.x+v.x*t;if(std::abs(x)<=half.x)accept(t,{0,0,side});}
    }
    for(float x:{-1.f,1.f})for(float z:{-1.f,1.f}){
        const glm::vec3 corner(x*half.x,0,z*half.z),d(p.x-corner.x,0,p.z-corner.z);
        const float b=glm::dot(d,v),c=glm::dot(d,d)-radius*radius,discriminant=b*b-speed*c;
        if(discriminant<0)continue;
        const float t=(-b-std::sqrt(discriminant))/speed;
        const glm::vec3 hit(p.x+v.x*t-corner.x,0,p.z+v.z*t-corner.z);
        if(hit.x*x>=-.000001f && hit.z*z>=-.000001f)accept(t,hit/radius);
    }
    if(normal && best<1)*normal=Rotate(bestNormal,yaw);
    return best;
}
}

inline bool RayStaticBox(glm::vec3 origin,glm::vec3 direction,const StaticBox& box,float limit,float& hit,glm::vec3 padding=glm::vec3(0)) {
    const float yaw=box.oriented?box.yaw:0.f;
    const auto u=BoxCollision::Rotate({1,0,0},yaw),v=BoxCollision::Rotate({0,0,1},yaw);
    const glm::vec3 pad(std::abs(u.x)*padding.x+std::abs(u.z)*padding.z,padding.y,std::abs(v.x)*padding.x+std::abs(v.z)*padding.z);
    const auto half=BoxCollision::Half(box)+pad;
    return RayBox(BoxCollision::Rotate(origin-BoxCollision::Center(box),-yaw),BoxCollision::Rotate(direction,-yaw),-half,half,limit,hit);
}
