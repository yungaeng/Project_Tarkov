#include "Logger.h"
#pragma once
#include <chrono>
#include <iostream>

class LoadingTimer {
    const char* label;
    std::chrono::steady_clock::time_point start = std::chrono::steady_clock::now();
public:
    explicit LoadingTimer(const char* label) : label(label) {}
    ~LoadingTimer() {
        Logger::Stream() << "[Loading] " << label << ": "
            << std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - start).count()
            << " ms\n";
    }
};
