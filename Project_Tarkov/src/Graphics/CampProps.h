#pragma once
#include "Renderer.h"
#include "WorldGeometry.h"
#include "EnvironmentLighting.h"
#include <array>
#include <cmath>
#include <fstream>

class CampProps {
    struct Model {
        GLuint vao=0, buffer=0;
        GLsizei vertices=0;
    };
    struct Placement {
        std::size_t model;
        glm::vec3 position;
        float yaw;
    };
    static constexpr unsigned frames=96;
    static constexpr std::size_t stride=10*sizeof(float);
    std::array<Model,3> models;
    std::vector<Placement> placements;
    Shader shader;

public:
    ~CampProps() {
        for(auto& model:models) {
            if(model.vao) glDeleteVertexArrays(1,&model.vao);
            if(model.buffer) glDeleteBuffers(1,&model.buffer);
        }
    }
    bool Init(const std::vector<WorldGeometry::Block>& blocks) {
        const char* names[]={"BurnBarrel","FieldTent","Campfire"};
        if(!shader.LoadFromFile("Shaders/camp_props.vs","Shaders/camp_props.fs")) return false;
        for(std::size_t i=0;i<models.size();++i) {
            std::ifstream file(RuntimePaths::Asset(std::string("Models/CampProps/")+names[i]+".bin"),std::ios::binary);
            std::uint32_t frameCount=0,vertexCount=0;
            file.read(reinterpret_cast<char*>(&frameCount),sizeof(frameCount));
            file.read(reinterpret_cast<char*>(&vertexCount),sizeof(vertexCount));
            if(!file || frameCount!=frames || !vertexCount || vertexCount>=1500 || vertexCount%3) return false;
            std::vector<float> data(frameCount*vertexCount*10);
            file.read(reinterpret_cast<char*>(data.data()),data.size()*sizeof(float));
            if(!file || file.peek()!=std::char_traits<char>::eof()) return false;
            auto& model=models[i];
            model.vertices=vertexCount;
            glGenVertexArrays(1,&model.vao);
            glGenBuffers(1,&model.buffer);
            glBindBuffer(GL_ARRAY_BUFFER,model.buffer);
            glBufferData(GL_ARRAY_BUFFER,data.size()*sizeof(float),data.data(),GL_STATIC_DRAW);
            glBindVertexArray(model.vao);
            for(GLuint slot=0;slot<6;++slot) glEnableVertexAttribArray(slot);
        }
        for(const auto& block:blocks) {
            using Shape=WorldGeometry::Shape;
            if(block.shape==Shape::BurnBarrel) placements.push_back({0,block.center,block.worldYaw+block.rotation.y});
            if(block.shape==Shape::FieldTent) placements.push_back({1,block.center,block.worldYaw+block.rotation.y});
            if(block.shape==Shape::Campfire) placements.push_back({2,block.center,block.worldYaw+block.rotation.y});
        }
        return true;
    }

    void Render(Camera& camera,float width,float height,float time,const glm::vec3& offset={0,0,0}) {
        if(placements.empty()) return;
        const float frame=std::fmod((std::max)(time,0.f),4.f)*24.f;
        const auto first=static_cast<unsigned>(frame)%frames;
        const auto next=(first+1)%frames;
        const auto previousCull=glIsEnabled(GL_CULL_FACE);
        glDisable(GL_CULL_FACE);
        shader.Bind();
        shader.SetMat4("view",camera.GetViewMatrix());
        shader.SetMat4("projection",camera.GetProjection(width,height));
        shader.SetVec3("viewPos",camera.position);
        shader.SetFloat("frameBlend",frame-std::floor(frame));
        EnvironmentLighting::Apply(shader);
        for(const auto& placement:placements) {
            const auto position=placement.position+offset;
            const float reach=placement.model==1 ? 3.f : .8f;
            auto transform=glm::translate(glm::mat4(1),position);
            transform=glm::rotate(transform,glm::radians(placement.yaw),glm::vec3(0,1,0));
            if(!Renderer::IsVisible({-reach,0,-reach},{reach,1.9f,reach},transform)) continue;
            const auto& model=models[placement.model];
            shader.SetMat4("model",transform);
            glBindVertexArray(model.vao);
            glBindBuffer(GL_ARRAY_BUFFER,model.buffer);
            for(GLuint slot=0;slot<6;++slot) {
                const auto offsetBytes=(slot<3?first:next)*model.vertices*stride+(slot%3)*3*sizeof(float);
                glVertexAttribPointer(slot,slot%3==2?4:3,GL_FLOAT,GL_FALSE,stride,reinterpret_cast<const void*>(offsetBytes));
            }
            glDrawArrays(GL_TRIANGLES,0,model.vertices);
        }
        if(previousCull) glEnable(GL_CULL_FACE);
    }
};
