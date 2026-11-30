#version 330 core
in vec3 worldPos,normal;
in vec2 uv;
uniform sampler2D diffuseTexture;
uniform vec3 viewPos;
uniform vec3 lightDirection,lightColor,ambientColor,fogColor;
out vec4 FragColor;
vec3 linearToSrgb(vec3 x) {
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
    vec4 surface=texture(diffuseTexture,uv,-.65);
    if(surface.a<.22) discard;
    vec3 n=normalize(normal)*(gl_FrontFacing?1.0:-1.0);
    vec3 light=normalize(-lightDirection);
    float diffuse=max(dot(n,light),0.0);
    float transmission=pow(max(dot(-n,light),0.0),2.0)*.22;
    vec3 color=surface.rgb*(ambientColor*1.2+(diffuse*.68+transmission)*lightColor);
    color+=surface.rgb*localLights(worldPos,n);
    float fog=smoothstep(85.0,235.0,length(viewPos-worldPos));
    color=mix(color,pow(fogColor,vec3(2.2)),fog);
    color=clamp((color*(2.51*color+.03))/(color*(2.43*color+.59)+.14),0.0,1.0);
    FragColor=vec4(linearToSrgb(color),1);
}
