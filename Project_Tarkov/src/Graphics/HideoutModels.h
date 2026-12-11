#include "../Core/Logger.h"
#pragma once
#include "WorldGeometry.h"
#include <memory>
#include <cstdint>
#include <iostream>
namespace HideoutModels {
    struct Part {int kind=0;std::string surface;bool glass=false;float metallic=0,emission=0;std::vector<Vertex> vertices;};
    inline const std::vector<Part>& Parts() {
        static const auto parts=[] {
            std::vector<Part> result;
            std::ifstream manifest(RuntimePaths::Asset("Models/Hideout/scene.txt"));
            int kind,glass;std::string file,surface;float metallic,emission;
            while(manifest>>kind>>file>>surface>>glass>>metallic>>emission) {
                Part p;p.kind=kind;p.surface=surface;p.glass=glass!=0;p.metallic=metallic;p.emission=emission;
                std::ifstream input(RuntimePaths::Asset("Models/Hideout/"+file),std::ios::binary);
                std::uint32_t nv=0,ni=0;input.read(reinterpret_cast<char*>(&nv),4);input.read(reinterpret_cast<char*>(&ni),4);
                if(!input || !nv || !ni || nv>3000000 || ni>9000000) return std::vector<Part>{};
                std::vector<Vertex> vertices(nv);std::vector<std::uint32_t> indices(ni);
                static_assert(sizeof(Vertex)==32,"Hideout vertex layout");
                input.read(reinterpret_cast<char*>(vertices.data()),nv*sizeof(Vertex));input.read(reinterpret_cast<char*>(indices.data()),ni*4);
                if(!input) return std::vector<Part>{};
                p.vertices.reserve(ni);
                for(auto i:indices) {if(i>=nv)return std::vector<Part>{};p.vertices.push_back(vertices[i]);}
                result.push_back(std::move(p));
            }
            if(result.empty())Logger::Stream(true)<<"Approved hideout models unavailable; using original geometry\n";
            return result;
        }();return parts;
    }
    inline bool Available(){return !Parts().empty();}
    inline void AppendPart(std::vector<WorldGeometry::Batch>& batches,const Part& p,float offset) {

            auto vertices=p.vertices;
            WorldGeometry::Batch batch;batch.material=p.glass?WorldGeometry::Material::Glass:WorldGeometry::Material::None;
            batch.textureSet=p.glass?"":p.surface;batch.metallic=p.metallic;batch.emission=p.emission;
            batch.color=p.glass?glm::vec3(.65f,.74f,.78f):glm::vec3(1);
            batch.low=glm::vec3((std::numeric_limits<float>::max)());batch.high=-batch.low;
            for(auto& v:vertices) {v.pos.x+=offset;batch.low=glm::min(batch.low,v.pos);batch.high=glm::max(batch.high,v.pos);}
            batch.mesh.Create(vertices);batches.push_back(std::move(batch));

    }
    inline void AppendBlanket(std::vector<WorldGeometry::Batch>& batches,int room) {
        for(const auto& part:Parts())if(part.kind==2)AppendPart(batches,part,room*6.f);
    }
    inline void Append(std::vector<WorldGeometry::Batch>& batches,int rooms,std::uint32_t mask,int activeBedRoom) {
        auto add=[&](const Part& p,float offset){AppendPart(batches,p,offset);};
        for(const auto& p:Parts()) {
            if(p.kind==0 || p.kind==3) {add(p,0);continue;}
            if(p.kind==1 || p.kind==2) {
                for(int room=0;room<rooms;++room) {
                    if(room>=2 && !(mask&(1u<<(room-2))))continue;
                    if(p.kind==2 && (activeBedRoom==-2 || room==activeBedRoom))continue;
                    add(p,room*6.f);
                }
            } else if(p.kind>=4 && p.kind<=7) {
                const int room=p.kind-4;if(room<2 || (mask&(1u<<(room-2))))add(p,0);
            }
        }
    }
}
