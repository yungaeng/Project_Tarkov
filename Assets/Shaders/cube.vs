#version 330 core

layout(location = 0) in vec3 aPos;
layout(location = 1) in vec3 aNormal;
layout(location = 2) in ivec2 aInfluences;
layout(location = 3) in vec2 aUV;
layout(location = 4) in int aGarment;
layout(location = 5) in vec4 aSurface;
out vec2 SurfaceMasks;
uniform vec3 hairSway; // bind-space centimetres; only certified hair interiors move
flat out int Garment;
out vec2 UV;
out vec3 FragPos;
out vec3 Normal;
out float CoverageHeadWeight;
uniform int coverageHairFirstBone;
out float CoverageThighWeight;
uniform int coverageHeadBone;
uniform int coverageNeckBone;
uniform int coverageLeftUpLeg;
uniform int coverageRightUpLeg;
out vec3 BindPosition;
out vec3 BindNormal;
uniform mat4 model;
uniform mat4 view;
uniform mat4 projection;
uniform bool skinned;
uniform samplerBuffer skinWeights;
uniform samplerBuffer bonePalette;
uniform int skinContactCount;
uniform vec4 skinContactPoints[8]; // world centre, patch radius in metres
uniform vec4 skinContactPressures[8]; // outward surface normal, spring depth in metres

mat4 paletteMatrix(int offset)
{
    return mat4(texelFetch(bonePalette, offset), texelFetch(bonePalette, offset + 1),
        texelFetch(bonePalette, offset + 2), texelFetch(bonePalette, offset + 3));
}

void main()
{
    CoverageHeadWeight = 0.0;
    CoverageThighWeight = 0.0;
    UV = aUV;
    Garment = skinned ? aGarment : 0;
    // Clothing coverage must follow the body through skinning, not world height.
    BindPosition = aPos;
    BindNormal=aNormal;
    SurfaceMasks=skinned?aSurface.xz:vec2(0.0);
    vec3 position = aPos;
    vec3 normal = aNormal;
    vec3 bindPos=aPos;
    vec3 bindNormal=aNormal;
    if(skinned && aGarment==0) {
        bindPos+=hairSway*aSurface.y;
        bindNormal.y-=dot(hairSway,aNormal)*aSurface.w;
        bindNormal=normalize(bindNormal);
    }
    if (skinned)
    {
        position = vec3(0);
        normal = vec3(0);
        for (int i = 0; i < aInfluences.y; ++i)
        {
            vec2 influence = texelFetch(skinWeights, aInfluences.x + i).xy;
            int bone = int(influence.x);
            if (bone == coverageHeadBone || bone == coverageNeckBone || bone >= coverageHairFirstBone) CoverageHeadWeight += influence.y;
            if (bone == coverageLeftUpLeg || bone == coverageRightUpLeg) CoverageThighWeight += influence.y;
            int offset = int(influence.x) * 8;
            position += (paletteMatrix(offset) * vec4(bindPos, 1)).xyz * influence.y;
            normal += mat3(paletteMatrix(offset + 4)) * bindNormal * influence.y;
        }
        if (dot(normal, normal) > 0) normal = normalize(normal);
    }
    vec3 worldPosition = vec3(model * vec4(position, 1));
    vec3 worldNormal = normalize(mat3(transpose(inverse(model))) * normal);
    if (skinned && (aGarment == 0 || aGarment == 5) && aSurface.x<.05) {
        vec3 displacement = vec3(0.0);
        vec3 slope = vec3(0.0);
        for (int i = 0; i < skinContactCount; ++i) {
            vec3 outward = skinContactPressures[i].xyz;
            float depth = min(skinContactPressures[i].w, 0.008);
            float radius = max(skinContactPoints[i].w, 0.001);
            vec3 difference = worldPosition-skinContactPoints[i].xyz;
            float axial = dot(difference,outward);
            vec3 radial = difference-outward*axial;
            float squared = dot(radial,radial)/(radius*radius);
            if (squared >= 1.0 || abs(axial) > radius*0.65 || dot(worldNormal,outward) < 0.15) continue;
            float weight = 1.0-squared;
            float facing = smoothstep(0.15,0.7,dot(worldNormal,outward));
            displacement -= outward*(depth*weight*weight*facing);
            slope -= radial*(4.0*depth*weight*facing/(radius*radius));
        }
        // Overlapping patches share one deformation budget; equipment is never deformed.
        float distance = length(displacement);
        if (distance > 0.008) displacement *= 0.008/distance;
        worldPosition += displacement;
        worldNormal = normalize(worldNormal+slope);
    }
    FragPos = worldPosition;
    Normal = worldNormal;
    gl_Position = projection * view * vec4(FragPos, 1);
}
