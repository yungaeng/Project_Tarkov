#pragma once
#include <cmath>
namespace WorldClock {
    inline double elapsed=0,cycleSeconds=1440,startHour=15;
    inline void Configure(double start,double cycle) {startHour=start;cycleSeconds=cycle>0?cycle:1440;elapsed=0;}
    inline void Advance(double dt) {if(std::isfinite(dt)&&dt>0) elapsed+=dt;}
    inline void SleepUntilMorning() {
        const double current=startHour+elapsed*24/cycleSeconds;
        const double nextMorning=(std::floor((current-7.0)/24.0)+1.0)*24.0+7.0;
        elapsed=(nextMorning-startHour)*cycleSeconds/24.0;
    }
    inline float Hour() {return static_cast<float>(std::fmod(startHour+elapsed*24/cycleSeconds,24.0));}
    inline int Day() { return static_cast<int>(std::floor((startHour+elapsed*24/cycleSeconds)/24.0)); }
    inline int Minutes() {return static_cast<int>(Hour()*60)%1440;}
}
