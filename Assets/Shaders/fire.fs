#version 330 core
in vec2 uv;
in float age,seed;
flat in int kind;
uniform float time;
out vec4 FragColor;
float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.0),f.x),f.y);}
void main(){
    float fade=sin(age*3.14159),radius=length(uv);
    if(kind==0){
        float smoke=1.0-smoothstep(.25,1.0,radius+noise(uv*4.0+seed*20.0+time*.4)*.25);
        FragColor=vec4(vec3(.13,.14,.15),smoke*fade*.12);
    }else if(kind==1){
        float warp=noise(uv*vec2(4,7)+vec2(seed*19.0,-time*4.0));
        float taper=mix(.95,.18,(uv.y+1.0)*.5);
        float flame=1.0-smoothstep(taper*.35,taper,abs(uv.x+(warp-.5)*.35));
        flame*=1.0-smoothstep(.4,1.0,abs(uv.y));
        vec3 color=mix(vec3(1,.72,.12),vec3(.95,.09,.005),age);
        color=mix(color,vec3(1,.93,.6),pow(max(0.0,1.0-radius),3.0)*.5);
        FragColor=vec4(color,flame*fade*.38);
    }else FragColor=vec4(1,.35,.025,(1.0-smoothstep(.1,1.0,radius))*fade*.9);
    if(FragColor.a<.003)discard;
}
