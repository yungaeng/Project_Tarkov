#pragma once
#ifndef GLFW_INCLUDE_NONE
#define GLFW_INCLUDE_NONE
#endif
#include <GLFW/glfw3.h>
#include <glm/vec2.hpp>
#include "GameSettings.h"

class Input
{
private:
    inline static GLFWwindow* window = nullptr;
    inline static bool current[GLFW_KEY_LAST + 1] = {};
    inline static bool previous[GLFW_KEY_LAST + 1] = {};
    inline static bool pendingPress[GLFW_KEY_LAST + 1] = {};
    inline static bool pendingRelease[GLFW_KEY_LAST + 1] = {};
    inline static bool pressed[GLFW_KEY_LAST + 1] = {};
    inline static bool released[GLFW_KEY_LAST + 1] = {};
    inline static GLFWkeyfun previousKeyCallback = nullptr;
    inline static GLFWmousebuttonfun previousMouseCallback = nullptr;
    inline static bool focused = false;
    inline static bool buttons[GLFW_MOUSE_BUTTON_LAST + 1] = {};
    inline static bool oldButtons[GLFW_MOUSE_BUTTON_LAST + 1] = {};
    inline static bool pendingMousePress[GLFW_MOUSE_BUTTON_LAST + 1] = {};
    inline static bool mousePressed[GLFW_MOUSE_BUTTON_LAST + 1] = {};
    inline static unsigned focusGeneration = 0;
    inline static bool mouseReady = false;
    inline static bool cursorCaptured = true;
    inline static double lastX = 0, lastY = 0;
    inline static glm::vec2 mouseDelta = { 0, 0 };

    static bool ValidKey(int key)
    {
        return key >= GLFW_KEY_SPACE && key <= GLFW_KEY_LAST;
    }
    static void ClearPending()
    {
        for (int i = 0; i <= GLFW_KEY_LAST; ++i)
            pendingPress[i] = pendingRelease[i] = pressed[i] = released[i] = false;
        for (int i = 0; i <= GLFW_MOUSE_BUTTON_LAST; ++i)
            pendingMousePress[i] = mousePressed[i] = false;
    }

public:
    static void ResetMouse()
    {
        mouseReady = false;
        mouseDelta = { 0, 0 };
    }
    static void Init(GLFWwindow* w)
    {
        Shutdown();
        window = w;
        if (window) {
            previousKeyCallback = glfwSetKeyCallback(window, [](GLFWwindow* w, int key, int scan, int action, int mods) {
                if (ValidKey(key) && glfwGetWindowAttrib(w, GLFW_FOCUSED) == GLFW_TRUE) {
                    if (action == GLFW_PRESS) pendingPress[key] = true;
                    if (action == GLFW_RELEASE) pendingRelease[key] = true;
                }
                if (previousKeyCallback) previousKeyCallback(w, key, scan, action, mods);
            });
            previousMouseCallback = glfwSetMouseButtonCallback(window, [](GLFWwindow* w, int button, int action, int mods) {
                if (button >= 0 && button <= GLFW_MOUSE_BUTTON_LAST && action == GLFW_PRESS &&
                    glfwGetWindowAttrib(w, GLFW_FOCUSED) == GLFW_TRUE) pendingMousePress[button] = true;
                if (previousMouseCallback) previousMouseCallback(w, button, action, mods);
            });
            glfwSetWindowFocusCallback(window, [](GLFWwindow*, int)
            {
                // Also handle a loss and regain occurring within one event poll.
                focused = false;
                ClearPending();
                ++focusGeneration;
                ResetMouse();
            });
        }
    }
    static void Shutdown()
    {
        if (window) {
            glfwSetWindowFocusCallback(window, nullptr);
            glfwSetKeyCallback(window, previousKeyCallback);
            glfwSetMouseButtonCallback(window, previousMouseCallback);
        }
        previousKeyCallback = nullptr;
        previousMouseCallback = nullptr;
        ClearPending();
        window = nullptr;
        focused = false;
        for (int i = 0; i <= GLFW_KEY_LAST; ++i)
            current[i] = previous[i] = false;
        for (int i = 0; i <= GLFW_MOUSE_BUTTON_LAST; ++i) buttons[i] = oldButtons[i] = false;
        ResetMouse();
    }
    static void SetCursorCaptured(bool captured)
    {
        cursorCaptured = captured;
        if (window) {
            glfwSetInputMode(window, GLFW_CURSOR, captured ? GLFW_CURSOR_DISABLED : GLFW_CURSOR_NORMAL);
            if (glfwRawMouseMotionSupported())
                glfwSetInputMode(window, GLFW_RAW_MOUSE_MOTION, captured ? GLFW_TRUE : GLFW_FALSE);
        }
        ResetMouse();
    }
    static void RestoreCursorMode()
    {
        if (!window) return;
        // A monitor switch/focus change can release Win32 cursor clipping even
        // though GLFW still reports DISABLED. Re-enter the requested mode.
        glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
        SetCursorCaptured(cursorCaptured);
    }
    static bool IsCursorCaptured() { return cursorCaptured; }
    static void Update()
    {
        const bool nowFocused = window &&
            glfwGetWindowAttrib(window, GLFW_FOCUSED) == GLFW_TRUE;
        const bool regainedFocus = nowFocused && !focused;
        focused = nowFocused;
        if (!focused || regainedFocus) ClearPending();
        if (regainedFocus) RestoreCursorMode();
        for (int i = GLFW_KEY_SPACE; i <= GLFW_KEY_LAST; ++i)
        {
            previous[i] = current[i];
            current[i] = focused && glfwGetKey(window, i) == GLFW_PRESS;
            // Held keys on focus restoration must not trigger toggles.
            if (regainedFocus) previous[i] = current[i];
            pressed[i] = pendingPress[i];
            released[i] = pendingRelease[i];
            pendingPress[i] = pendingRelease[i] = false;
        }
        for (int i = 0; i <= GLFW_MOUSE_BUTTON_LAST; ++i)
        {
            oldButtons[i] = buttons[i];
            buttons[i] = focused && glfwGetMouseButton(window, i) == GLFW_PRESS;
            if (regainedFocus) oldButtons[i] = buttons[i];
            mousePressed[i] = pendingMousePress[i];
            pendingMousePress[i] = false;
        }
        mouseDelta = { 0, 0 };
        if (!focused || glfwGetInputMode(window, GLFW_CURSOR) != GLFW_CURSOR_DISABLED)
        {
            ResetMouse();
            return;
        }
        double x, y;
        glfwGetCursorPos(window, &x, &y);
        if (mouseReady && !regainedFocus)
            mouseDelta = { static_cast<float>(x - lastX), static_cast<float>(lastY - y) };
        lastX = x;
        lastY = y;
        mouseReady = true;
    }
    static unsigned FocusGeneration() { return focusGeneration; }
    static bool Mouse(int button) { return RawHeld(GameSettings::Resolve(GameSettings::MouseCode(button))); }
    static bool MouseDown(int button) { return RawDown(GameSettings::Resolve(GameSettings::MouseCode(button))); }
    static bool IsFocused() { return focused; }
    static glm::vec2 GetMouseDelta() { return mouseDelta; }
    static bool RawHeld(int key) {
        if(key<0) {const int b=-1-key;return b<=GLFW_MOUSE_BUTTON_LAST && buttons[b];}
        return ValidKey(key) && current[key];
    }
    static bool RawDown(int key) {
        if(key<0) {const int b=-1-key;return b<=GLFW_MOUSE_BUTTON_LAST &&
            (mousePressed[b] || (buttons[b] && !oldButtons[b]));}
        return ValidKey(key) && (pressed[key] || (current[key] && !previous[key]));
    }
    static bool GetKey(int key) { return RawHeld(GameSettings::Resolve(key)); }
    static bool GetKeyDown(int key)
    {
        return RawDown(GameSettings::Resolve(key));
    }
    static bool GetKeyUp(int key)
    {
        key=GameSettings::Resolve(key);
        if(key<0) {const int b=-1-key;return b<=GLFW_MOUSE_BUTTON_LAST && !buttons[b] && oldButtons[b];}
        return ValidKey(key) && (released[key] || (!current[key] && previous[key]));
    }
};
