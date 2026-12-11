#include "Core/GameSettings.h"
#include "Core/RuntimePaths.h"
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <iostream>

namespace {
int failures=0;
void Check(bool condition,const char* message) {
    if(!condition) {++failures;std::cerr<<"FAIL: "<<message<<'\n';}
}
int Index(int original) {
    for(int i=0;i<static_cast<int>(std::size(GameSettings::bindings));++i)
        if(GameSettings::bindings[i].original==original) return i;
    return -1;
}
void Defaults() {
    for(auto& binding:GameSettings::bindings) binding.key=binding.original;
    GameSettings::masterVolume=GameSettings::musicVolume=GameSettings::effectsVolume=1;
}
}
int main() {
    using namespace GameSettings;
    // The runner supplies a disposable TARKOV_SAVE_ROOT; never touch a player profile.
    const char* root=std::getenv("TARKOV_SAVE_ROOT");
    if(!root || std::string(root).find("settings-validation")==std::string::npos) return 2;
    Defaults();
    Rebind(Index(GLFW_KEY_W),GLFW_KEY_S);
    Check(Resolve(GLFW_KEY_W)==GLFW_KEY_S && Resolve(GLFW_KEY_S)==GLFW_KEY_W,"duplicate keys swap without losing either action");
    Rebind(Index(GLFW_KEY_R),GLFW_KEY_W);
    Check(Resolve(GLFW_KEY_R)==GLFW_KEY_W && Resolve(GLFW_KEY_S)==GLFW_KEY_R,"successive swaps resolve once");
    Rebind(Index(MouseCode(0)),GLFW_KEY_J);
    Rebind(Index(GLFW_KEY_F),MouseCode(1));
    Check(Resolve(MouseCode(0))==GLFW_KEY_J,"mouse action accepts a keyboard key");
    Check(Resolve(GLFW_KEY_F)==MouseCode(1) && Resolve(MouseCode(1))==GLFW_KEY_F,"keyboard action accepts a mouse button");
    for(int key:{GLFW_KEY_ESCAPE,GLFW_KEY_ENTER,GLFW_KEY_F11,GLFW_KEY_LAST+1}) {
        const int before=Resolve(GLFW_KEY_W);
        Rebind(Index(GLFW_KEY_W),key);
        Check(Resolve(GLFW_KEY_W)==before,"reserved and invalid keys cannot replace a binding");
    }
    masterVolume=.37f;musicVolume=0.f;effectsVolume=.83f;
    Check(Save(),"save preferences atomically");
    Defaults();Load();
    Check(std::abs(masterVolume-.37f)<.0001f && musicVolume==0 && std::abs(effectsVolume-.83f)<.0001f,"all three volumes survive reload");
    Check(Resolve(GLFW_KEY_W)==GLFW_KEY_S && Resolve(GLFW_KEY_S)==GLFW_KEY_R && Resolve(GLFW_KEY_R)==GLFW_KEY_W,"swapped key cycle survives reload");
    Check(Resolve(MouseCode(0))==GLFW_KEY_J && Resolve(GLFW_KEY_F)==MouseCode(1),"mouse and keyboard assignments survive reload");
    {
        std::ofstream out(RuntimePaths::Save("settings.txt"));
        out<<"TARKOV_SETTINGS 1\n-5 4 0.5\n"<<GLFW_KEY_W<<' '<<GLFW_KEY_ESCAPE<<'\n';
    }
    Defaults();Load();
    Check(masterVolume==0 && musicVolume==1 && effectsVolume==.5f,"loaded volumes stay within range");
    Check(Resolve(GLFW_KEY_W)==GLFW_KEY_W,"invalid saved binding is ignored");
    {
        std::ofstream out(RuntimePaths::Save("settings.txt"));out<<"broken preferences";
    }
    Defaults();Load();
    Check(masterVolume==1 && Resolve(GLFW_KEY_W)==GLFW_KEY_W,"corrupt file keeps defaults");
    std::cout<<(failures?"Settings validation failed":"Settings validation passed")<<'\n';
    return failures?1:0;
}
