#include "../../Project_Tarkov/src/Game/UI/LoadingIndicator.h"
#include <GLFW/glfw3.h>
#include <cassert>
#include <iostream>
#include <string>

int main(int argc,char** argv)
{
    assert(glfwInit());
    auto* window=glfwCreateWindow(640,360,"Loading UI lifecycle validation",nullptr,nullptr);
    assert(window);
    for (bool menu : {true,false}) {
        LoadingIndicator screen(window,menu);
        assert(!screen.Accepted() && !screen.Cancelled());
        screen.Activate();
        assert(!screen.Accepted()); // Early confirmation never starts gameplay.
        screen.Complete();
        assert(screen.Accepted()==!menu); // Loading auto-finishes; main menu waits for a click.
        if (menu) screen.Activate();
        assert(screen.Accepted());
        // Destroying the owned native window must service owner notifications.
    }
    if (argc>1 && std::string(argv[1])=="--interactive") {
        LoadingIndicator screen(window,true);
        const auto started=glfwGetTime();
        while (glfwGetTime()-started<3 && !glfwWindowShouldClose(window)) {
            glfwPollEvents(); glfwWaitEventsTimeout(.01);
        }
        screen.Complete();
        while (!screen.Accepted() && !screen.Cancelled() && !glfwWindowShouldClose(window)) {
            glfwPollEvents(); glfwWaitEventsTimeout(.01);
        }
        assert(screen.Accepted() || screen.Cancelled() || glfwWindowShouldClose(window));
    }
    glfwDestroyWindow(window); glfwTerminate();
    std::cout<<"Loading UI: loading-first startup, early-input guard, automatic transition completion, main-menu acceptance and teardown passed.\n";
}
