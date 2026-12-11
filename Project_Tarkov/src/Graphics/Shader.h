#include "../Core/Logger.h"
#pragma once
#include "../Core/RuntimePaths.h"
#include "../Core/AssetLifetime.h"
#include "../Core/LoadingTimer.h"
#include <glad/glad.h>
#include <glm/glm.hpp>
#include <glm/gtc/type_ptr.hpp>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <system_error>
#include <filesystem>
#include <unordered_map>
#include <chrono>
#include <utility>
#include <map>

class Shader
{
private:
    struct Program
    {
        GLuint id = 0;
        ~Program() { if (id) glDeleteProgram(id); }
    };
    std::shared_ptr<Program> owner;
    unsigned int program = 0;
    std::map<std::string, GLint, std::less<>> uniformLocations;
    std::chrono::steady_clock::time_point nextReloadCheck{};
    GLint UniformLocation(const char* name)
    {
        const auto found = uniformLocations.find(name);
        if (found != uniformLocations.end()) return found->second;
        const GLint location = glGetUniformLocation(program, name);
        uniformLocations.emplace(name, location);
        return location;
    }

    std::string vertexPath;
    std::string fragmentPath;

    std::filesystem::file_time_type vsTime;
    std::filesystem::file_time_type fsTime;

private:
    std::string ReadFile(const std::string& path)
    {
        std::ifstream file(std::filesystem::u8path(path));

        if (!file.is_open())
        {
            Logger::Stream() << "File Open Failed : "
                << path << std::endl;
            return "";
        }

        std::stringstream ss;
        ss << file.rdbuf();

        return ss.str();
    }

    bool CheckShader(unsigned int shader)
    {
        int success;
        char info[1024];

        glGetShaderiv(
            shader,
            GL_COMPILE_STATUS,
            &success);

        if (!success)
        {
            glGetShaderInfoLog(
                shader,
                1024,
                nullptr,
                info);

            Logger::Stream() << "\n[Shader Compile Error]\n"
                << info << std::endl;

            return false;
        }

        return true;
    }

    bool CheckProgram(unsigned int prog)
    {
        int success;
        char info[1024];

        glGetProgramiv(
            prog,
            GL_LINK_STATUS,
            &success);

        if (!success)
        {
            glGetProgramInfoLog(
                prog,
                1024,
                nullptr,
                info);

            Logger::Stream() << "\n[Program Link Error]\n"
                << info << std::endl;

            return false;
        }

        return true;
    }

    bool Compile(
        const char* vsSrc,
        const char* fsSrc)
    {
        static std::unordered_map<std::string, std::weak_ptr<Program>> cache;
        const std::string key = std::string(vsSrc) + '\0' + fsSrc;
        if (auto shared = cache[key].lock())
        {
            owner = std::move(shared);
            program = owner->id;
            AssetLifetime::Retain("shader:" + vertexPath + "|" + fragmentPath, owner);
            uniformLocations.clear();
            return true;
        }
        unsigned int vs =
            glCreateShader(GL_VERTEX_SHADER);

        glShaderSource(vs, 1, &vsSrc, nullptr);
        glCompileShader(vs);

        if (!CheckShader(vs))
        {
            glDeleteShader(vs);
            return false;
        }

        unsigned int fs =
            glCreateShader(GL_FRAGMENT_SHADER);

        glShaderSource(fs, 1, &fsSrc, nullptr);
        glCompileShader(fs);

        if (!CheckShader(fs))
        {
            glDeleteShader(vs);
            glDeleteShader(fs);
            return false;
        }

        unsigned int newProgram =
            glCreateProgram();

        glAttachShader(newProgram, vs);
        glAttachShader(newProgram, fs);
        glLinkProgram(newProgram);

        if (!CheckProgram(newProgram))
        {
            glDeleteShader(vs);
            glDeleteShader(fs);
            glDeleteProgram(newProgram);
            return false;
        }

        glDeleteShader(vs);
        glDeleteShader(fs);

        owner = std::make_shared<Program>();
        owner->id = newProgram;
        program = newProgram;
        cache[key] = owner;
        // Replacing a path retains its latest version across scenes.
        AssetLifetime::Retain("shader:" + vertexPath + "|" + fragmentPath, owner);
        uniformLocations.clear();

        return true;
    }

public:
    Shader() = default;
    ~Shader() { Reset(); }
    Shader(const Shader&) = delete;
    Shader& operator=(const Shader&) = delete;
    void Reset()
    {
        owner.reset();
        program = 0;
        uniformLocations.clear();
        nextReloadCheck = {};
        vertexPath.clear();
        fragmentPath.clear();
    }
    bool LoadFromFile(
        const std::string& vs,
        const std::string& fs)
    {
        LoadingTimer loadingTimer("Shader load (compile or cache)");
        vertexPath = RuntimePaths::Asset(vs).u8string();
        fragmentPath = RuntimePaths::Asset(fs).u8string();

        std::error_code vsError, fsError;
        const auto newVs = std::filesystem::last_write_time(std::filesystem::u8path(vertexPath), vsError);
        const auto newFs = std::filesystem::last_write_time(std::filesystem::u8path(fragmentPath), fsError);
        if (vsError || fsError) return false;
        // Record attempts so a broken edit is not recompiled every frame.
        vsTime = newVs;
        fsTime = newFs;
        std::string vsCode =
            ReadFile(vertexPath);

        std::string fsCode =
            ReadFile(fragmentPath);

        if (vsCode.empty() ||
            fsCode.empty())
            return false;

        if (!Compile(
            vsCode.c_str(),
            fsCode.c_str()))
            return false;

        Logger::Stream()
            << "[Shader Loaded] "
            << vertexPath
            << " / "
            << fragmentPath
            << std::endl;

        return true;
    }

    void HotReload()
    {
#ifndef _DEBUG
        return;
#else
        const auto now = std::chrono::steady_clock::now();
        if (now < nextReloadCheck) return;
        nextReloadCheck = now + std::chrono::milliseconds(500);
        if (vertexPath.empty() || fragmentPath.empty()) return;
        std::error_code vsError, fsError;
        const auto newVs = std::filesystem::last_write_time(std::filesystem::u8path(vertexPath), vsError);
        const auto newFs = std::filesystem::last_write_time(std::filesystem::u8path(fragmentPath), fsError);
        if (vsError || fsError) return;
        if (newVs != vsTime ||
            newFs != fsTime)
        {
            Logger::Stream()
                << "[Shader Changed] Reloading...\n";

            LoadFromFile(
                vertexPath,
                fragmentPath);
        }
#endif
    }

    void Bind()
    {
        glUseProgram(program);
    }

    void SetInt(const char* name, int value)
    {
        glUniform1i(UniformLocation(name), value);
    }

    void SetFloat(const char* name, float value)
    {
        glUniform1f(UniformLocation(name), value);
    }

    void SetVec3(
        const char* name,
        const glm::vec3& v)
    {
        glUniform3fv(
            UniformLocation(name),
            1,
            glm::value_ptr(v));
    }

    void SetMat4(
        const char* name,
        const glm::mat4& mat)
    {
        glUniformMatrix4fv(
            UniformLocation(name),
            1,
            GL_FALSE,
            glm::value_ptr(mat));
    }
    void SetVec4Array(const char* name, const glm::vec4* values, int count)
    {
        if (count > 0) glUniform4fv(UniformLocation(name), count, glm::value_ptr(values[0]));
    }
};
