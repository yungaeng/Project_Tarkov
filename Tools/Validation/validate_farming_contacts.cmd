@echo off
setlocal
cd /d "%~dp0..\.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set "PATH=%CD%\vcpkg_installed\x64-windows\debug\bin;%PATH%"
if not exist ".build\farming-contacts-20261212" mkdir ".build\farming-contacts-20261212"
cl /nologo /c /std:c++17 /EHsc /MDd /utf-8 /DGLFW_INCLUDE_NONE /I"vcpkg_installed\x64-windows\include" /I"Project_Tarkov\src" Project_Tarkov\src\Animation\CharacterVisual.cpp Project_Tarkov\src\Animation\CharacterFarmingContact.cpp Project_Tarkov\src\Animation\SkeletalAnimation.cpp Project_Tarkov\src\Animation\MotionClip.cpp /Fo".build\farming-contacts-20261212\\"
if errorlevel 1 exit /b 1
powershell -NoProfile -Command "Get-ChildItem 'Project_Tarkov/x64/Debug/obj/Project_Tarkov' -Filter *.obj | Where-Object {$_.Name -notin @('main.obj','CharacterVisual.obj','CharacterFarmingContact.obj','SkeletalAnimation.obj','MotionClip.obj')} | ForEach-Object {'\"'+$_.FullName+'\"'} | Set-Content '.build/farming-contacts-20261212/objects.rsp'; @('CharacterVisual','CharacterFarmingContact','SkeletalAnimation','MotionClip') | ForEach-Object {'\"'+(Join-Path $PWD ('.build/farming-contacts-20261212/'+$_+'.obj'))+'\"'} | Add-Content '.build/farming-contacts-20261212/objects.rsp'"
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /MDd /utf-8 /DGLFW_INCLUDE_NONE /I"vcpkg_installed\x64-windows\include" /I"Project_Tarkov\src" Tools\Validation\validate_farming_contacts.cpp /Fo".build\farming-contacts-20261212\validation.obj" /Fe".build\farming-contacts-20261212\validate.exe" @.build\farming-contacts-20261212\objects.rsp /link /LIBPATH:"vcpkg_installed\x64-windows\debug\lib" imguid.lib glad.lib glfw3dll.lib assimp-vc143-mtd.lib opengl32.lib user32.lib gdi32.lib gdiplus.lib shell32.lib dbghelp.lib /INCREMENTAL:NO
if errorlevel 1 exit /b 1
".build\farming-contacts-20261212\validate.exe" %*
exit /b %errorlevel%
