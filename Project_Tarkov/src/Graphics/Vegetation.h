#include "../Core/Logger.h"
#pragma once
#include "WorldGeometry.h"
#include "Texture.h"
#include "Renderer.h"
#include "EnvironmentLighting.h"
#include <memory>
#include <cstdint>
#include <iostream>
#include <algorithm>

// Blender foliage in instanced, distance-selected batches.
// Own shader/state keeps foliage alpha cutouts separate from character materials.
class Vegetation
{
    struct Instance {
        glm::mat4 model;
        glm::vec2 bend{0};
    };
    struct Plant {
        Instance instance;
        glm::vec2 velocity{0};
    };
    struct Part {
        GLuint vao=0, vertices=0, indices=0, instances=0;
        GLsizei count=0;
        Texture diffuse;
        ~Part() {
            if (vao) glDeleteVertexArrays(1,&vao);
            if (vertices) glDeleteBuffers(1,&vertices);
            if (indices) glDeleteBuffers(1,&indices);
            if (instances) glDeleteBuffers(1,&instances);
        }
    };
    struct Asset {
        std::vector<std::unique_ptr<Part>> lod[2];
        glm::vec3 low{0}, high{0};
    };
    struct Resources {
        Asset assets[3];
        Shader shader;
        bool ready=false;
    };
    std::shared_ptr<Resources> resources = std::make_shared<Resources>();
    std::vector<Plant> transforms[3];
    double lastFrame=0;

    bool Load(Asset& asset, const std::string& name) {
        const std::string base="Models/Vegetation/"+name+"/";
        for (int lod=0;lod<2;++lod) {
            std::ifstream manifest(RuntimePaths::Asset(base+"lod"+std::to_string(lod)+".txt"));
            if (!(manifest>>asset.low.x>>asset.low.y>>asset.low.z>>asset.high.x>>asset.high.y>>asset.high.z)) return false;
            std::string geometry,texture;
            while (manifest>>geometry>>texture) {
                std::ifstream file(RuntimePaths::Asset(base+geometry),std::ios::binary);
                std::uint32_t nv=0,ni=0;
                file.read(reinterpret_cast<char*>(&nv),4); file.read(reinterpret_cast<char*>(&ni),4);
                if (!file || !nv || !ni || nv>2000000 || ni>6000000) return false;
                std::vector<Vertex> verts(nv); std::vector<std::uint32_t> inds(ni);
                static_assert(sizeof(Vertex)==8*sizeof(float),"Vegetation vertex layout");
                file.read(reinterpret_cast<char*>(verts.data()),nv*sizeof(Vertex));
                file.read(reinterpret_cast<char*>(inds.data()),ni*4);
                if (!file || std::any_of(inds.begin(),inds.end(),[nv](auto i){return i>=nv;})) return false;
                auto part=std::make_unique<Part>();
                if (!part->diffuse.Load((base+texture).c_str())) return false;
                glGenVertexArrays(1,&part->vao); glBindVertexArray(part->vao);
                glGenBuffers(1,&part->vertices); glBindBuffer(GL_ARRAY_BUFFER,part->vertices);
                glBufferData(GL_ARRAY_BUFFER,verts.size()*sizeof(Vertex),verts.data(),GL_STATIC_DRAW);
                for (GLuint i=0;i<3;++i) {
                    glEnableVertexAttribArray(i);
                    glVertexAttribPointer(i,i==2?2:3,GL_FLOAT,GL_FALSE,sizeof(Vertex),reinterpret_cast<void*>(i==0?0:i==1?offsetof(Vertex,normal):offsetof(Vertex,uv)));
                }
                glGenBuffers(1,&part->indices); glBindBuffer(GL_ELEMENT_ARRAY_BUFFER,part->indices);
                glBufferData(GL_ELEMENT_ARRAY_BUFFER,inds.size()*4,inds.data(),GL_STATIC_DRAW);
                glGenBuffers(1,&part->instances); glBindBuffer(GL_ARRAY_BUFFER,part->instances);
                for (GLuint i=0;i<4;++i) {
                    glEnableVertexAttribArray(3+i);
                    glVertexAttribPointer(3+i,4,GL_FLOAT,GL_FALSE,sizeof(Instance),reinterpret_cast<void*>(sizeof(glm::vec4)*i));
                    glVertexAttribDivisor(3+i,1);
                }
                glEnableVertexAttribArray(7);
                glVertexAttribPointer(7,2,GL_FLOAT,GL_FALSE,sizeof(Instance),reinterpret_cast<void*>(offsetof(Instance,bend)));
                glVertexAttribDivisor(7,1);
                part->count=static_cast<GLsizei>(ni);
                asset.lod[lod].push_back(std::move(part));
            }
            if (asset.lod[lod].empty()) return false;
        }
        return true;
    }
public:
    struct Contact {
        glm::vec3 feet;
        float height,radius;
    };
    void Clear() {
        for (auto& placement : transforms) placement.clear();
        resources = std::make_shared<Resources>();
    }
    bool Init() {
        static std::weak_ptr<Resources> cache;
        if (auto shared = cache.lock()) {
            resources = std::move(shared);
            return true;
        }
        if (resources->ready) return true;
        Clear();
        const char* names[]={"GrassTuft","WaistShrub","SlenderSapling"};
        for (int i=0;i<3;++i) if (!Load(resources->assets[i],names[i])) {
            Logger::Stream(true)<<"Vegetation asset unavailable: "<<names[i]<<"; using primitive fallback\n";
            Clear(); return false;
        }
        if (!resources->shader.LoadFromFile("Shaders/vegetation.vs","Shaders/vegetation.fs")) { Clear(); return false; }
        resources->ready=true; cache=resources;
        AssetLifetime::Retain(resources); return true;
    }
    void Build(const std::vector<WorldGeometry::Block>& blocks) {
        for(auto& placement:transforms) placement.clear();
        if (!resources->ready) return;
        for (const auto& b:blocks) {
            const int index=static_cast<int>(b.shape)-static_cast<int>(WorldGeometry::Shape::Grass);
            if(index<0 || index>=4) continue;
            auto transform=glm::translate(glm::mat4(1),b.center);
            transform=glm::rotate(transform,glm::radians(b.rotation.y),{0,1,0});
            transform=glm::scale(transform,b.size);
            transforms[(std::min)(index,2)].push_back({{transform}});
        }
    }
    void Render(Camera& camera,float width,float height,const std::vector<Contact>& contacts,const glm::vec3& worldOffset=glm::vec3(0)) {
        if(!resources->ready) return;
        const GLboolean cull=glIsEnabled(GL_CULL_FACE), blend=glIsEnabled(GL_BLEND);
        glDisable(GL_CULL_FACE); glDisable(GL_BLEND);
        resources->shader.Bind();
        EnvironmentLighting::Apply(resources->shader);
        resources->shader.SetMat4("view",camera.GetViewMatrix()); resources->shader.SetMat4("projection",camera.GetProjection(width,height));
        const double now=glfwGetTime();
        const float dt=static_cast<float>((std::min)(now-lastFrame,.05));
        lastFrame=now;
        resources->shader.SetVec3("viewPos",camera.position); resources->shader.SetFloat("time",static_cast<float>(glfwGetTime()));
        resources->shader.SetInt("diffuseTexture",0);
        for(int i=0;i<3;++i) {
            auto& a=resources->assets[i]; std::vector<Instance> visible[2];
            const float limit=i<2?65.f:235.f, split=i<2?22.f:70.f;
            for(auto& plant:transforms[i]) {
                auto m=plant.instance.model;
                m[3]+=glm::vec4(worldOffset,0);
                const float distance=glm::length(camera.position-glm::vec3(m[3]));
                if(distance>limit) {
                    plant.instance.bend={0,0};
                    plant.velocity={0,0};
                    continue;
                }
                const float heightScale=glm::length(glm::vec3(m[1]));
                const float reach=i==2 ? .40f : heightScale*(std::max)(a.high.x,-a.low.x);
                glm::vec2 target(0);
                float strongest=0;
                for(const auto& c:contacts) {
                    if(c.feet.y+c.height<m[3].y || c.feet.y>m[3].y+heightScale) continue;
                    const glm::vec2 delta(m[3].x-c.feet.x,m[3].z-c.feet.z);
                    const float radius=c.radius+reach;
                    const float squared=glm::dot(delta,delta);
                    if(squared>=radius*radius) continue;
                    const float d=std::sqrt(squared);
                    const float depth=1.f-d/radius;
                    if(depth<=strongest) continue;
                    strongest=depth;
                    const auto away=d>.001f ? delta/d : glm::vec2(1,0);
                    target=away*depth*(std::min)(heightScale*.55f,.65f);
                }
                // Exact damped spring step for a constant target over this frame.
                const float decay=std::exp(-6.f*dt), wave=std::sin(13.f*dt), phase=std::cos(13.f*dt);
                const auto error=plant.instance.bend-target;
                const auto slope=(plant.velocity+6.f*error)/13.f;
                plant.instance.bend=target+decay*(error*phase+slope*wave);
                plant.velocity=decay*(plant.velocity*phase-(13.f*error+6.f*slope)*wave);
                if(!Renderer::IsVisible(a.low,a.high,m,.8f)) continue;
                visible[distance>split?1:0].push_back({m,plant.instance.bend});
            }
            resources->shader.SetFloat("windStrength",i==0?.15f:i==1?.085f:.018f);
            for(int lod=0;lod<2;++lod) {
                if(visible[lod].empty()) continue;
                for(auto& p:a.lod[lod]) {
                    p->diffuse.Bind(); glBindVertexArray(p->vao); glBindBuffer(GL_ARRAY_BUFFER,p->instances);
                    glBufferData(GL_ARRAY_BUFFER,visible[lod].size()*sizeof(Instance),visible[lod].data(),GL_STREAM_DRAW);
                    glDrawElementsInstanced(GL_TRIANGLES,p->count,GL_UNSIGNED_INT,nullptr,static_cast<GLsizei>(visible[lod].size()));
                }
            }
        }
        if(cull) glEnable(GL_CULL_FACE);
        if(blend) glEnable(GL_BLEND);
    }
};
