#pragma once
#include <memory>
struct GLFWwindow;

// Independent presentation thread; all game/OpenGL work stays on its owning thread.
class LoadingIndicator
{
    struct Impl;
    std::unique_ptr<Impl> impl;
public:
    // true: initial loading -> main menu; false: transition auto-finishes when ready.
    explicit LoadingIndicator(GLFWwindow* window, bool mainMenu = false);
    ~LoadingIndicator();
    LoadingIndicator(const LoadingIndicator&) = delete;
    LoadingIndicator& operator=(const LoadingIndicator&) = delete;
    void Complete();
    void Activate();
    bool Accepted() const;
    bool Cancelled() const;
    bool TakeFullscreenRequest();
};
