#version 330 core
layout(location=0) in vec3 posA;
layout(location=1) in vec3 normalA;
layout(location=2) in vec4 surfaceA;
layout(location=3) in vec3 posB;
layout(location=4) in vec3 normalB;
layout(location=5) in vec4 surfaceB;
uniform mat4 model,view,projection;
uniform float frameBlend;
out vec3 worldPos,normal;
out vec4 surface;
void main() {
    vec4 p=model*vec4(mix(posA,posB,frameBlend),1);
    worldPos=p.xyz;
    normal=mat3(model)*mix(normalA,normalB,frameBlend);
    surface=mix(surfaceA,surfaceB,frameBlend);
    gl_Position=projection*view*p;
}
