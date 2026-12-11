@echo off
setlocal
cd /d "%~dp0..\.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
if not exist ".build\settings-validation\Saves" mkdir ".build\settings-validation\Saves"
set "TARKOV_SAVE_ROOT=%CD%\.build\settings-validation\Saves"
set "PATH=%CD%\vcpkg_installed\x64-windows\bin;%PATH%"
cl /nologo /std:c++17 /EHsc /MD /utf-8 /I"vcpkg_installed\x64-windows\include" /I"Project_Tarkov\src" Project_Tarkov\Tests\settings_test.cpp Project_Tarkov\src\Core\Input.cpp Project_Tarkov\src\Core\RuntimePaths.cpp /Fo".build\settings-validation\\" /Fe".build\settings-validation\validate.exe" /link /LIBPATH:"vcpkg_installed\x64-windows\lib" glfw3dll.lib user32.lib /INCREMENTAL:NO
if errorlevel 1 exit /b 1
".build\settings-validation\validate.exe"
exit /b %errorlevel%
