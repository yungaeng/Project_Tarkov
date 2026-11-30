#include "WorldGeometry.h"
#include "../Game/World/RaidTerrain.h"
namespace WorldGeometry {
    namespace {
        Material ResolveMaterial(const Block& b) {
            if (b.material!=Material::Auto) return b.material;
            const auto c=b.color;
            // Preserve signage, fire, screens and coloured gameplay markers.
            if (c.r>.7f || c.g>.55f || (c.g>c.r*1.25f && c.g>c.b*1.8f)) return Material::None;
            if (b.size.x>100 && b.size.z>100 && b.center.y<0) return Material::Ground;
            if (b.size.y<.05f && c.r<c.b) return Material::Asphalt;
            if (b.size.y<.05f && c.r>c.b*1.3f) return Material::Ground;
            if (c.r>c.g*1.2f && c.g>c.b*1.2f) return c.r>.43f&&c.g>.30f?Material::Wood:Material::Metal;
            if (c.r>.38f && c.g>.38f) return Material::Concrete;
            if (c.b>=c.r || (c.b>c.g*.85f && c.r<.35f)) return Material::Metal;
            return Material::None;
        }
        std::vector<Vertex> BeveledBox(const glm::vec3& size) {
            std::vector<Vertex> result;
            const glm::vec3 half=size*.5f;
            const float radius=(std::min)(.045f,(std::min)(size.x,(std::min)(size.y,size.z))*.12f);
            auto triangle=[&](glm::vec3 a,glm::vec3 b,glm::vec3 c,glm::vec3 outward) {
                auto normal=glm::normalize(glm::cross(b-a,c-a));
                if(glm::dot(normal,outward)<0) {std::swap(b,c);normal=-normal;}
                for(auto p:{a,b,c}) result.push_back({p/size,normal*size,{0,0}});
            };
            auto quad=[&](glm::vec3 a,glm::vec3 b,glm::vec3 c,glm::vec3 d,glm::vec3 n) {triangle(a,b,c,n);triangle(a,c,d,n);};
            for(int axis=0;axis<3;++axis) for(float sign:{-1.f,1.f}) {
                const int u=(axis+1)%3,v=(axis+2)%3;
                glm::vec3 p[4],n(0);n[axis]=sign;
                for(int i=0;i<4;++i) {p[i]=glm::vec3(0);p[i][axis]=half[axis]*sign;p[i][u]=(i==0||i==3?-1.f:1.f)*(half[u]-radius);p[i][v]=(i<2?-1.f:1.f)*(half[v]-radius);}
                quad(p[0],p[1],p[2],p[3],n);
            }
            for(int along=0;along<3;++along) for(float su:{-1.f,1.f}) for(float sv:{-1.f,1.f}) {
                const int u=(along+1)%3,v=(along+2)%3;
                glm::vec3 p[4],n(0);n[u]=su;n[v]=sv;
                for(int i=0;i<4;++i) {p[i]=glm::vec3(0);p[i][along]=(i<2?-1.f:1.f)*(half[along]-radius);p[i][u]=(half[u]-(i==0||i==3?0:radius))*su;p[i][v]=(half[v]-(i==0||i==3?radius:0))*sv;}
                quad(p[0],p[1],p[2],p[3],n);
            }
            for(float x:{-1.f,1.f}) for(float y:{-1.f,1.f}) for(float z:{-1.f,1.f}) {
                const glm::vec3 signs(x,y,z),corner=(half-glm::vec3(radius))*signs;
                triangle(corner+glm::vec3(radius*x,0,0),corner+glm::vec3(0,radius*y,0),corner+glm::vec3(0,0,radius*z),signs);
            }
            return result;
        }
    }
    // Low-poly primitives have real surface normals, including faceted rocks.
    std::vector<Vertex> Primitive(Shape shape)
    {
        std::vector<Vertex> vertices;
        auto tri = [&](glm::vec3 a, glm::vec3 b, glm::vec3 c) {
            const auto cross=glm::cross(b-a,c-a);
            if (glm::length(cross)<.000001f) return;
            const auto normal=glm::normalize(cross);
            for (auto p : {a,b,c}) vertices.push_back({p,normal,{0,0}});
        };
        if (shape==Shape::Box) {
            const glm::vec3 v[]={{-.5f,-.5f,-.5f},{.5f,-.5f,-.5f},{.5f,.5f,-.5f},{-.5f,.5f,-.5f},
                {-.5f,-.5f,.5f},{.5f,-.5f,.5f},{.5f,.5f,.5f},{-.5f,.5f,.5f}};
            const int faces[][4]={{0,3,2,1},{4,5,6,7},{0,4,7,3},{1,2,6,5},{3,7,6,2},{0,1,5,4}};
            for (auto& f : faces) { tri(v[f[0]],v[f[1]],v[f[2]]); tri(v[f[0]],v[f[2]],v[f[3]]); }
        } else if (shape==Shape::DrumShell) {
            constexpr int sides=48;
            const float heights[]={-.5f,-.48f,-.36f,-.34f,-.31f,.23f,.26f,.29f,.48f,.5f};
            const float radii[]={.48f,.5f,.5f,.523f,.5f,.5f,.523f,.5f,.5f,.48f};
            auto ring=[&](int j,float y,float r) {
                const float a=6.2831853f*j/sides;
                r+=.005f*std::sin(a*5+y*13)*std::sin(a*3-y*7);
                return glm::vec3(r*std::cos(a),y,r*std::sin(a));
            };
            for(int j=0;j<sides;++j) {
                for(int k=0;k<9;++k) {
                    auto a=ring(j,heights[k],radii[k]),b=ring(j+1,heights[k],radii[k]);
                    auto c=ring(j+1,heights[k+1],radii[k+1]),d=ring(j,heights[k+1],radii[k+1]);
                    tri(a,d,c);tri(a,c,b);
                }
                auto a=ring(j,.5f,.48f),b=ring(j+1,.5f,.48f),c=ring(j+1,.5f,.456f),d=ring(j,.5f,.456f);
                tri(a,d,c);tri(a,c,b);
                auto e=ring(j,-.47f,.456f),f=ring(j+1,-.47f,.456f);
                tri(d,e,f);tri(d,f,c);tri({0,-.47f,0},f,e);
            }
        } else if (shape==Shape::TentFabric) {
            auto point=[](float t,float v,float side) {
                const float sag=std::sin(t*3.14159265f)*std::sin(v*3.14159265f);
                return glm::vec3(side*t*.5f,.5f-t-.045f*sag-.025f*std::sin(v*3.14159265f)*(1-t),v- .5f);
            };
            for(float side:{-1.f,1.f}) for(int i=0;i<12;++i) for(int j=0;j<20;++j) {
                auto a=point(i/12.f,j/20.f,side),b=point((i+1)/12.f,j/20.f,side);
                auto c=point((i+1)/12.f,(j+1)/20.f,side),d=point(i/12.f,(j+1)/20.f,side);
                if(side>0) {tri(a,d,c);tri(a,c,b);} else {tri(a,b,c);tri(a,c,d);}
            }
            // Closed end panels: the existing non-enterable tent collider stays truthful.
            tri({-.5f,-.5f,-.5f},{0,.5f,-.5f},{.5f,-.5f,-.5f});
            tri({.5f,-.5f,.5f},{0,.5f,.5f},{-.5f,-.5f,.5f});
        } else if (shape==Shape::Rock) {
            constexpr int sides=9;
            glm::vec3 rings[3][sides];
            for (int ring=0;ring<3;++ring) for (int j=0;j<sides;++j) {
                const float angle=6.2831853f*j/sides+ring*.19f;
                const float radius=(ring==1?.5f:.34f)*( .85f+.15f*std::sin(float(j*7+ring*3)) );
                rings[ring][j]={radius*std::cos(angle),-.35f+ring*.35f,radius*std::sin(angle)};
            }
            for (int j=0;j<sides;++j) {
                int next=(j+1)%sides;
                tri({0,-.5f,0},rings[0][j],rings[0][next]);
                tri({.07f,.5f,0},rings[2][next],rings[2][j]);
                for (int r=0;r<2;++r) {
                    tri(rings[r][j],rings[r+1][j],rings[r+1][next]);
                    tri(rings[r][j],rings[r+1][next],rings[r][next]);
                }
            }
        } else {
            constexpr int sides=12;
            for (int j=0;j<sides;++j) {
                float a=6.2831853f*j/sides, b=6.2831853f*(j+1)/sides;
                glm::vec3 lowA(.5f*std::cos(a),-.5f,.5f*std::sin(a));
                glm::vec3 lowB(.5f*std::cos(b),-.5f,.5f*std::sin(b));
                tri({0,-.5f,0},lowA,lowB);
                if (shape==Shape::Cone) tri(lowA,{0,.5f,0},lowB);
                else {
                    auto highA=lowA+glm::vec3(0,1,0), highB=lowB+glm::vec3(0,1,0);
                    tri(lowA,highA,highB); tri(lowA,highB,lowB);
                    tri({0,.5f,0},highB,highA);
                }
            }
        }
        return vertices;
    }

    void Bake(const std::vector<Block>& blocks, std::vector<Batch>& batches)
    {
        batches.clear();
        struct Pending {
            std::vector<Vertex> vertices;
            glm::vec3 color{1};
            Material material=Material::None;
            glm::vec3 low{(std::numeric_limits<float>::max)()}, high{-(std::numeric_limits<float>::max)()};
        };
        using Key=std::tuple<int,int,int,int,int,int>;
        std::map<Key,Pending> groups;
        const std::array<std::vector<Vertex>,6> primitives{{Primitive(Shape::Box),Primitive(Shape::Cylinder),Primitive(Shape::Cone),Primitive(Shape::Rock),Primitive(Shape::DrumShell),Primitive(Shape::TentFabric)}};
        for (const auto& block : blocks) {
            if (block.shape >= Shape::Grass) continue; // Rendered by Vegetation in instanced batches.
            const auto material=ResolveMaterial(block);
            const Key key{static_cast<int>(std::floor(block.center.x/50)),static_cast<int>(std::floor(block.center.z/50)),
                static_cast<int>(block.color.r*255),static_cast<int>(block.color.g*255),static_cast<int>(block.color.b*255),static_cast<int>(material)};
            auto& group=groups[key]; group.color=block.color; group.material=material;
            if(block.shape==Shape::Terrain) {
                auto point=[&](float x,float z) {
                    float sx=block.rotation.x+x,sz=block.rotation.z+z;
                    return Vertex{block.center+glm::vec3(x,RaidTerrain::Height(sx,sz),z),RaidTerrain::Normal(sx,sz),{0,0}};
                };
                for(int z=0;z<20;++z)for(int x=0;x<20;++x) {
                    float px=-25+x*2.5f,pz=-25+z*2.5f;
                    auto a=point(px,pz),b=point(px+2.5f,pz),c=point(px,pz+2.5f),d=point(px+2.5f,pz+2.5f);
                    for(auto v:{a,c,b,b,c,d}) {group.vertices.push_back(v);group.low=glm::min(group.low,v.pos);group.high=glm::max(group.high,v.pos);}
                }
                continue;
            }
            glm::mat4 transform=glm::translate(glm::mat4(1),block.center);
            transform=glm::rotate(transform,glm::radians(block.rotation.x),{1,0,0});
            transform=glm::rotate(transform,glm::radians(block.rotation.y),{0,1,0});
            transform=glm::rotate(transform,glm::radians(block.rotation.z),{0,0,1});
            transform=glm::scale(transform,block.size);
            const auto normals=glm::transpose(glm::inverse(glm::mat3(transform)));
            const auto beveled=block.shape==Shape::Box && material!=Material::None?BeveledBox(block.size):std::vector<Vertex>{};
            const auto& vertices=beveled.empty()?primitives[static_cast<std::size_t>(block.shape)]:beveled;
            for (auto vertex : vertices) {
                vertex.pos=glm::vec3(transform*glm::vec4(vertex.pos,1));
                vertex.normal=glm::normalize(normals*vertex.normal);
                group.low=(glm::min)(group.low,vertex.pos); group.high=(glm::max)(group.high,vertex.pos);
                group.vertices.push_back(vertex);
            }
        }
        batches.reserve(groups.size());
        for (auto& entry : groups) {
            auto& group=entry.second;
            batches.emplace_back(); auto& batch=batches.back();
            batch.color=group.color; batch.low=group.low; batch.high=group.high;
            batch.material=group.material;
            batch.mesh.Create(group.vertices);
        }
    }
}
