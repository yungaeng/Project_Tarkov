#pragma once
#include <iostream>
#include <string>
#include <fstream>
#include "RuntimePaths.h"

class Logger
{
public:
    static void Init()
    {
        std::cout << "[Logger] Init\n";
    }

    static void Info(const std::string& msg)
    {
        std::cout << "[INFO] " << msg << "\n";
    }

    static void Error(const std::string& msg)
    {
        std::cout
            << "[ERROR] "
            << msg
            << std::endl;
        // Preserve fatal diagnostics even when a launched console disappears.
        try {
            std::ofstream output(RuntimePaths::ExecutableRoot() / "Project_Tarkov-error.log", std::ios::app);
            output << "[ERROR] " << msg << '\n';
        } catch (...) { /* Reporting must never hide the original failure. */ }
    }

    static void Shutdown()
    {
        std::cout << "[Logger] Shutdown\n";
    }
};
