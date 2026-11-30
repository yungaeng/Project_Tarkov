#pragma once
#include "EnvironmentLighting.h"
#include "Camera.h"

class Sky {
    Shader shader;
    GLuint vao=0;
public:
    ~Sky() { Reset(); }
    void Reset() {if(vao) glDeleteVertexArrays(1,&vao);vao=0;shader.Reset();}
    bool Init() {
        if(vao) return true;
        Reset();if(!shader.LoadFromFile("Shaders/sky.vs","Shaders/sky.fs")) return false;
        glGenVertexArrays(1,&vao);return true;
    }
    void Render(Camera& camera,float width,float height) {
        if(!vao) return;
        const GLboolean depth=glIsEnabled(GL_DEPTH_TEST),cull=glIsEnabled(GL_CULL_FACE),blend=glIsEnabled(GL_BLEND);
        GLboolean write=GL_TRUE;glGetBooleanv(GL_DEPTH_WRITEMASK,&write);
        glDisable(GL_DEPTH_TEST);glDisable(GL_CULL_FACE);glDisable(GL_BLEND);glDepthMask(GL_FALSE);
        shader.Bind();
        const glm::mat4 rotation=glm::mat4(glm::mat3(camera.GetViewMatrix()));
        shader.SetMat4("inverseCamera",glm::inverse(camera.GetProjection(width,height)*rotation));
        const auto& s=EnvironmentLighting::current;
        shader.SetVec3("sunDirection",s.sun);shader.SetVec3("moonDirection",s.moon);
        shader.SetVec3("zenithColor",s.zenith);shader.SetVec3("horizonColor",s.fog);
        shader.SetFloat("daylight",s.daylight);shader.SetFloat("time",s.time);
        glBindVertexArray(vao);glDrawArrays(GL_TRIANGLES,0,3);
        glDepthMask(write);
        if(depth) glEnable(GL_DEPTH_TEST);if(cull) glEnable(GL_CULL_FACE);if(blend) glEnable(GL_BLEND);
    }
};
