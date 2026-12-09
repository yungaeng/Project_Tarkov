#pragma once
#include <glm/vec3.hpp>
#include <algorithm>
inline bool RayBox(glm::vec3 o,glm::vec3 d,glm::vec3 mn,glm::vec3 mx,float limit,float& hit){
    float t0=0,t1=limit;
    const float oo[3]={o.x,o.y,o.z},dd[3]={d.x,d.y,d.z},a[3]={mn.x,mn.y,mn.z},b[3]={mx.x,mx.y,mx.z};
    for(int i=0;i<3;++i){
        if(std::abs(dd[i])<1e-8f){ if(oo[i]<a[i]||oo[i]>b[i])return false; continue; }
        float ta=(a[i]-oo[i])/dd[i],tb=(b[i]-oo[i])/dd[i];
        if(ta>tb)std::swap(ta,tb);
        t0=std::max(t0,ta);t1=std::min(t1,tb);
        if(t0>t1)return false;
    }
    hit=t0;return true;
}
