#pragma once
namespace SceneryLod {
inline int Select(float distance,int previous=-1) {
    if(previous==0 && distance<230)return 0;
    if(previous==1 && distance>=210 && distance<490)return 1;
    if(previous==2 && distance>=470)return 2;
    return distance<220?0:distance<480?1:2;
}
}
