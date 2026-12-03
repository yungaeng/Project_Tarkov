#version 330 core
layout(location=0) in vec3 aPos;
layout(location=1) in vec3 aNormal;
layout(location=2) in vec2 aUV;
layout(location=3) in mat4 instanceModel;
layout(location=7) in vec2 contactBend;
uniform mat4 view,projection;
uniform float time,windStrength;
out vec3 worldPos,normal;
out vec2 uv;
void main() {
    vec4 p=instanceModel*vec4(aPos,1.0);
    float h=clamp(aPos.y,0.0,1.0);
    float scale=length(instanceModel[1].xyz);
    vec2 origin=instanceModel[3].xz;
    float gust=sin(time*1.8+dot(origin,vec2(.31,.23)))+
               .35*sin(time*3.1+dot(p.xz,vec2(.74,.52)));
    vec2 wind=vec2(1.,.36)*gust*windStrength*scale;
    float flutter=sin(time*5.6+dot(p.xyz,vec3(2.1,1.4,2.6)));
    p.xz+=wind*h*h+contactBend*h;
    p.y+=flutter*aUV.y*scale*(.12+.22*length(contactBend));
    worldPos=p.xyz;
    normal=normalize(mat3(transpose(inverse(instanceModel)))*aNormal);
    normal.y-=dot(normal.xz,(2.*h*wind+contactBend)/scale);
    normal=normalize(normal);
    uv=vec2(aUV.x,.5);
    gl_Position=projection*view*p;
}
