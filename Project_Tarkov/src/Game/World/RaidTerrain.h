#pragma once
#include "IndustrialZone.h"
#include "CampLocations.h"
#include <limits>

// One triangulated height field is shared by visuals, movement and combat.
namespace RaidTerrain {
    inline const std::array<std::vector<glm::vec3>,7>& Trails() {
        static const std::array<std::vector<glm::vec3>,7> paths{{
            {{-197,0,-193},{-190,0,-179},{-197,0,-157},{-181,0,-143},{-190,0,-124},{-166,0,-103}},
            {{-198,0,-76},{-179,0,-58},{-192,0,-37},{-173,0,-19},{-187,0,1},{-166,0,22},{-176,0,44}},
            {{-194,0,179},{-174,0,161},{-189,0,141},{-169,0,123},{-179,0,101}},
            {{166,0,-184},{184,0,-163},{168,0,-142},{187,0,-121},{170,0,-101},{184,0,-80},{166,0,-60},{180,0,-39}},
            {{-81,0,-188},{-63,0,-174},{-78,0,-158},{-60,0,-143}},
            {{-87,0,177},{-68,0,165},{-83,0,150},{-65,0,136},{-79,0,120}},
            {{169,0,48},{184,0,29},{168,0,10},{186,0,-10},{171,0,-31}}
        }};return paths;
    }
    inline float Fade(float a,float b,float x){float t=std::clamp((x-a)/(b-a),0.f,1.f);return t*t*(3-2*t);}
    inline float Rect(float x,float z,float cx,float cz,float hx,float hz) {
        return (std::max)(std::abs(x-cx)-hx,std::abs(z-cz)-hz);
    }
    inline float Raw(float x,float z) {
        float blend=Fade(0,28,250-(std::max)(std::abs(x),std::abs(z)));
        auto flat=[&](float distance,float inner,float outer){blend=(std::min)(blend,Fade(inner,outer,distance));};
        for(float side:{-1.f,1.f}) {
            flat(Rect(x,z,side*210,0,6,240),4,21);
            flat(Rect(x,z,0,side*210,216,6),4,21);
        }
        flat(Rect(x,z,70,0,6,210),4,21);flat(Rect(x,z,0,70,210,6),4,21);
        for(std::size_t i=0;i<IndustrialZone::Buildings().size();++i) {
            auto p=IndustrialZone::Buildings()[i];flat(Rect(x,z,p.x,p.z,i==2?32.f:20.f,i==2?27.f:15.f),12,33);
        }
        flat(Rect(x,z,116,-119,45,49),6,24); // Container yard and loading lanes.
        for(auto p:CampLocations::camps)flat(glm::length(glm::vec2(x-p.x,z-p.z)),11,25);
        for(auto p:IndustrialZone::Spawns())flat(glm::length(glm::vec2(x-p.x,z-p.z)),21,35);
        for(auto e:IndustrialZone::Exits())flat(glm::length(glm::vec2(x-e.position.x,z-e.position.z)),21,35);
        for(auto p:{glm::vec3(44,0,-12),glm::vec3(44,0,12),glm::vec3(153,0,108),glm::vec3(-25,0,35)})
            flat(glm::length(glm::vec2(x-p.x,z-p.z)),10,24);
        flat(Rect(x,z,-7,177,176,10),3,18); // Existing wrecks, bags and low cover.
        for(float edge:{-190.f,190.f})flat(Rect(x,z,0,edge,190,2),3,13);
        for(const auto& path:Trails())for(std::size_t i=1;i<path.size();++i) {
            glm::vec2 a(path[i-1].x,path[i-1].z),b(path[i].x,path[i].z),p(x,z),d=b-a;
            flat(glm::length(p-a-d*std::clamp(glm::dot(p-a,d)/glm::dot(d,d),0.f,1.f)),6.5f,18);
        }
        const float hills=4.8f+3.1f*std::sin(x*.026f)*std::cos(z*.029f)+
            1.6f*std::sin(x*.061f+z*.035f)+.55f*std::sin(x*.13f)*std::cos(z*.11f);
        return (std::max)(.2f,hills)*blend;
    }
    inline const std::array<float,201*201>& Nodes() {
        static const auto values=[] {std::array<float,201*201> v{};
            for(int z=0;z<=200;++z)for(int x=0;x<=200;++x)v[z*201+x]=Raw(-250+x*2.5f,-250+z*2.5f);
            return v;}();return values;
    }
    inline float Height(float x,float z) {
        if(std::abs(x)>250 || std::abs(z)>250)return -std::numeric_limits<float>::infinity();
        float gx=(x+250)/2.5f,gz=(z+250)/2.5f;
        int ix=(std::min)(199,int(gx)),iz=(std::min)(199,int(gz));float u=gx-ix,v=gz-iz;
        const auto& grid=Nodes();float a=grid[iz*201+ix],b=grid[iz*201+ix+1],c=grid[(iz+1)*201+ix],d=grid[(iz+1)*201+ix+1];
        return u+v<=1?a+(b-a)*u+(c-a)*v:d+(c-d)*(1-u)+(b-d)*(1-v);
    }
    inline glm::vec3 Normal(float x,float z) {
        x=std::clamp(x,-249.f,249.f);z=std::clamp(z,-249.f,249.f);
        return glm::normalize(glm::vec3(Height(x-.5f,z)-Height(x+.5f,z),1,Height(x,z-.5f)-Height(x,z+.5f)));
    }
}
