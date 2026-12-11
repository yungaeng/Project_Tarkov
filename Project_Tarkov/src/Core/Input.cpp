#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <Windows.h>
#include "Input.h"
#include "RuntimePaths.h"
#include <fstream>
#include <cmath>
#include <algorithm>

namespace GameSettings {
bool Save() {
    try {
        std::error_code error;
        std::filesystem::create_directories(RuntimePaths::SaveRoot(),error);
        if(error) return !(saveFailed=true);
        const auto temporary=RuntimePaths::Save("settings.tmp");
        std::ofstream out(temporary,std::ios::trunc);
        out << "TARKOV_SETTINGS 1\n" << masterVolume << ' ' << musicVolume << ' ' << effectsVolume << '\n';
        for(const auto& binding:bindings) out << binding.original << ' ' << binding.key << '\n';
        out.close();
        saveFailed=out.fail() || !MoveFileExW(temporary.c_str(),RuntimePaths::Save("settings.txt").c_str(),
            MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH);
    } catch(...) {saveFailed=true;}
    return !saveFailed;
}
void Load() {
    try {
        std::ifstream in(RuntimePaths::Save("settings.txt"));
        std::string header;int version=0;
        float master=1,music=1,effects=1;
        if(!(in>>header>>version) || header!="TARKOV_SETTINGS" || version!=1 ||
           !(in>>master>>music>>effects) || !std::isfinite(master) || !std::isfinite(music) || !std::isfinite(effects)) return;
        masterVolume=std::clamp(master,0.f,1.f);
        musicVolume=std::clamp(music,0.f,1.f);
        effectsVolume=std::clamp(effects,0.f,1.f);
        int original,key;
        while(in>>original>>key) {
            for(int i=0;i<static_cast<int>(std::size(bindings));++i)
                if(bindings[i].original==original) {Rebind(i,key);break;}
        }
    } catch(...) {} // A missing or invalid preferences file keeps the defaults.
}
std::string KeyName(int key) {
    if(key<0) {
        if(key==MouseCode(0)) return "마우스 왼쪽";
        if(key==MouseCode(1)) return "마우스 오른쪽";
        if(key==MouseCode(2)) return "마우스 가운데";
        return "마우스 "+std::to_string(-key);
    }
    switch(key) {
    case GLFW_KEY_SPACE:return "Space";case GLFW_KEY_TAB:return "Tab";
    case GLFW_KEY_LEFT_SHIFT:return "Left Shift";case GLFW_KEY_RIGHT_SHIFT:return "Right Shift";
    case GLFW_KEY_LEFT_CONTROL:return "Left Ctrl";case GLFW_KEY_RIGHT_CONTROL:return "Right Ctrl";
    case GLFW_KEY_LEFT_ALT:return "Left Alt";case GLFW_KEY_RIGHT_ALT:return "Right Alt";
    case GLFW_KEY_UP:return "Up";case GLFW_KEY_DOWN:return "Down";
    case GLFW_KEY_LEFT:return "Left";case GLFW_KEY_RIGHT:return "Right";
    case GLFW_KEY_BACKSPACE:return "Backspace";case GLFW_KEY_DELETE:return "Delete";
    case GLFW_KEY_INSERT:return "Insert";case GLFW_KEY_HOME:return "Home";case GLFW_KEY_END:return "End";
    case GLFW_KEY_PAGE_UP:return "Page Up";case GLFW_KEY_PAGE_DOWN:return "Page Down";
    case GLFW_KEY_CAPS_LOCK:return "Caps Lock";
    }
    if(key>=GLFW_KEY_F1 && key<=GLFW_KEY_F25) return "F"+std::to_string(key-GLFW_KEY_F1+1);
    if(key>=GLFW_KEY_KP_0 && key<=GLFW_KEY_KP_9) return "Numpad "+std::to_string(key-GLFW_KEY_KP_0);
    if(const char* name=glfwGetKeyName(key,0)) {
        std::string result=name;
        for(char& c:result) if(c>='a' && c<='z') c-=('a'-'A');
        return result;
    }
    return "Key "+std::to_string(key);
}
}
