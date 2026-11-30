#pragma once
#include "Renderer.h"
#include <array>
#include <algorithm>
class FireEffects {
    Shader shader;GLuint vao=0;
public:
    ~FireEffects(){Reset();}
    void Reset(){if(vao)glDeleteVertexArrays(1,&vao);vao=0;shader.Reset();}
    bool Init(){if(vao)return true;Reset();if(!shader.LoadFromFile("Shaders/fire.vs","Shaders/fire.fs"))return false;glGenVertexArrays(1,&vao);return true;}
    void Render(Camera& camera,float width,float height,float time,const std::array<glm::vec3,7>& fires) {
        if(!vao)return;
        auto ordered=fires;
        std::sort(ordered.begin(),ordered.end(),[&](auto a,auto b){return glm::length(a-camera.position)>glm::length(b-camera.position);});
        glm::vec4 sources[7];int count=0;
        for(auto p:ordered) if(glm::length(p-camera.position)<110 && Renderer::IsVisible(p-glm::vec3(1,0,1),p+glm::vec3(2,5,2),glm::mat4(1))) sources[count++]={p,1};
        if(!count)return;
        const GLboolean blend=glIsEnabled(GL_BLEND),cull=glIsEnabled(GL_CULL_FACE);
        GLboolean write;glGetBooleanv(GL_DEPTH_WRITEMASK,&write);
        GLint src,dst,srcA,dstA;glGetIntegerv(GL_BLEND_SRC_RGB,&src);glGetIntegerv(GL_BLEND_DST_RGB,&dst);glGetIntegerv(GL_BLEND_SRC_ALPHA,&srcA);glGetIntegerv(GL_BLEND_DST_ALPHA,&dstA);
        glEnable(GL_BLEND);glDisable(GL_CULL_FACE);glDepthMask(GL_FALSE);
        shader.Bind();shader.SetMat4("view",camera.GetViewMatrix());shader.SetMat4("projection",camera.GetProjection(width,height));
        auto right=glm::normalize(glm::cross(camera.front,camera.up));auto up=glm::normalize(glm::cross(right,camera.front));
        shader.SetVec3("cameraRight",right);shader.SetVec3("cameraUp",up);shader.SetFloat("time",time);
        shader.SetVec4Array("sources",sources,count);glBindVertexArray(vao);
        shader.SetInt("particlePass",0);glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA);
        glDrawArraysInstanced(GL_TRIANGLES,0,6,count*16);
        shader.SetInt("particlePass",1);glBlendFunc(GL_SRC_ALPHA,GL_ONE);
        glDrawArraysInstanced(GL_TRIANGLES,0,6,count*48);
        glDepthMask(write);glBlendFuncSeparate(src,dst,srcA,dstA);
        if(!blend)glDisable(GL_BLEND);if(cull)glEnable(GL_CULL_FACE);
    }
};
