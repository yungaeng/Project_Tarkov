#version 330 core

out vec4 FragColor;

in vec3 FragPos;
in vec3 Normal;
in float CoverageHeadWeight;
in float CoverageThighWeight;
in vec2 UV;
in vec3 BindPosition;
in vec3 BindNormal;
in vec2 SurfaceMasks;
uniform bool appearanceEnabled;
uniform float appearanceShade;
uniform float lashStrength;
uniform sampler2D appearanceTexture;
uniform vec4 eyeLayout[2]; // centre X/Y and half width/height, bind-space cm
uniform bool textured;
uniform bool skinned;
uniform bool fittedOutfit;
uniform bool shellWardrobe;
uniform bool shellBraCoversTorso;
uniform float shellBootTop;
uniform float shellTrouserHem;
uniform bool equipmentTextured;
uniform sampler2D equipmentTexture;
uniform bool fittedUnderwear;
uniform bool maleUnderwear;
uniform float hotpantsHem;
uniform vec3 underwearFit; // lower hem, waist, bra half width
uniform sampler2D diffuseTexture;
uniform int clothingMask;
uniform bool hideFarmingClothes;
uniform float opacity;
uniform bool firstPersonCharacter;
flat in int Garment;

uniform mat4 view;
uniform vec3 lightPos;
uniform vec3 viewPos;
uniform vec3 objectColor;
uniform vec3 lightDirection;
uniform vec3 lightColor;
uniform vec3 fogColor;
uniform vec3 ambientColor;
uniform float daylight;

vec3 SrgbToLinear(vec3 value)
{
    return mix(value / 12.92, pow((value + 0.055) / 1.055, vec3(2.4)),
        greaterThan(value, vec3(0.04045)));
}

vec3 LinearToSrgb(vec3 value)
{
    value = max(value, vec3(0.0));
    return mix(value * 12.92, 1.055 * pow(value, vec3(1.0 / 2.4)) - 0.055,
        greaterThan(value, vec3(0.0031308)));
}

vec3 AcesToneMap(vec3 value)
{
    return clamp((value * (2.51 * value + 0.03)) /
        (value * (2.43 * value + 0.59) + 0.14), 0.0, 1.0);
}


uniform int pointLightCount;
uniform vec4 pointLightPosition[16],pointLightColor[16],pointLightLow[16],pointLightHigh[16];
vec3 localLights(vec3 p,vec3 n) {
    vec3 total=vec3(0);
    for(int i=0;i<pointLightCount;++i) {
        if(any(lessThan(p,pointLightLow[i].xyz)) || any(greaterThan(p,pointLightHigh[i].xyz))) continue;
        vec3 delta=pointLightPosition[i].xyz-p;float distance=length(delta);
        float edge=max(0.0,1.0-distance/pointLightPosition[i].w);
        float falloff=edge*edge/(1.0+distance*distance*.18);
        float facing=.15+.85*max(dot(n,delta/max(distance,.001)),0.0);
        total+=pointLightColor[i].rgb*pointLightColor[i].w*falloff*facing;
    }
    return total;
}

void main()
{
    // Hide the local head in every look direction, including looking backward
    // from the eye offset. Near-plane clipping alone leaves the face visible.
    if (firstPersonCharacter && skinned && (CoverageHeadWeight > 0.15 || Garment == 7)) discard;
    if (firstPersonCharacter && FragPos.y > viewPos.y - 0.25 &&
        length(viewPos - FragPos) < 0.65 &&
        (view * vec4(FragPos, 1.0)).z > -0.10) discard;

    // Equipment visibility applies to both textured and solid-color characters.
    if (skinned && hideFarmingClothes &&
        ((Garment >= 1 && Garment <= 4) || Garment == 9 || Garment == 10)) discard;
    bool hotpantsWorn = (clothingMask & (1 << 8)) != 0;
    if (Garment == 2 && hotpantsWorn) discard;
    if (Garment == 10 && (!hotpantsWorn || (clothingMask & 2) == 0)) discard;
    if (Garment >= 1 && Garment <= 4 && (clothingMask & (1 << (Garment - 1))) == 0) discard;
    // 5 is the body; 6/7 are independent carrier/helmet slots 4/5.
    if (Garment >= 6 && Garment <= 7 && (clothingMask & (1 << (Garment - 2))) == 0) discard;
    if (Garment == 5 && (clothingMask & (1 << 7)) != 0 && BindPosition.y < 22.0) discard;
    if (Garment == 8 && (clothingMask & (1 << 7)) == 0) discard;
    // Inner layers remain equipped underneath outerwear without intersecting it.
    if (Garment == 9 && (clothingMask & ((1 << 1) | (1 << 3))) != 0) discard;
    if (Garment == 3 && (clothingMask & 1) != 0) discard;
    if (Garment == 4 && (clothingMask & 2) != 0) discard;
    // The palette body remains unchanged. Hide precisely the bind-space skin
    // under the fitted shells, including the entire bust under the inner top.
    // This prevents a second skin contour showing through or below the fabric.
    if (skinned && shellWardrobe && Garment == 0 && CoverageHeadWeight < .25) {
        bool torso = abs(BindPosition.x) < 23.5 && abs(BindPosition.z) < 27.0;
        if ((clothingMask & 1) != 0 && abs(BindPosition.x) < 43.0 &&
            BindPosition.y >= 105.0 && BindPosition.y <= 147.0) discard;
        if (torso && (clothingMask & 2) != 0 && BindPosition.y >= (hotpantsWorn ? 80.0 : shellTrouserHem) && BindPosition.y <= 108.0) discard;
        if (shellBraCoversTorso && torso && (clothingMask & 4) != 0 && (clothingMask & 1) == 0 &&
            BindPosition.y >= 119.0 && BindPosition.y <= 144.0) discard;
        // Female thong geometry sits above intact skin. Do not remove the
        // entire shorts-shaped region: the hips and buttocks must stay visible.
        if (torso && maleUnderwear && (clothingMask & 8) != 0 && (clothingMask & 2) == 0 &&
            BindPosition.y >= 85.0 && BindPosition.y <= 105.0) discard;
        if ((clothingMask & (1 << 7)) != 0 && BindPosition.y < shellBootTop) discard;
    }
    // New fitted outfits use body tag 0. Coverage follows bind-space surfaces.
    if (skinned && fittedOutfit && !shellWardrobe && Garment == 0 && !textured && (!fittedUnderwear || CoverageHeadWeight < .25)) {
        bool torso = abs(BindPosition.x) < 24.0 && abs(BindPosition.z) < 26.0;
        float shirtHem = equipmentTextured ? 113.5 : 104.4;
        float trouserWaist = equipmentTextured ? 117.0 : 108.0;
        float trouserHem = equipmentTextured ? 12.5 : 13.5;
        if (hotpantsWorn) trouserHem = hotpantsHem;
        float bootTop = equipmentTextured ? 25.2 : 28.0;
        if (torso && (clothingMask & 1) != 0 && BindPosition.y > shirtHem && BindPosition.y < 148.5) discard;
        if (torso && (clothingMask & 2) != 0 && BindPosition.y > trouserHem && BindPosition.y < trouserWaist) discard;
        if (torso && (clothingMask & (1 << 3)) != 0 && (clothingMask & 2) == 0) {
            if (!fittedUnderwear) {
                if (BindPosition.y > 82.8 && BindPosition.y < 108.0) discard;
            } else if (maleUnderwear) {
                if (BindPosition.y > underwearFit.x && BindPosition.y < underwearFit.y) discard;
            } else {
                float ry = 92.5 + (BindPosition.y-underwearFit.x)*10.5/max(underwearFit.y-underwearFit.x,1.0);
                float waist = 103.0 + 0.10*abs(BindPosition.x);
                float d = ry-92.5;
                float frontWidth = 1.6 + .30*d + .028*d*d;
                float backWidth = max(.55,1.6-d*.42);
                bool band = ry>=103.0 && ry<=107.0 && ry>=waist && ry<=waist+1.0;
                bool front = BindPosition.z>=-3.0 && ry>=92.5 && ry<=105.0 && ry<=waist && abs(BindPosition.x)<=frontWidth;
                bool back = BindPosition.z<=-3.0 && ry>=92.5 && ry<=105.0 && ry<=waist && abs(BindPosition.x)<=backWidth;
                if ((band || front || back) && CoverageThighWeight < .45) discard;
            }
        }
        if (torso && (clothingMask & (1 << 2)) != 0 && (clothingMask & 1) == 0) {
            if (!fittedUnderwear) {
                if (BindPosition.y>125.1 && BindPosition.y<142.2) discard;
            } else if (!maleUnderwear) {
                float x = abs(BindPosition.x)*13.0/underwearFit.z;
                float y = BindPosition.y;
                bool front = x<=10.5 && BindPosition.z>=-2.0 && y>=132.5+.012*x*x && y<=140.0-.015*x*x;
                bool back = x<=13.0 && BindPosition.z<=-2.0 && y>=129.0 && y<=132.0;
                bool strap = x>=7.5 && x<=9.5 && ((BindPosition.z>=-2.0 && y>=139.0 && y<=151.0) || (BindPosition.z<=-2.0 && y>=131.0 && y<=151.0));
                if (front || back || strap) discard;
            }
        }
        if ((clothingMask & (1 << 7)) != 0 && BindPosition.y < bootTop) discard;
    }
    vec3 albedo = SrgbToLinear(objectColor);
    if (!textured && Garment != 0 && Garment != 5) {
        vec3 cloth = vec3(0.22, 0.28, 0.18);
        if (Garment == 2) cloth = vec3(0.25, 0.28, 0.20);
        if (Garment == 3 || Garment == 4 || Garment == 10) cloth = vec3(0.07, 0.08, 0.09);
        if (Garment == 6) cloth = vec3(0.16, 0.19, 0.12);
        if (Garment == 7) cloth = vec3(0.21, 0.25, 0.16);
        if (Garment == 8) cloth = vec3(0.055, 0.06, 0.05);
        albedo = SrgbToLinear(cloth) * min(1.0, objectColor.r / 0.77);
    }
    if (textured) {
        // Match combat_trousers' bind-space hems in Tools/create_tactical_outfit.py.
        // Hide only covered skin; keep feet and the body above the waistband visible.
        // Interpolating bind position also clips triangles that cross either hem.
        if (Garment == 5 && (clothingMask & 2) != 0 &&
            BindPosition.y >= 12.5 && BindPosition.y <= 117.0) discard;
        vec4 texel = texture(diffuseTexture, UV);
        // Permanent dark base layer replaces masked skin when the shirt is removed.
        if (Garment == 5 && (clothingMask & 1) == 0 && texel.a < 0.35)
            texel = vec4(SrgbToLinear(vec3(0.12, 0.14, 0.17)), 1.0);
        if (texel.a < 0.35) discard;
        albedo *= texel.rgb;
    }
    if (skinned && equipmentTextured && Garment != 0 && Garment != 5) {
        vec4 equipment = texture(equipmentTexture, UV);
        if (equipment.a < 0.35) discard;
        albedo = equipment.rgb * min(1.0, objectColor.r / 0.77);
    }

    if(skinned && appearanceEnabled && (Garment==0 || Garment==5)) {
        vec2 skinUV=fract(BindPosition.xy*vec2(.043,.037));
        vec2 hairUV=fract(BindPosition.xy*vec2(.036,.017));
        vec3 skin=texture(appearanceTexture,vec2((.02+.96*skinUV.x)/3.0,.02+.96*skinUV.y)).rgb;
        vec3 hair=texture(appearanceTexture,vec2((1.02+.96*hairUV.x)/3.0,.02+.96*hairUV.y)).rgb;
        vec3 body=mix(skin,hair,clamp(SurfaceMasks.x,0.0,1.0));
        int eye=abs(BindPosition.x-eyeLayout[0].x)<abs(BindPosition.x-eyeLayout[1].x)?0:1;
        vec2 uv=(BindPosition.xy-eyeLayout[eye].xy)/(2.0*eyeLayout[eye].zw)+.5;
        // Mirror one master eye stencil across the face centreline, as with
        // symmetric texture projection in a painter workflow.
        vec2 stencilUV=uv;
        if(eyeLayout[eye].x<0.0) stencilUV.x=1.0-stencilUV.x;
        vec3 eyeColor=texture(appearanceTexture,vec2((2.002+clamp(stencilUV.x,0.0,1.0)*.996)/3.0,clamp(stencilUV.y,.002,.998))).rgb;
        // Raised eye geometry stays unchanged: these are makeup/eyebrow layers
        // in bind space, so they follow the face through all character poses.
        float lateral=uv.x*2.0-1.0;
        float upper=.5+.5*sqrt(max(0.0,1.0-lateral*lateral));
        float lash=smoothstep(upper-.13,upper-.055,uv.y);
        eyeColor=mix(eyeColor,vec3(.020,.013,.018),lash*.93*lashStrength);
        body=mix(body,eyeColor,clamp(SurfaceMasks.y,0.0,1.0));
        float browX=(BindPosition.x-eyeLayout[eye].x)/(eyeLayout[eye].z*.92);
        float browY=eyeLayout[eye].y+eyeLayout[eye].w+ .65+.25*(1.0-browX*browX)+.12*sign(eyeLayout[eye].x)*browX;
        float brow=(1.0-smoothstep(.045,.10,abs(BindPosition.y-browY)))*(1.0-smoothstep(.78,1.0,abs(browX)))*.82;
        brow*=smoothstep(.15,.55,BindNormal.z)*step(2.0,BindPosition.z)*(1.0-clamp(SurfaceMasks.x*4.0,0.0,1.0));
        body=mix(body,max(hair*.14,vec3(.027,.018,.016)),brow);
        float outer=sign(eyeLayout[eye].x)*(BindPosition.x-eyeLayout[eye].x)-eyeLayout[eye].z;
        float wingY=eyeLayout[eye].y+outer*.5;
        float wing=(1.0-smoothstep(.045,.10,abs(BindPosition.y-wingY)))*smoothstep(-.10,.05,outer)*(1.0-smoothstep(.20,.50,outer));
        wing*=smoothstep(.25,.60,BindNormal.z)*step(2.0,BindPosition.z)*(1.0-clamp(SurfaceMasks.x*4.0,0.0,1.0));
        body=mix(body,vec3(.020,.013,.018),wing*.85*lashStrength);
        float lashStrokes=0.0;
        for(int i=0;i<3;++i) {
            float side=sign(eyeLayout[eye].x),u=.42+float(i)*.20;
            vec2 start=vec2(eyeLayout[eye].x+side*eyeLayout[eye].z*u,
                eyeLayout[eye].y+eyeLayout[eye].w*sqrt(max(0.0,1.0-u*u)));
            vec2 delta=vec2(side*(.12+float(i)*.075),.20+float(i)*.06);
            float t=clamp(dot(BindPosition.xy-start,delta)/dot(delta,delta),0.0,1.0);
            float distance=length(BindPosition.xy-start-delta*t);
            float thickness=mix(.045,.004,t);
            lashStrokes=max(lashStrokes,1.0-smoothstep(thickness,thickness+.015,distance));
        }
        lashStrokes*=smoothstep(.25,.60,BindNormal.z)*step(2.0,BindPosition.z)*(1.0-clamp(SurfaceMasks.x*4.0,0.0,1.0))*lashStrength;
        body=mix(body,vec3(.020,.013,.018),lashStrokes);
        albedo=body*appearanceShade;
    }
    vec3 norm = normalize(Normal);
    vec3 sunDir = normalize(-lightDirection);
    float sunDiffuse = max(dot(norm, sunDir), 0.0);
    float fillDiffuse = max(dot(norm, normalize(lightPos - FragPos)), 0.0);
    float skyFactor = clamp(norm.y * 0.5 + 0.5, 0.0, 1.0);
    vec3 ambient = ambientColor * mix(.45,1.1,skyFactor);
    vec3 lighting = ambient + lightColor * sunDiffuse * 0.9 + vec3(0.12) * fillDiffuse * daylight;
    vec3 color = albedo * (lighting+localLights(FragPos,norm));

    float distanceToCamera = length(viewPos - FragPos);
    float fogAmount = smoothstep(120.0, 700.0, distanceToCamera);
    color = mix(color, SrgbToLinear(fogColor), fogAmount);

    FragColor = vec4(LinearToSrgb(AcesToneMap(color)), opacity);
}
