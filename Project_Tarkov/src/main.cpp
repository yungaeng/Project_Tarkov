#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <Windows.h>
#include "Core/Application.h"
#include "Core/RuntimePaths.h"
#include "Core/Logger.h"
#include <exception>
#include <filesystem>
#include <stdexcept>
#include <vector>
#include <string>

#ifdef _DEBUG
int main()
#else
int WINAPI wWinMain(HINSTANCE, HINSTANCE, PWSTR, int)
#endif
{
    Application app;
    try
    {
        RuntimePaths::Initialize();
        if (!app.Init()) {
            MessageBoxW(nullptr, L"애플리케이션을 초기화하지 못했습니다.", L"Project_Tarkov", MB_OK | MB_ICONERROR);
            return -1;
        }
        app.Run();
    }
    catch (const std::exception& error)
    {
        Logger::Error(error.what());
        const int length = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, error.what(), -1, nullptr, 0);
        std::wstring message = L"알 수 없는 오류가 발생했습니다.";
        if (length > 0) {
            message.resize(static_cast<std::size_t>(length));
            if (MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, error.what(), -1, message.data(), length) > 0)
                message.resize(static_cast<std::size_t>(length - 1));
            else
                message = L"알 수 없는 오류가 발생했습니다.";
        }
        MessageBoxW(nullptr, message.c_str(), L"Project_Tarkov", MB_OK | MB_ICONERROR);
        return -1;
    }
    catch (...)
    {
        Logger::Error("Unknown non-standard exception");
        MessageBoxW(nullptr, L"알 수 없는 오류가 발생했습니다.", L"Project_Tarkov", MB_OK | MB_ICONERROR);
        return -1;
    }
    return 0;
}
