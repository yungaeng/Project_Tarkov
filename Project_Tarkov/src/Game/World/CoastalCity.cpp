#include "CoastalCity.h"
#include "IndustrialZone.h"
#include "TreeRootSupport.h"
#include "../../Core/RuntimePaths.h"
#include <fstream>
#include <sstream>
#include <stdexcept>
#include <array>
#include <cstring>
#include <limits>

namespace {
struct Hill {float x,z,rx,rz,height,base=0;};
struct Window {std::string id;float start,end;};
struct Data {std::vector<glm::vec2> land,shore;std::vector<Hill> hills;std::vector<Window> windows;std::vector<CoastalCity::WalkIn> walkins;std::vector<float> soil;};
const Data& Map() {
    static const Data data=[] {
        Data d;std::ifstream in(RuntimePaths::Asset("Maps/IndustrialZone/coastal.layout"));
        std::string line,tag;int version=0;
        if(!(in>>tag>>version)||tag!="COASTAL"||version!=1)throw std::runtime_error("Invalid coastal map header");
        std::getline(in,line);
        while(std::getline(in,line)) {
            std::istringstream row(line);if(!(row>>tag)||tag[0]=='#')continue;
            if(tag=="land"||tag=="shore") {glm::vec2 p;if(!(row>>p.x>>p.y)||!std::isfinite(p.x)||!std::isfinite(p.y))throw std::runtime_error("Invalid coastline point");(tag=="land"?d.land:d.shore).push_back(p);}
            else if(tag=="hill") {Hill h;if(!(row>>h.x>>h.z>>h.rx>>h.rz>>h.height>>h.base)||h.rx<=0||h.rz<=0)throw std::runtime_error("Invalid coastal hill");d.hills.push_back(h);}
            else if(tag=="exit") {Window w;if(!(row>>w.id>>w.start>>w.end)||w.start<0||w.start>=w.end||w.end>1500)throw std::runtime_error("Invalid exit window");d.windows.push_back(w);}
            else if(tag=="walkin") {CoastalCity::WalkIn w;if(!(row>>w.id>>w.position.x>>w.position.y>>w.position.z>>w.yaw>>w.scale>>w.type>>w.floorHeight)||w.scale<=0||(w.type!=2&&w.type!=3)||w.floorHeight<0)throw std::runtime_error("Invalid walk-in building");d.walkins.push_back(w);}
            else throw std::runtime_error("Unknown coastal map field: "+tag);
            std::string extra;if(row>>extra)throw std::runtime_error("Trailing coastal map field");
        }
        if(d.land.size()<3||d.shore.size()<2||d.windows.empty()||d.walkins.empty())throw std::runtime_error("Incomplete coastal map");
        std::ifstream ground(RuntimePaths::Asset("Models/CoastalCity/foothills.bin"),std::ios::binary);
        char magic[8]{};std::uint32_t nx=0,nz=0;float x0=0,z0=0,step=0;
        ground.read(magic,8);ground.read(reinterpret_cast<char*>(&nx),4);ground.read(reinterpret_cast<char*>(&nz),4);
        ground.read(reinterpret_cast<char*>(&x0),4);ground.read(reinterpret_cast<char*>(&z0),4);ground.read(reinterpret_cast<char*>(&step),4);
        if(!ground||std::memcmp(magic,"TKSOIL02",8)||nx!=201||nz!=289||x0!=-250||z0!=-360||step!=2.5f)throw std::runtime_error("Invalid foothill height grid");
        d.soil.resize(nx*nz);ground.read(reinterpret_cast<char*>(d.soil.data()),d.soil.size()*sizeof(float));
        if(!ground||ground.peek()!=std::char_traits<char>::eof()||!std::all_of(d.soil.begin(),d.soil.end(),[](float h){return std::isfinite(h);}))throw std::runtime_error("Invalid foothill heights");
        return d;
    }();return data;
}
bool Inside(glm::vec2 p,const std::vector<glm::vec2>& poly) {
    bool result=false;
    for(std::size_t i=0,j=poly.size()-1;i<poly.size();j=i++) {
        const auto a=poly[i],b=poly[j];
        if((a.y>p.y)!=(b.y>p.y) && p.x<(b.x-a.x)*(p.y-a.y)/(b.y-a.y)+a.x)result=!result;
    }return result;
}
template<class T> void Read(std::ifstream& in,T& value) {in.read(reinterpret_cast<char*>(&value),sizeof(value));if(!in)throw std::runtime_error("Truncated coastal mesh");}
}

namespace CoastalCity {
const std::vector<WalkIn>& WalkIns(){return Map().walkins;}
bool IsLand(float x,float z) {
    if(x<-250||x>250||z<-360||z>360)return false;
    const auto& shore=Map().shore;
    // The coast is monotonic eastward; land lies north of every segment.
    for(std::size_t i=1;i<shore.size();++i)if(x>=shore[i-1].x&&x<=shore[i].x) {
        const float t=(x-shore[i-1].x)/(shore[i].x-shore[i-1].x);
        return z<=shore[i-1].y+(shore[i].y-shore[i-1].y)*t;
    }
    return true;
}
float Height(float x,float z) {
    if(x<-250||x>250||z<-360||z>360)return -std::numeric_limits<float>::infinity();
    // Same vertices and diagonal as the rendered foothill mesh, including hills.
    const float gx=(x+250)/2.5f,gz=(z+360)/2.5f;
    const int ix=(std::min)(199,static_cast<int>(gx)),iz=(std::min)(287,static_cast<int>(gz));
    const float u=gx-ix,v=gz-iz;const auto& h=Map().soil;
    const float a=h[iz*201+ix],b=h[iz*201+ix+1],c=h[(iz+1)*201+ix],d=h[(iz+1)*201+ix+1];
    return u+v<=1?a+(b-a)*u+(c-a)*v:d+(c-d)*(1-u)+(b-d)*(1-v);
}

bool ExitOpen(const std::string& id,float elapsed) {
    if(!std::isfinite(elapsed))return false;
    for(const auto& w:Map().windows)if(w.id==id&&elapsed>=w.start&&elapsed<w.end)return true;
    return false;
}
float NextExitChange(const std::string& id,float elapsed) {
    float next=std::numeric_limits<float>::infinity();
    for(const auto& w:Map().windows)if(w.id==id)for(float t:{w.start,w.end})if(t>elapsed)next=(std::min)(next,t);
    return next;
}
void Build(CollisionWorld& world,std::vector<WorldGeometry::Block>& blocks) {
    world.Clear();blocks.clear();world.SetGroundSampler(Height);
    std::ifstream input(RuntimePaths::Asset("Maps/IndustrialZone/coastal-collision.layout"));
    std::string tag,line;int version=0;
    if(!(input>>tag>>version)||tag!="COLLISION"||version!=1)throw std::runtime_error("Invalid coastal collision header");
    std::getline(input,line);std::size_t count=0;
    while(std::getline(input,line)) {
        std::istringstream row(line);glm::vec3 p,s;float yaw=0;std::string extra;
        if(!(row>>tag))continue;
        if(tag!="box"||!(row>>p.x>>p.y>>p.z>>s.x>>s.y>>s.z>>yaw)||(row>>extra)||!std::isfinite(yaw)||
            !std::isfinite(p.x)||!std::isfinite(p.y)||!std::isfinite(p.z)||s.x<=0||s.y<=0||s.z<=0)throw std::runtime_error("Invalid coastal collision box");
        world.AddBox(BoxCollision::Make(p,s,yaw));++count;
    }
    if(count<100)throw std::runtime_error("Incomplete coastal collision");
    // Coast containment uses the exact authored shoreline, with visible low quay rails.
    const auto& shore=Map().shore;
    for(std::size_t i=1;i<shore.size();++i) {
        const auto a=shore[i-1],b=shore[i];const auto delta=b-a;
        const float length=glm::length(delta),yaw=glm::degrees(std::atan2(delta.x,delta.y));
        const auto& port=*std::find_if(IndustrialZone::Points().begin(),IndustrialZone::Points().end(),[](const IndustrialZone::Poi& p){return p.id=="CP7";});
        const int count=static_cast<int>(std::ceil(length));
        for(int j=0;j<count;++j) {
            const auto mid=a+delta*((j+.5f)/count);const auto local=IndustrialZone::ToLocal(port,{mid.x,0,mid.y});
            if(std::abs(local.x)<16 && local.z>18 && local.z<60)continue;
            const glm::vec3 p(mid.x,.45f,mid.y),size(.28f,.9f,length/count+.01f);
            world.AddBox(BoxCollision::Make(p,size,yaw));
            // The continuous curved seawall is authored in the city mesh.
        }
    }
    for(const auto& exit:IndustrialZone::Exits()) {
        blocks.push_back({exit.position+glm::vec3(8,1.7f,0),{.16f,3.4f,.16f},{.3f,.32f,.3f}});
    }
    for(float side:{-1.f,1.f}) {
        world.AddBox(BoxCollision::Make({side*250.4f,8,0},{.8f,20,722},0));
        world.AddBox(BoxCollision::Make({0,8,side*360.4f},{502,20,.8f},0));
    }
}
void AddDetails(CollisionWorld& world,std::vector<WorldGeometry::Block>& blocks) {
    // Continue the water beyond the map rectangle to a real, level sea horizon.
    // Authored land and its outer skirts occlude this uncollidable sea surface.
    blocks.push_back({{0,-.22f,0},{8000,.1f,8000},{.06f,.15f,.22f},WorldGeometry::Shape::Box,{},WorldGeometry::Material::None});
    // Ground the outer mountain silhouettes on terrain that continues beyond
    // the playable border, instead of leaving isolated rocks against the sky.
    // Keep forest meshes/collision outside the city and its paved approach.
    for(int z=-345;z<280;z+=12)for(int x=-235;x<240;x+=12) {
        const float px=x+3*std::sin(float(x*3+z)),pz=z+3*std::cos(float(x-z*2));
        if(!IsLand(px,pz))continue;
        bool onHill=false;
        for(const auto& hill:Map().hills){const float u=(px-hill.x)/hill.rx,v=(pz-hill.z)/hill.rz;if(u*u+v*v<.94f){onHill=true;break;}}
        if(Inside({px,pz},Map().land)&&!onHill)continue;
        bool near=false;
        for(const auto& p:IndustrialZone::Points())if(glm::length(glm::vec2(px-p.position.x,pz-p.position.z))<22){near=true;break;}
        const auto& main=IndustrialZone::MainCheckpoint();const auto local=IndustrialZone::ToLocal(main,{px,0,pz});
        if(near||(std::abs(local.x)<18 && local.z>-25 && local.z<370)||
            (local.z>=-62&&local.z<=-18&&local.x>-35&&local.x<14))continue;
        const float h=(onHill?6.f:9.f)+3.f*std::abs(std::sin(float(x+z)));
        const float ground=Height(px,pz);
        const float variation=(std::max)({std::abs(Height(px+1,pz)-ground),std::abs(Height(px-1,pz)-ground),std::abs(Height(px,pz+1)-ground),std::abs(Height(px,pz-1)-ground)});
        if(variation>1)continue; // Bare steep mountain faces; trees belong on soil.
        const glm::vec3 p(px,TreeRootSupport::Base({px,ground,pz},h,float((x+z)%360)),pz);
        blocks.push_back({p,{h,h,h},{1,1,1},WorldGeometry::Shape::Pine,{0,float((x+z)%360),0},WorldGeometry::Material::None});
        world.AddBox(BoxCollision::Make(p+glm::vec3(0,h*.4f,0),{.5f,h*.8f,.5f},0));
    }
}
void AppendMeshes(std::vector<WorldGeometry::Batch>& batches) {
    std::ifstream in(RuntimePaths::Asset("Models/CoastalCity/city.bin"),std::ios::binary);
    char magic[8]{};in.read(magic,8);std::uint32_t groups=0;Read(in,groups);
    if(std::memcmp(magic,"TKCITY01",8)!=0||groups==0||groups>10000)throw std::runtime_error("Invalid coastal mesh header");
    for(std::uint32_t i=0;i<groups;++i) {
        glm::vec3 color;Read(in,color.x);Read(in,color.y);Read(in,color.z);std::uint32_t count;Read(in,count);
        if(!count||count%3||count>3000000)throw std::runtime_error("Invalid coastal vertex count");
        std::vector<Vertex> vertices;vertices.reserve(count);
        glm::vec3 low((std::numeric_limits<float>::max)()),high(-(std::numeric_limits<float>::max)());
        for(std::uint32_t j=0;j<count;++j) {
            std::array<float,8> v;in.read(reinterpret_cast<char*>(v.data()),sizeof(v));
            if(!in||!std::all_of(v.begin(),v.end(),[](float f){return std::isfinite(f);}))throw std::runtime_error("Invalid coastal vertex");
            Vertex vertex{{v[0],v[1],v[2]},{v[3],v[4],v[5]},{v[6],v[7]}};
            // Lift only harbour concrete surfaces above the shared quay/terrain
            // plane. Without this separation, terrain and concrete triangles
            // produce depth fighting at the waterfront camera angle.
            const float dx=v[0]-2.511f,dz=v[2]-150.922f;
            const float c=std::cos(glm::radians(-36.031877f));
            const float s=std::sin(glm::radians(-36.031877f));
            const float localX=dx*c-dz*s;
            const float localZ=dx*s+dz*c;
            const bool harbourConcrete=
                std::abs(color.x-.459f)<.004f&&std::abs(color.y-.459f)<.004f&&std::abs(color.z-.420f)<.004f &&
                std::abs(localX)<18.f&&localZ>0.f&&localZ<32.f&&v[1]>=-.005f&&v[1]<.03f;
            if(harbourConcrete)vertex.pos.y=.025f;
            low=glm::min(low,vertex.pos);high=glm::max(high,vertex.pos);vertices.push_back(vertex);
        }
        batches.emplace_back();auto& batch=batches.back();batch.color=color;batch.low=low;batch.high=high;batch.mesh.Create(vertices);
    }
    if(in.peek()!=std::char_traits<char>::eof())throw std::runtime_error("Trailing coastal mesh data");
}
}
