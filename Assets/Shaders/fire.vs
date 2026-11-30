#version 330 core
uniform mat4 view,projection;
uniform vec3 cameraRight,cameraUp;
uniform vec4 sources[7];
uniform float time;
uniform int particlePass;
out vec2 uv;
out float age,seed;
flat out int kind;
float hash(float x){return fract(sin(x*127.1)*43758.5453);}
void main(){
    const vec2 corners[6]=vec2[6](vec2(-1,-1),vec2(1,-1),vec2(1,1),vec2(-1,-1),vec2(1,1),vec2(-1,1));
    int perSource=particlePass==0?16:48;
    int source=gl_InstanceID/perSource,index=gl_InstanceID%perSource;
    kind=particlePass==0?0:(index<40?1:2);seed=hash(float(index+source*71));
    float duration=kind==0?4.0:kind==1?.85:1.7;
    age=fract(time/duration+seed);
    float angle=hash(float(index*13+source))*6.2831853;
    float radius=kind==1?.22:.16;
    vec3 center=sources[source].xyz+vec3(cos(angle)*radius,0,sin(angle)*radius);
    float rise=kind==0?4.0:kind==1?.8:2.2;
    center.y+=age*rise;
    center.x+=sin(time*1.8+seed*16.0)*age*(kind==1?.09:.18)+age*age*(kind==0?.6:0.0);
    center.z+=cos(time*1.3+seed*10.0)*age*.12;
    float size=kind==0?mix(.18,.75,age):kind==1?mix(.23,.06,age):.018;
    uv=corners[gl_VertexID];
    vec3 offset=cameraRight*uv.x*size+cameraUp*uv.y*size*(kind==1?1.6:1.0);
    gl_Position=projection*view*vec4(center+offset,1);
}
