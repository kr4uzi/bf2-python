@echo off
setlocal
if /i "%VSCMD_ARG_TGT_ARCH%"=="x86" goto build

set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%VSWHERE%" goto missing
for /f "usebackq tokens=*" %%i in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSROOT=%%i"
if not defined VSROOT goto missing
call "%VSROOT%\Common7\Tools\VsDevCmd.bat" -arch=x86 -host_arch=x64 || exit /b 1

:build
python "%~dp0build.py" %*
exit /b %errorlevel%

:missing
echo Visual Studio with the C++ x86 build tools is required. 1>&2
exit /b 1
