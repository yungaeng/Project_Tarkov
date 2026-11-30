#pragma once
#include <memory>
#include <vector>
#include <string>
#include <unordered_map>

// Main/context thread only. Clear after scenes, before destroying OpenGL.
namespace AssetLifetime {
inline std::vector<std::shared_ptr<void>>& Retained() {
    static std::vector<std::shared_ptr<void>> assets;
    return assets;
}
template<class T> void Retain(const std::shared_ptr<T>& asset) {
    Retained().push_back(asset);
}
inline std::unordered_map<std::string, std::shared_ptr<void>>& Named() {
    static std::unordered_map<std::string, std::shared_ptr<void>> assets;
    return assets;
}
template<class T> void Retain(const std::string& key, const std::shared_ptr<T>& asset) {
    Named()[key] = asset;
}
inline void Clear() { Named().clear(); Retained().clear(); }
}
