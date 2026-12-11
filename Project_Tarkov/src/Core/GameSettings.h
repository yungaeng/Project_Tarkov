#pragma once
#ifndef GLFW_INCLUDE_NONE
#define GLFW_INCLUDE_NONE
#endif
#include <GLFW/glfw3.h>
#include <string>
#include <iterator>

namespace GameSettings {
// Negative codes represent mouse buttons; keyboard codes are GLFW key codes.
constexpr int MouseCode(int button) { return -1-button; }
struct Binding { const char* label; int original; int key; };
inline Binding bindings[] = {
    {"앞으로 이동", GLFW_KEY_W, GLFW_KEY_W},
    {"뒤로 이동", GLFW_KEY_S, GLFW_KEY_S},
    {"왼쪽 이동", GLFW_KEY_A, GLFW_KEY_A},
    {"오른쪽 이동", GLFW_KEY_D, GLFW_KEY_D},
    {"달리기 (누르기)", GLFW_KEY_LEFT_SHIFT, GLFW_KEY_LEFT_SHIFT},
    {"앉기 (누르기)", GLFW_KEY_LEFT_CONTROL, GLFW_KEY_LEFT_CONTROL},
    {"엎드리기", GLFW_KEY_Z, GLFW_KEY_Z},
    {"점프", GLFW_KEY_SPACE, GLFW_KEY_SPACE},
    {"상호작용", GLFW_KEY_F, GLFW_KEY_F},
    {"인벤토리", GLFW_KEY_TAB, GLFW_KEY_TAB},
    {"발사 / 근접 공격", MouseCode(0), MouseCode(0)},
    {"조준 (누르기)", MouseCode(1), MouseCode(1)},
    {"재장전 / 탄약 확인", GLFW_KEY_R, GLFW_KEY_R},
    {"사격 모드 변경", GLFW_KEY_B, GLFW_KEY_B},
    {"무기 슬롯 1", GLFW_KEY_1, GLFW_KEY_1},
    {"무기 슬롯 2", GLFW_KEY_2, GLFW_KEY_2},
    {"무기 슬롯 3", GLFW_KEY_3, GLFW_KEY_3},
    {"시점 전환", GLFW_KEY_V, GLFW_KEY_V},
    {"자유 시점 (누르기)", GLFW_KEY_LEFT_ALT, GLFW_KEY_LEFT_ALT},
    {"레이드 상태", GLFW_KEY_O, GLFW_KEY_O}
};
inline float masterVolume=1.f, musicVolume=1.f, effectsVolume=1.f;
inline bool saveFailed=false;
inline int Resolve(int original) {
    for (const auto& binding:bindings) if(binding.original==original) return binding.key;
    return original;
}
inline bool Allowed(int key) {
    return (key<=-1 && key>=MouseCode(GLFW_MOUSE_BUTTON_LAST)) ||
        (key>=GLFW_KEY_SPACE && key<=GLFW_KEY_LAST && key!=GLFW_KEY_ESCAPE &&
         key!=GLFW_KEY_F11 && key!=GLFW_KEY_ENTER);
}
inline void Rebind(int index,int key) {
    if(index<0 || index>=static_cast<int>(std::size(bindings)) || !Allowed(key)) return;
    const int old=bindings[index].key;
    for(auto& binding:bindings) if(binding.key==key) binding.key=old;
    bindings[index].key=key;
}
void Load();
bool Save();
std::string KeyName(int key);
}
