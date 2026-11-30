#include "../../Project_Tarkov/src/Scene/SceneManager.h"
#include "../../Project_Tarkov/src/Core/Time.h"
#include <cassert>
#include <stdexcept>
#include <string>
#include <vector>
#include <iostream>

struct ProbeScene : Scene {
    SceneManager& manager;
    std::vector<std::string>& order;
    bool fail;
    int updates=0;
    bool allowClose=true;
    ProbeScene(SceneManager& manager,std::vector<std::string>& order,bool fail=false)
        : manager(manager),order(order),fail(fail) {}
    void Init() override {
        order.push_back("init");
        manager.RunLoading([&]{order.push_back("nested");},[&]{order.push_back("wrong nested draw");});
        if (fail) throw std::runtime_error("intentional initialization failure");
    }
    void Render() override { order.push_back("warmup"); }
    void Update(float) override { ++updates; }
    bool RequestClose() override { return allowClose; }
};

int main()
{
    assert(glfwInit());
    {
        SceneManager manager;
        std::vector<std::string> order;
        manager.beforeLoad=[&]{order.push_back("screen");};
        bool accepted=false;
        manager.afterLoad=[&](bool success){
            order.push_back(success?"ready-confirm":"failed");
            // No scene Update can occur until the explicit acceptance hook returns.
            accepted=success;
        };
        auto scene=std::make_unique<ProbeScene>(manager,order);
        auto* probe=scene.get();
        manager.RequestLoad(std::move(scene));
        assert(order.empty());
        Time::deltaTime=123.f;
        manager.ApplyPending();
        assert((order==std::vector<std::string>{"screen","init","nested","warmup","ready-confirm"}));
        assert(accepted && probe->updates==0 && Time::deltaTime==0);
        manager.Update(.01f); assert(probe->updates==1);
        probe->allowClose=false;
        assert(!manager.RequestClose()); // Current save/settlement guard survives loading integration.
        probe->allowClose=true;
        assert(manager.RequestClose());
        auto guarded=std::make_unique<ProbeScene>(manager,order);
        guarded->allowClose=false;
        manager.RequestLoad(std::move(guarded));
        assert(!manager.RequestClose()); // A deferred result may also own an unsaved settlement.
        manager.RequestLoad(nullptr);
        order.clear(); accepted=false;
        bool caught=false;
        try { manager.Load(std::make_unique<ProbeScene>(manager,order,true)); }
        catch (const std::runtime_error&) {caught=true;}
        assert(caught && !accepted);
        assert((order==std::vector<std::string>{"screen","init","nested","failed"}));
        order.clear();
        // An in-scene transition uses the same gate after a failed operation.
        manager.RunLoading([&]{order.push_back("prepare raid");},[&]{order.push_back("first draw");});
        assert((order==std::vector<std::string>{"screen","prepare raid","first draw","ready-confirm"}));
        assert(accepted && Time::deltaTime==0);
        manager.Shutdown();
    }
    glfwTerminate();
    std::cout<<"Loading flow: deferred load, nested preparation, first-draw-before-ready, explicit gate, current/pending close guards, error cleanup and timer reset passed.\n";
}
