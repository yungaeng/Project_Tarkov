#version 330 core
layout(location=0) in vec3 aPos;
layout(location=1) in vec3 aNormal;
layout(location=2) in vec2 aUV;
layout(location=3) in mat4 instanceModel;
uniform mat4 view,projection;
uniform float time,windStrength;
out vec3 worldPos,normal;
out vec2 uv;
void main() {
    vec4 p=instanceModel*vec4(aPos,1.0);
    float anchor=clamp(aPos.y,0.0,1.0);
    p.x+=sin(time*1.7+p.x*.31+p.z*.23)*windStrength*anchor*anchor;
    p.z+=cos(time*1.3+p.x*.19)*windStrength*.4*anchor*anchor;
    worldPos=p.xyz;
    normal=normalize(mat3(transpose(inverse(instanceModel)))*aNormal);
    uv=aUV;
    gl_Position=projection*view*p;
}
