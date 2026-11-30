#pragma once
#include "Shader.h"
#include <algorithm>
#include <cmath>
#include <array>

namespace EnvironmentLighting {
    struct State {
        float hour=12,daylight=1,time=0;
        glm::vec3 sun{0,1,0},moon{0,-1,0};
        glm::vec3 direction{-.45f,-1,-.35f},light{1,.91f,.78f};
        glm::vec3 ambient{.28f,.31f,.34f},fog{.47f,.51f,.50f},zenith{.13f,.34f,.68f};
    };
    inline float Smooth(float low,float high,float x) {
        float t=std::clamp((x-low)/(high-low),0.f,1.f);return t*t*(3.f-2.f*t);
    }
    inline State AtHour(float hour,float seconds=0) {
        State s;
        s.hour=std::isfinite(hour)?std::fmod(std::fmod(hour,24.f)+24.f,24.f):12.f;
        s.time=std::isfinite(seconds)?seconds:0.f;
        const float angle=(s.hour-6.f)*6.283185307f/24.f;
        s.sun=glm::normalize(glm::vec3(std::cos(angle),std::sin(angle),.32f));s.moon=-s.sun;
        s.daylight=Smooth(-.12f,.18f,s.sun.y);
        const float dayPower=Smooth(-.04f,.35f,s.sun.y);
        const float moonPower=Smooth(.02f,.35f,s.moon.y);
        // Moonlight takes over below the horizon; both fade through twilight.
        const float sunWeight=Smooth(-.08f,.08f,s.sun.y);
        s.direction=-glm::normalize(glm::mix(s.moon,s.sun,sunWeight)+glm::vec3(0,.08f,0));
        const glm::vec3 sunlight=glm::mix(glm::vec3(1,.28f,.075f),glm::vec3(1,.94f,.83f),Smooth(.03f,.55f,s.sun.y));
        s.light=sunlight*dayPower+glm::vec3(.14f,.21f,.36f)*moonPower*(1.f-s.daylight);
        s.ambient=glm::mix(glm::vec3(.015f,.024f,.045f),glm::vec3(.26f,.30f,.34f),s.daylight);
        const float dusk=(1.f-Smooth(.03f,.38f,std::abs(s.sun.y)))*s.daylight;
        s.fog=glm::mix(glm::vec3(.035f,.055f,.10f),glm::vec3(.58f,.68f,.76f),s.daylight);
        s.fog=glm::mix(s.fog,glm::vec3(.72f,.36f,.20f),dusk*.7f);
        s.zenith=glm::mix(glm::vec3(.012f,.023f,.065f),glm::vec3(.15f,.38f,.72f),s.daylight);
        return s;
    }
    inline State current=AtHour(12);
    inline int pointCount=0;
    inline std::array<glm::vec4,16> pointPosition{},pointColor{},pointLow{},pointHigh{};
    inline void ClearPoints() {pointCount=0;}
    inline void AddPoint(glm::vec3 position,float radius,glm::vec3 color,float intensity,
        glm::vec3 low=glm::vec3(-10000),glm::vec3 high=glm::vec3(10000)) {
        if(pointCount>=16) return;
        const int i=pointCount++;
        pointPosition[i]={position,radius};pointColor[i]={color,intensity};
        pointLow[i]={low,0};pointHigh[i]={high,0};
    }
    inline void Apply(Shader& shader) {
        const auto& s=current;
        shader.SetVec3("lightDirection",s.direction);shader.SetVec3("lightColor",s.light);
        shader.SetVec3("ambientColor",s.ambient);shader.SetVec3("fogColor",s.fog);
        shader.SetFloat("daylight",s.daylight);
        shader.SetInt("pointLightCount",pointCount);
        shader.SetVec4Array("pointLightPosition",pointPosition.data(),pointCount);
        shader.SetVec4Array("pointLightColor",pointColor.data(),pointCount);
        shader.SetVec4Array("pointLightLow",pointLow.data(),pointCount);
        shader.SetVec4Array("pointLightHigh",pointHigh.data(),pointCount);
    }
}
