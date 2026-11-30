#pragma once
#include "WorldGeometry.h"
#include "Texture.h"
#include "Renderer.h"
#include "EnvironmentLighting.h"
#include <array>
#include <unordered_map>
#include <memory>

// PBR surface dressing for the existing collision-backed industrial geometry.
class WorldMaterials {
    struct Surface { Texture diffuse,normal,arm; bool ready=false; };
    std::array<Surface,6> surfaces;
    std::unordered_map<std::string,std::unique_ptr<Surface>> atlases;
    Shader shader;
    bool ready=false;
    bool complete=false;
public:
    bool Init() {
        if (ready && complete) return true;
        Clear();
        const char* names[]={"brick_wall_10","concrete_wall_006","rusty_metal_04","wood_planks_dirt","asphalt_02","forest_ground_04"};
        complete=true;
        for(std::size_t i=0;i<surfaces.size();++i) {
            const std::string base="Textures/Environment/"+std::string(names[i])+"/";
            auto& s=surfaces[i];
            s.ready=s.diffuse.Load((base+"Diffuse.jpg").c_str()) && s.normal.Load((base+"nor_gl.jpg").c_str(),false) && s.arm.Load((base+"arm.jpg").c_str(),false);
            complete=complete&&s.ready;
        }
        ready=shader.LoadFromFile("Shaders/world_material.vs","Shaders/world_material.fs");
        return ready&&complete;
    }
    void Clear() {
        for(auto& s:surfaces) {s.diffuse.Reset();s.normal.Reset();s.arm.Reset();s.ready=false;}
        shader.Reset();ready=false;complete=false;atlases.clear();
    }
    void Prepare(const std::vector<WorldGeometry::Batch>& batches) {
        if (!ready) return;
        for (const auto& batch : batches) {
            if (batch.textureSet.empty() || atlases.count(batch.textureSet)) continue;
            auto surface=std::make_unique<Surface>();
            const std::string base="Models/Hideout/"+batch.textureSet+"/";
            surface->ready=surface->diffuse.Load((base+"Diffuse.png").c_str()) &&
                surface->normal.Load((base+"Normal.png").c_str(),false) &&
                surface->arm.Load((base+"Roughness.png").c_str(),false);
            atlases.emplace(batch.textureSet,std::move(surface));
        }
    }
    void Render(std::vector<WorldGeometry::Batch>& batches,Shader& fallback,Camera& camera,float width,float height,
        const glm::vec3& worldOffset=glm::vec3(0)) {
        const auto model=glm::translate(glm::mat4(1),worldOffset);
        std::vector<WorldGeometry::Batch*> glass;
        if(ready) {
            shader.Bind();
            EnvironmentLighting::Apply(shader);
            shader.SetMat4("view",camera.GetViewMatrix());shader.SetMat4("projection",camera.GetProjection(width,height));
            shader.SetVec3("worldOffset",worldOffset);
            shader.SetVec3("viewPos",camera.position);
            shader.SetInt("diffuseMap",0);shader.SetInt("normalMap",1);shader.SetInt("armMap",2);
            shader.SetInt("roughnessMap",2);
        }
        for(auto& b:batches) {
            if(!Renderer::IsVisible(b.low,b.high,model)) continue;
            if(b.material==WorldGeometry::Material::Glass) {glass.push_back(&b);continue;}
            if(ready && !b.textureSet.empty()) {
                const auto found=atlases.find(b.textureSet);
                if(found!=atlases.end() && found->second->ready) {
                    auto& stored=found->second;
                    shader.Bind();shader.SetInt("atlasMaterial",1);shader.SetFloat("assetMetallic",b.metallic);shader.SetFloat("assetEmission",b.emission);
                    stored->diffuse.Bind(0);stored->normal.Bind(1);stored->arm.Bind(2);b.mesh.Draw();continue;
                }
            }
            shader.Bind();shader.SetInt("atlasMaterial",0);
            const int index=static_cast<int>(b.material)-1;
            if(ready && (b.material==WorldGeometry::Material::Canvas || b.material==WorldGeometry::Material::Emissive || b.material==WorldGeometry::Material::PaintedSteel || b.material==WorldGeometry::Material::Meadow)) {
                shader.Bind();surfaces[1].diffuse.Bind(0);surfaces[1].normal.Bind(1);surfaces[1].arm.Bind(2);
                shader.SetInt("materialKind",index);shader.SetFloat("tileScale",1);shader.SetVec3("tint",b.color);b.mesh.Draw();
                continue;
            }
            if(ready && index>=0 && index<6 && surfaces[index].ready) {
                shader.Bind();
                auto& s=surfaces[index];s.diffuse.Bind(0);s.normal.Bind(1);s.arm.Bind(2);
                const float scales[]={.5f,.35f,.7f,.65f,.3f,.45f};
                shader.SetFloat("tileScale",scales[index]); shader.SetInt("materialKind",index);
                shader.SetVec3("tint",b.color); b.mesh.Draw();
            } else {
                fallback.Bind();Renderer::Draw(fallback,b.mesh,camera,model,width,height,b.color);
            }
        }
        glActiveTexture(GL_TEXTURE0);fallback.Bind();
        std::sort(glass.begin(),glass.end(),[&](auto* a,auto* b){return glm::length((a->low+a->high)*.5f+worldOffset-camera.position)>glm::length((b->low+b->high)*.5f+worldOffset-camera.position);});
        for(auto* b:glass) Renderer::Draw(fallback,b->mesh,camera,model,width,height,b->color,false,0,63,.15f);
    }
};
