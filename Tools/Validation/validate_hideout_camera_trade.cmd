@echo off
setlocal
cd /d "%~dp0..\.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
if not exist ".build\qa" mkdir ".build\qa"
cl /nologo /std:c++17 /EHsc /MDd /Gy /utf-8 /I"vcpkg_installed\x64-windows\include" Tools\Validation\validate_hideout_camera_trade.cpp Project_Tarkov\src\Game\Trading\TradingSystem.cpp Project_Tarkov\src\Game\Inventory\Inventory.cpp /Fo".build\qa\\" /Fe".build\qa\validate_hideout_camera_trade.exe" /link /OPT:REF /INCREMENTAL:NO
if errorlevel 1 exit /b 1
".build\qa\validate_hideout_camera_trade.exe"
exit /b %errorlevel%
