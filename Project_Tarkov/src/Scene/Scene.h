#pragma once
#include <string>

class Scene
{
public:
    virtual void Init() {}
    virtual void Update(float dt) {}
    virtual void Render() {}
    virtual void Shutdown() {}
    // Complete externally visible state only after Init and warmup succeed.
    virtual void CommitLoad() {}
    virtual void LoadFailed(const std::string&) {}
    virtual bool RequestClose() { return true; }
    virtual bool BlocksQuitKey() const { return false; }

    virtual ~Scene() {}
};
