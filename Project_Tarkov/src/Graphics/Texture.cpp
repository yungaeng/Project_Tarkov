#include "../Core/RuntimePaths.h"
#include "Texture.h"
#include "../Core/AssetLifetime.h"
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
        glBindTexture(GL_TEXTURE_2D, id);
        return true;
    }
    int w, h, c;

    unsigned char* data =
        stbi_load(resolved.c_str(), &w, &h, &c, 4);

    if (!data)
        return false;

    Reset();
    resource = std::make_shared<Resource>();
    glGenTextures(1, &id);
    resource->id = id;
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
    glGenerateMipmap(
        GL_TEXTURE_2D);

    stbi_image_free(data);
    cache[key] = resource;
    AssetLifetime::Retain(resource);

    return true;
}

void Texture::Bind(int slot)
{
    glActiveTexture(GL_TEXTURE0 + slot);
    glBindTexture(GL_TEXTURE_2D, id);
}
