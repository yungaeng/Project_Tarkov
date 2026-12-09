#include "../Core/RuntimePaths.h"
#include "Texture.h"
#include "../Core/Logger.h"
#include <unordered_map>
#include <utility>

#define STB_IMAGE_IMPLEMENTATION
#define STBI_WINDOWS_UTF8
#include "stb_image.h"

bool Texture::Load(const char* path, bool srgb)
{
    static std::unordered_map<std::string, std::weak_ptr<Resource>> cache;
    const auto resolved = RuntimePaths::Asset(path).lexically_normal().u8string();
    const auto key = resolved + (srgb ? "#srgb" : "#linear");
    if (auto shared = cache[key].lock())
    {
        resource = std::move(shared);
        id = resource->id;
        width = resource->width;
        height = resource->height;
        GLint activeTexture = GL_TEXTURE0, previousTexture = 0;
        glGetIntegerv(GL_ACTIVE_TEXTURE, &activeTexture);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
        glBindTexture(GL_TEXTURE_2D, id);
        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
        glActiveTexture(static_cast<GLenum>(activeTexture));
        return true;
    }
    int w, h, c;

    unsigned char* data =
        stbi_load(resolved.c_str(), &w, &h, &c, 4);

    if (!data) {
        Logger::Error("Texture load failed: " + resolved);
        return false;
    }

    Reset();
    resource = std::make_shared<Resource>();
    resource->width = width = w;
    resource->height = height = h;
    glGenTextures(1, &id);
    resource->id = id;
    GLint activeTexture = GL_TEXTURE0, previousTexture = 0;
    glGetIntegerv(GL_ACTIVE_TEXTURE, &activeTexture);
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
    glBindTexture(GL_TEXTURE_2D, id);

    glTexImage2D(
        GL_TEXTURE_2D, 0,
        srgb ? GL_SRGB8_ALPHA8 : GL_RGBA8,
        w, h, 0,
        GL_RGBA,
        GL_UNSIGNED_BYTE,
        data);

    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    glGenerateMipmap(
        GL_TEXTURE_2D);
    glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
    glActiveTexture(static_cast<GLenum>(activeTexture));

    stbi_image_free(data);
    cache[key] = resource;
    for (auto it = cache.begin(); it != cache.end();) {
        if (it->second.expired()) it = cache.erase(it);
        else ++it;
    }

    return true;
}

void Texture::Bind(int slot)
{
    glActiveTexture(GL_TEXTURE0 + slot);
    glBindTexture(GL_TEXTURE_2D, id);
}
