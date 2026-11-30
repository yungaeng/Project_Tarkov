#version 330 core
layout(location=0) in vec3 aPos;
layout(location=1) in vec3 aNormal;
layout(location=3) in vec2 aUV;
uniform mat4 view,projection;
uniform vec3 worldOffset;
out vec3 position,normal;
out vec2 textureUV;
void main() {
    // Canonical world metres; translate shared raid geometry for the hideout view.
    position=aPos+worldOffset;normal=normalize(aNormal);
    textureUV=aUV;
    gl_Position=projection*view*vec4(position,1);
}
