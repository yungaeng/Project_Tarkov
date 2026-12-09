#pragma once
#include <cmath>
namespace glm {
struct vec3 {
    float x=0,y=0,z=0;
    vec3()=default;
    explicit vec3(float s):x(s),y(s),z(s){}
    vec3(float a,float b,float c):x(a),y(b),z(c){}
    float& operator[](int i){return i==0?x:i==1?y:z;}
    const float& operator[](int i)const{return i==0?x:i==1?y:z;}
};
inline vec3 operator+(vec3 a,vec3 b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
inline vec3 operator-(vec3 a,vec3 b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
inline vec3 operator*(vec3 a,float s){return {a.x*s,a.y*s,a.z*s};}
inline vec3 operator/(vec3 a,float s){return {a.x/s,a.y/s,a.z/s};}
}
