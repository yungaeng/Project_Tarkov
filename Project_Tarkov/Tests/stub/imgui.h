#pragma once
// 문법 점검용 최소 스텁 (실제 ImGui 가 아님)
#include <cstdint>
struct ImVec2{float x=0,y=0;ImVec2()=default;ImVec2(float a,float b):x(a),y(b){}};
struct ImVec4{float x,y,z,w;};
typedef std::uint64_t ImTextureID; typedef unsigned int ImU32;
#define IM_COL32(r,g,b,a) ((ImU32)(((a)<<24)|((b)<<16)|((g)<<8)|(r)))
enum ImGuiCond_{ImGuiCond_Always=1};
enum ImGuiWindowFlags_{ImGuiWindowFlags_NoDecoration=1,ImGuiWindowFlags_NoInputs=2,ImGuiWindowFlags_NoBackground=4,ImGuiWindowFlags_NoSavedSettings=8,ImGuiWindowFlags_NoFocusOnAppearing=16,ImGuiWindowFlags_NoBringToFrontOnFocus=32,ImGuiWindowFlags_NoMove=64,ImGuiWindowFlags_NoCollapse=128,ImGuiWindowFlags_NoNav=256,ImGuiWindowFlags_NoResize=512,ImGuiWindowFlags_AlwaysAutoResize=1024};
enum ImGuiStyleVar_{ImGuiStyleVar_WindowPadding,ImGuiStyleVar_WindowBorderSize};
enum ImGuiHoveredFlags_{ImGuiHoveredFlags_RootAndChildWindows=1};
enum ImGuiKey{ImGuiKey_Space,ImGuiKey_Enter,ImGuiKey_KeypadEnter,ImGuiKey_Escape,ImGuiKey_1,ImGuiKey_2,ImGuiKey_3,ImGuiKey_4,ImGuiKey_5,ImGuiKey_6,ImGuiKey_7,ImGuiKey_8,ImGuiKey_9};
struct ImDrawList{void AddRectFilled(ImVec2,ImVec2,ImU32){} void AddImage(ImTextureID,ImVec2,ImVec2,ImVec2,ImVec2){}};
struct ImGuiIO{ImVec2 DisplaySize;};
namespace ImGui{
ImGuiIO& GetIO();ImDrawList* GetBackgroundDrawList();ImDrawList* GetWindowDrawList();
void SetNextWindowPos(ImVec2,int=0,ImVec2=ImVec2());void SetNextWindowSize(ImVec2,int=0);void SetNextWindowBgAlpha(float);
void PushStyleVar(int,ImVec2);void PushStyleVar(int,float);void PopStyleVar(int=1);
bool Begin(const char*,bool*,int);void End();void SetWindowFontScale(float);
void TextColored(ImVec4,const char*,...);void Separator();void Spacing();void PushTextWrapPos(float);void PopTextWrapPos();
float GetWindowWidth();float GetWindowHeight();void TextUnformatted(const char*,const char* =nullptr);
bool Button(const char*,ImVec2=ImVec2());bool IsKeyPressed(ImGuiKey,bool=true);void SetCursorPosY(float);float GetTextLineHeightWithSpacing();
void TextDisabled(const char*,...);bool IsWindowHovered(int=0);bool IsMouseClicked(int,bool=false);void TextWrapped(const char*,...);
}
