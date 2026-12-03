#pragma once
#include "../../Graphics/EnvironmentLighting.h"
#include "CampLocations.h"
#include <cstdint>
namespace SceneLights {
    inline glm::vec3 RoomLamp(int room) {return {3.f+room*6.f,2.80f,-4.f};}
    inline glm::vec3 CorridorLamp(int index) {return {2.f+index*10.f,2.80f,2.f};}
    inline bool RoomLit(int room,std::uint32_t mask) {return room<2 || (mask&(1u<<(room-2)));}
    inline void Hideout(std::uint32_t mask,int availableRooms=2) {
        using namespace EnvironmentLighting;
        ClearPoints();
        if(mask==0 && availableRooms>2) mask=(1u<<(std::clamp(availableRooms,2,4)-2))-1u;
        for(int room=0;room<4;++room) if(RoomLit(room,mask)) {
            AddPoint(RoomLamp(room)-glm::vec3(0,.08f,0),8.f,{1.f,.78f,.49f},3.3f,
                {room*6.f+.08f,-.1f,-7.95f},{room*6.f+5.92f,2.92f,.06f});
        }
        for(int i=0;i<3;++i) AddPoint(CorridorLamp(i)-glm::vec3(0,.08f,0),6.f,{1.f,.86f,.63f},2.4f,{-2.f,-.1f,-.02f},{26.f,2.92f,4.05f});
    }
    inline void Camps(float time,glm::vec3 offset=glm::vec3(0),bool append=false) {
        using namespace EnvironmentLighting;
        if(!append) ClearPoints();
        for(std::size_t i=0;i<CampLocations::camps.size();++i) {
            const float phase=6.2831853f*std::fmod(time,4.f)/4.f;
            const float flicker=1.f+.25f*std::sin(7.f*phase)+.2083f*std::cos(13.f*phase);
            AddPoint(CampLocations::FireBase(i)+offset+glm::vec3(0,.36f,0),7.f,{1.f,.32f,.065f},5.f*flicker);
        }
    }
}
