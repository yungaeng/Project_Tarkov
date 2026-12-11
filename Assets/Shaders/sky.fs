#version 330 core
in vec2 screen;
uniform mat4 inverseCamera;
uniform vec3 sunDirection,moonDirection,zenithColor,horizonColor;
uniform float daylight,time;
out vec4 FragColor;
float hash(vec2 p) {return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float noise(vec2 p) {
    vec2 i=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.0),f.x),f.y);
}
float cloud(vec2 p) {
    return noise(p)*.55+noise(p*2.03)*.27+noise(p*4.07)*.13+noise(p*8.13)*.05;
}
vec3 linear(vec3 c) {return pow(c,vec3(2.2));}
vec3 srgb(vec3 c) {return pow(max(c,vec3(0)),vec3(1.0/2.2));}
void main() {
    vec4 point=inverseCamera*vec4(screen,1,1);vec3 ray=normalize(point.xyz/point.w);
    float elevation=max(ray.y,0.0);
    vec3 color=mix(linear(horizonColor),linear(zenithColor),pow(elevation,.45));
    float sun=max(dot(ray,sunDirection),0.0);
    color+=vec3(1,.45,.14)*pow(sun,48.0)*.25*daylight;
    float sunDisk=smoothstep(.9997,.9999,sun)*smoothstep(-.04,.03,sunDirection.y);
    color+=vec3(3.5,2.6,1.5)*sunDisk;
    float moon=max(dot(ray,moonDirection),0.0);
    float moonDisk=smoothstep(.99972,.99985,moon)*smoothstep(-.02,.06,moonDirection.y);
    color+=vec3(.68,.78,1.0)*moonDisk*(1.0-daylight);
    // Fixed celestial directions prevent stars from swimming with camera motion.
    vec2 celestial=vec2(atan(ray.z,ray.x)*.159155+.5,asin(clamp(ray.y,-1.0,1.0))*.31831+.5);
    vec2 star=celestial*vec2(1500,750),cell=floor(star);
    float stars=step(.9982,hash(cell))*pow(max(0.0,1.0-length(fract(star)-.5)*2.0),4.0);
    color+=vec3(.65,.75,1.0)*stars*(1.0-daylight)*smoothstep(0.0,.15,ray.y);
    if(ray.y>.015) {
        vec2 plane=ray.xz/max(ray.y,.055)*1.4+vec2(time*.002,time*.0006);
        float cover=smoothstep(.49,.72,cloud(plane))*smoothstep(.015,.2,ray.y);
        vec3 clouds=mix(vec3(.015,.022,.04),vec3(.65,.69,.73),daylight);
        color=mix(color,clouds,cover*.85);
    }
    color=mix(linear(horizonColor),color,smoothstep(-.08,.035,ray.y));
    // Distant layered ridges are pinned to world azimuth and share the day/night atmosphere.
    float azimuth=atan(ray.z,ray.x);
    // The coast faces southwest. Keep that half of the horizon open to sea;
    // mountain silhouettes belong to the northern/eastern land directions.
    float seaFacing=smoothstep(-.18,.16,dot(ray.xz/max(length(ray.xz),.0001),normalize(vec2(-.59,.81))));
    for(int layer=0;layer<3;++layer) {
        float phase=float(layer)*4.7;
        float ridge=.035+float(layer)*.012+.055*pow(.5+.5*sin(azimuth*5.0+phase),2.0)
            +.032*noise(vec2(sin(azimuth)*13.0+phase,cos(azimuth)*13.0));
        ridge+=.02*abs(sin(azimuth*17.0+phase));
        float coverage=1.0-smoothstep(ridge-.002,ridge+.002,ray.y);
        coverage*=smoothstep(-.008,.012,ray.y);
        coverage*=1.0-seaFacing;
        vec3 mountain=mix(vec3(.009,.015,.023),vec3(.065,.105,.115),daylight);
        mountain=mix(mountain,linear(horizonColor),.62-float(layer)*.14);
        mountain*=.87+.13*noise(vec2(sin(azimuth)*31.0+phase,cos(azimuth)*31.0+ray.y*90.0));
        color=mix(color,mountain,coverage);
    }
    color=clamp((color*(2.51*color+.03))/(color*(2.43*color+.59)+.14),0.0,1.0);
    FragColor=vec4(srgb(color),1);
}
