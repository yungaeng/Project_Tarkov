#pragma once
#include <glad/glad.h>
#include <memory>

class Texture
{
    struct Resource
    {
        GLuint id = 0;
        int width = 0, height = 0;
        ~Resource() { if (id) glDeleteTextures(1, &id); }
    };
    std::shared_ptr<Resource> resource;
public:
    GLuint id = 0;
    int width = 0, height = 0;

    Texture() = default;
    ~Texture() { Reset(); }
    Texture(const Texture&) = delete;
    Texture& operator=(const Texture&) = delete;
    void Reset()
    {
        resource.reset();
        id = 0;
        width = height = 0;
    }
    bool Load(const char* path, bool srgb = true);

    void Bind(
        int slot = 0);
};
