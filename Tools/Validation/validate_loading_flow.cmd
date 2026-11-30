@echo off
setlocal
cd /d "%~dp0..\.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set "PATH=%CD%\vcpkg_installed\x64-windows\debug\bin;%PATH%"
if not exist ".build\qa" mkdir ".build\qa"
cl /nologo /std:c++17 /EHsc /MDd /utf-8 /DGLFW_INCLUDE_NONE /I"vcpkg_installed\x64-windows\include" Tools\Validation\validate_loading_flow.cpp Project_Tarkov\src\Scene\SceneManager.cpp Project_Tarkov\src\Core\Time.cpp /Fo".build\qa\\" /Fe".build\qa\validate_loading_flow.exe" /link /LIBPATH:"vcpkg_installed\x64-windows\debug\lib" glfw3dll.lib /INCREMENTAL:NO
if errorlevel 1 exit /b 1
".build\qa\validate_loading_flow.exe"
exit /b %errorlevel%
