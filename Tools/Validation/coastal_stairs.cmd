@echo off
setlocal
cd /d "%~dp0..\.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
if not exist ".build\coastal-city-20261211\stairs" mkdir ".build\coastal-city-20261211\stairs"
set "TARKOV_ASSET_ROOT=%CD%\Assets"
cl /nologo /MP /std:c++17 /O2 /EHsc /MD /utf-8 /DGLFW_INCLUDE_NONE /I"vcpkg_installed\x64-windows\include" /I"Project_Tarkov\src" Tools\Validation\coastal_stairs.cpp Project_Tarkov\src\Game\World\CoastalCity.cpp Project_Tarkov\src\Game\World\IndustrialLayout.cpp Project_Tarkov\src\Game\Character\Character.cpp Project_Tarkov\src\Core\RuntimePaths.cpp /Fo".build\coastal-city-20261211\stairs\\" /Fe".build\coastal-city-20261211\stairs.exe" /link /LIBPATH:"vcpkg_installed\x64-windows\lib" glad.lib user32.lib shell32.lib /INCREMENTAL:NO /DEBUG:NONE
if errorlevel 1 exit /b 1
".build\coastal-city-20261211\stairs.exe"
exit /b %errorlevel%
