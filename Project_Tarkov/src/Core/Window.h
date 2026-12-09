#pragma once
#include <glad/glad.h>
#include <GLFW/glfw3.h>
#include "Logger.h"
#include "Input.h"

class Window
{
private:
    GLFWwindow* handle = nullptr;
    bool initialized = false;
    GLsync frameFence = nullptr;

    int width = 1600;
    int height = 900;

    bool fullscreen = false;

    int savedX = 100;
    int savedY = 100;
    int savedW = 1600;
    int savedH = 900;

public:
    static void ResizeCallback(
        GLFWwindow* win,
        int w,
        int h)
    {
        glViewport(0, 0, w, h);
        if (w>0 && h>0) Input::RestoreCursorMode();
    }

public:
    Window() = default;
    ~Window() { Destroy(); }
    Window(const Window&) = delete;
    Window& operator=(const Window&) = delete;

    bool Create(const char* title)
    {
        Destroy();
        if (!glfwInit()) return false;
        initialized = true;

        // â ���� ���� 16:9
        glfwWindowHint(
            GLFW_RESIZABLE,
            GLFW_TRUE);

        // The scene shaders and texture-buffer skinning require OpenGL 3.3.
        glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR, 3);
        glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR, 3);
        glfwWindowHint(GLFW_OPENGL_PROFILE, GLFW_OPENGL_CORE_PROFILE);
        glfwWindowHint(GLFW_SAMPLES, 4);
        // Loading/menu presentation must not minimize exclusive fullscreen
        // when an owned native window momentarily receives focus.
        glfwWindowHint(GLFW_AUTO_ICONIFY, GLFW_FALSE);

        handle =
            glfwCreateWindow(
                width,
                height,
                title,
                nullptr,
                nullptr);

        if (!handle)
        {
            Destroy();
            return false;
        }

        glfwMakeContextCurrent(handle);

        if (!gladLoadGLLoader(
            (GLADloadproc)
            glfwGetProcAddress))
        {
            Destroy();
            return false;
        }

        glfwSetFramebufferSizeCallback(
            handle,
            ResizeCallback);

        glfwSetWindowAspectRatio(
            handle,
            16,
            9);

        glViewport(0, 0, width, height);

        glfwSetInputMode(
            handle,
            GLFW_CURSOR,
            GLFW_CURSOR_DISABLED);

        return true;
    }

    // F11 ��üȭ�� ���
    void ToggleFullscreen()
    {
        if (!handle) return;
        fullscreen = !fullscreen;

        if (fullscreen)
        {
            glfwGetWindowPos(
                handle,
                &savedX,
                &savedY);

            glfwGetWindowSize(
                handle,
                &savedW,
                &savedH);

            GLFWmonitor* monitor =
                glfwGetPrimaryMonitor();

            if (!monitor) { fullscreen = false; return; }
            const GLFWvidmode* mode =
                glfwGetVideoMode(
                    monitor);
            if (!mode) { fullscreen = false; return; }

            glfwSetWindowMonitor(
                handle,
                monitor,
                0,
                0,
                mode->width,
                mode->height,
                mode->refreshRate);
        }
        else
        {
            glfwSetWindowMonitor(
                handle,
                nullptr,
                savedX,
                savedY,
                savedW,
                savedH,
                0);
        }
    }

    bool ShouldClose()
    {
        return !handle || glfwWindowShouldClose(handle);
    }

    void PollEvents()
    {
        glfwPollEvents();
    }

    void SwapBuffers()
    {
        if (!handle) return;
        // Mark the submitted scene before presentation. Wait for it before
        // sampling the next frame's input, rather than queuing stale frames.
        if (frameFence) glDeleteSync(frameFence); // Loading can present outside Run().
        frameFence = glFenceSync(GL_SYNC_GPU_COMMANDS_COMPLETE, 0);
        glFlush();
        glfwSwapBuffers(handle);
    }

    bool WaitForFrame()
    {
        if (!handle) return true;
        if (!frameFence) return true;
        // Bound a single wait so a stalled driver cannot freeze event handling.
        // Normal frames retire here; very slow frames get another chance next time.
        const GLenum result = glClientWaitSync(frameFence, 0, 50000000);
        if (result == GL_TIMEOUT_EXPIRED) return false;
        if (result == GL_WAIT_FAILED)
            Logger::Error("Frame fence wait failed");
        glDeleteSync(frameFence);
        frameFence = nullptr;
        return true;
    }

    GLFWwindow* GetNative()
    {
        return handle;
    }

    void GetSize(
        int& w,
        int& h)
    {
        if (!handle) { w = 0; h = 0; return; }
        glfwGetFramebufferSize(
            handle,
            &w,
            &h);
    }

    void Destroy()
    {
        if (frameFence) {
            glDeleteSync(frameFence);
            frameFence = nullptr;
        }
        if (handle) glfwDestroyWindow(handle);
        handle = nullptr;
        if (initialized) glfwTerminate();
        initialized = false;
    }
};
