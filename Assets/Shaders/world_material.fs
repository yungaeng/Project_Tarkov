#version 330 core
in vec3 position,normal;
in vec2 textureUV;
uniform bool atlasMaterial;
uniform float assetMetallic,assetEmission;
uniform sampler2D roughnessMap;
uniform sampler2D diffuseMap,normalMap,armMap;
uniform vec3 viewPos,tint;
uniform vec3 lightDirection,lightColor,ambientColor,fogColor;
uniform float tileScale;
uniform int materialKind;
out vec4 FragColor;
const float PI=3.14159265;
vec3 sampleTri(sampler2D map,vec3 p,vec3 weights) {
    return texture(map,p.zy).rgb*weights.x+texture(map,p.xz).rgb*weights.y+texture(map,p.xy).rgb*weights.z;
}
float hash(vec2 p) { return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
float noise(vec2 p) {
    vec2 q=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);
    return mix(mix(hash(q),hash(q+vec2(1,0)),f.x),mix(hash(q+vec2(0,1)),hash(q+1.0),f.x),f.y);
}
vec3 srgb(vec3 x) {
    return mix(x*12.92,1.055*pow(max(x,vec3(0)),vec3(1.0/2.4))-.055,greaterThan(x,vec3(.0031308)));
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

void main() {
    if(atlasMaterial) {
        vec3 geometric=normalize(normal);
        vec3 a=texture(diffuseMap,textureUV).rgb;
        vec3 mapped=texture(normalMap,textureUV).rgb*2.0-1.0;mapped.y=-mapped.y;
        vec3 dx=dFdx(position),dy=dFdy(position);vec2 ux=dFdx(textureUV),uy=dFdy(textureUV);
        float determinant=ux.x*uy.y-ux.y*uy.x;
        vec3 n=geometric;
        if(abs(determinant)>.00000001) {
            vec3 t=normalize((dx*uy.y-dy*ux.y)/determinant);t=normalize(t-geometric*dot(t,geometric));
            vec3 b=normalize((-dx*uy.x+dy*ux.x)/determinant);
            n=normalize(t*mapped.x+b*mapped.y+geometric*mapped.z);
        }
        if(!gl_FrontFacing)n=-n;
        float rough=clamp(texture(roughnessMap,textureUV).r,.16,1.0);
        vec3 l=normalize(-lightDirection),v=normalize(viewPos-position),h=normalize(l+v);
        float nl=max(dot(n,l),0.0),nh=max(dot(n,h),0.0);
        vec3 spec=mix(vec3(.04),a,assetMetallic)*pow(nh,mix(120.0,4.0,rough))*(1.0-rough)*.8;
        vec3 color=a*(ambientColor+lightColor*nl*.85+localLights(position,n))+spec*lightColor;
        color+=a*assetEmission;
        float fog=smoothstep(120.0,700.0,length(viewPos-position));color=mix(color,pow(fogColor,vec3(2.2)),fog);
        color=clamp((color*(2.51*color+.03))/(color*(2.43*color+.59)+.14),0.0,1.0);
        FragColor=vec4(srgb(color),1);return;
    }
    if(materialKind==7) {
        vec3 glow=tint*2.8;
        glow=clamp((glow*(2.51*glow+.03))/(glow*(2.43*glow+.59)+.14),0.0,1.0);
        FragColor=vec4(srgb(glow),1);return;
    }
    vec3 geometric=normalize(normal);
    vec3 weights=pow(abs(geometric),vec3(8));weights/=max(dot(weights,vec3(1)),.001);
    vec3 p=position*tileScale;
    vec3 albedo=sampleTri(diffuseMap,p,weights);
    if(materialKind==6) {
        float weave=sin(position.x*700.0+position.y*190.0)*sin(position.z*650.0+position.y*210.0);
        float filtering=1.0-clamp(length(fwidth(position))*400.0,0.0,1.0);
        albedo=pow(tint,vec3(2.2))*(.85+.15*noise(position.xz*9.0)+weave*.035*filtering);
    }
    if(materialKind==9) albedo=pow(tint,vec3(2.2))*mix(.96,1.04,noise(position.yz*65.0));
    if(materialKind==10) {
        float patches=noise(position.xz*.22)*.65+noise(position.xz*2.7)*.35;
        float blades=noise(position.xz*35.0);
        albedo=mix(vec3(.02,.045,.009),vec3(.055,.10,.025),patches)*mix(.8,1.15,blades);
    }
    // Retain container paint variation while keeping scanned material colour readable.
    albedo*=mix(vec3(.9),clamp(tint*2.0,vec3(.45),vec3(1.25)),materialKind==2?.55:.2);
    float macro=noise(position.xz*.11);
    albedo*=mix(.84,1.08,macro);
    if(materialKind==5) albedo*=mix(vec3(.55,.69,.46),vec3(.9,.85,.7),noise(position.xz*.035));
    if(materialKind<4) {
        float damp=(1.0-smoothstep(.05,1.1,max(position.y,0.0)))*(.3+.7*noise(position.xz*.7));
        albedo*=1.0-damp*.25;
    }
    vec3 nx=texture(normalMap,p.zy).rgb*2.0-1.0;
    vec3 ny=texture(normalMap,p.xz).rgb*2.0-1.0;
    vec3 nz=texture(normalMap,p.xy).rgb*2.0-1.0;
    nx=vec3(nx.z*sign(geometric.x),nx.y,nx.x);
    ny=vec3(ny.x,ny.z*sign(geometric.y),ny.y);
    nz=vec3(nz.x,nz.y,nz.z*sign(geometric.z));
    vec3 n=normalize(mix(geometric,normalize(nx*weights.x+ny*weights.y+nz*weights.z),.65));
    if(materialKind==6 || materialKind==9) n=geometric;
    if(!gl_FrontFacing) n=-n;
    vec3 arm=sampleTri(armMap,p,weights);
    if(materialKind==6) arm=vec3(1,.93,0);
    if(materialKind==9) arm=vec3(1,.43,.05);
    if(materialKind==10) arm=vec3(1,.98,0);
    float rough=clamp(arm.g,.28,.98),metal=(materialKind==2 || materialKind==9)?arm.b:0.0;
    vec3 l=normalize(-lightDirection),v=normalize(viewPos-position),h=normalize(l+v);
    float nl=max(dot(n,l),0.0),nv=max(dot(n,v),.001),nh=max(dot(n,h),0.0);
    float a=rough*rough,a2=a*a,den=nh*nh*(a2-1.0)+1.0;
    float distribution=a2/max(PI*den*den,.001);
    float k=(rough+1.0)*(rough+1.0)/8.0;
    float visibility=nv/(nv*(1.0-k)+k)*nl/(nl*(1.0-k)+k);
    vec3 f0=mix(vec3(.04),albedo,metal);
    vec3 fresnel=f0+(1.0-f0)*pow(1.0-max(dot(h,v),0.0),5.0);
    vec3 specular=distribution*visibility*fresnel/max(4.0*nv*nl,.001);
    vec3 color=((1.0-fresnel)*(1.0-metal)*albedo/PI+specular)*lightColor*3.1*nl;
    color+=albedo*ambientColor*mix(.7,1.1,max(geometric.y,0.0))*mix(.55,1.0,arm.r);
    color+=albedo*localLights(position,n);
    float fog=smoothstep(120.0,700.0,length(viewPos-position));
    color=mix(color,pow(fogColor,vec3(2.2)),fog);
    color=clamp((color*(2.51*color+.03))/(color*(2.43*color+.59)+.14),0.0,1.0);
    FragColor=vec4(srgb(color),1);
}
