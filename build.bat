@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "version="
set "config="
set "skipPatch="
set "test="
set "copyToRoot="

:parse
if "%~1"=="" goto parsed
if /i "%~1"=="--help" goto help
if /i "%~1"=="-skip-patch" (set "skipPatch=1" & goto next)
if /i "%~1"=="--test" (set "test=1" & goto next)
if /i "%~1"=="all" if not defined version (set "version=all" & goto next)
for %%V in (2.3.4 2.7.18) do if not defined version (
    if "%~1"=="%%V" (set "version=%%V" & goto next)
    if /i "%~1"=="-version:%%V" (set "version=%%V" & goto next)
)
for %%C in (Release Debug) do if not defined config (
    if /i "%~1"=="%%C" (set "config=%%C" & goto next)
    if /i "%~1"=="-cfg:%%C" (set "config=%%C" & goto next)
)
echo Invalid or duplicate argument: "%~1" 1>&2
exit /b 2
:next
shift
goto parse

:help
echo build.bat [-version:2.3.4 ^| -version:2.7.18] [-cfg:release ^| -cfg:debug] [-skip-patch] [--test]
echo build.bat all [--test]
exit /b 0

:parsed
if not defined version (
    set "version=2.7.18"
    set "copyToRoot=1"
)
if "%version%"=="all" (
    if defined config (echo all includes both configurations. 1>&2 & exit /b 2)
    set "version=2.3.4 2.7.18"
    set "config=Release Debug"
)
if not defined config set "config=Release"

pushd "%~dp0" || exit /b 1
call :build
set "status=%errorlevel%"
popd
exit /b %status%

:build
if /i not "%VSCMD_ARG_TGT_ARCH%"=="x86" call :setupVS
if /i not "%VSCMD_ARG_TGT_ARCH%"=="x86" (
    echo Visual Studio with the C++ x86 build tools is required. 1>&2
    exit /b 1
)
if not defined PlatformToolset set "PlatformToolset=v143"
if not exist build mkdir build || exit /b 1
for %%V in (%version%) do (
    call :prepare %%V || exit /b 1
    for %%C in (%config%) do (
        call :target %%V %%C || exit /b 1
    )
)
exit /b 0

:setupVS
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%VSWHERE%" exit /b 1
for /f "usebackq tokens=*" %%i in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSROOT=%%i"
if not defined VSROOT exit /b 1
call "%VSROOT%\Common7\Tools\VsDevCmd.bat" -arch=x86 -host_arch=x64
exit /b %errorlevel%

:prepare
set "src=build\python-%1"
if "%1"=="2.3.4" (
    set "revision=dedb2934aa70cd45d3999bc222f1f97575067fe5"
    set "patches=legacy"
    rem zlib 1.3.2
    call :unpack madler/zlib da607da739fa6047df13e66a2af6b8bec7c2a498 build\zlib || exit /b 1
) else (
    set "revision=8d21aa21f2cbc6d50aab3f420bb23be1d081dac4"
    set "patches=patches"
)
if not defined skipPatch goto fresh
if exist "python-%1" set "src=python-%1"
if exist "%src%\Include\Python.h" exit /b 0
echo -skip-patch requires a prepared tree at %src% 1>&2
exit /b 1

:fresh
call :unpack python/cpython %revision% %src% || exit /b 1
for %%F in (%patches%\*.patch) do (
    git apply --whitespace=nowarn --directory=build/python-%1 "%%F" || exit /b 1
)
exit /b 0

:unpack
setlocal
set "archive=build\%2.tar.gz"
if not exist "%archive%" (
    curl.exe -fsSL --retry 3 -o "%archive%.part" "https://github.com/%1/archive/%2.tar.gz" || exit /b 1
    move /y "%archive%.part" "%archive%" >nul || exit /b 1
)
rem Only refresh generated trees. The old Mac utilities have invalid Windows filenames.
if exist "%3" rmdir /s /q "%3"
mkdir "%3" || exit /b 1
set "parts="
if "%1"=="python/cpython" set "parts=cpython-%2/Include cpython-%2/Lib cpython-%2/Modules cpython-%2/Objects cpython-%2/Parser cpython-%2/PC cpython-%2/PCbuild cpython-%2/Python cpython-%2/LICENSE cpython-%2/setup.py"
tar.exe -xzf "%archive%" -C "%3" --strip-components 1 %parts% || exit /b 1
exit /b 0

:target
setlocal
echo Building Win32 Python %1 %2
set "name=dice_py"
if "%2"=="Debug" set "name=dice_py_d"
set "out=out\%1\%2"
if not exist "%out%" mkdir "%out%" || exit /b 1
if "%1"=="2.3.4" (
    set "bin=build\2.3.4\%2"
    call :legacy %2 || exit /b 1
    copy /y build\zlib\LICENSE "%out%\LICENSE-zlib.txt" >nul || exit /b 1
) else (
    set "bin=%src%\PCbuild\win32"
    call :modern %2 || exit /b 1
)
copy /y "%src%\LICENSE" "%out%\LICENSE-Python.txt" >nul || exit /b 1
for %%E in (dll lib) do (
    copy /y "%bin%\%name%.%%E" "%out%\" >nul || exit /b 1
)
if exist "%bin%\%name%.pdb" copy /y "%bin%\%name%.pdb" "%out%\" >nul || exit /b 1

rem List the top-level entries so zipimport sees re.py, not Lib/re.py or ./re.py.
dir /b /a "%src%\Lib" >build\lib-files.txt || exit /b 1
tar.exe -a -cf "%out%\pylib-2.3.4.zip" --exclude "*.pyc" --exclude "*.pyo" ^
    -C "%src%\Lib" -T "%CD%\build\lib-files.txt" || exit /b 1
if defined test (
    python tests\verify.py "%CD%\%src%" %1 %2 || exit /b 1
)
if defined copyToRoot (
    for %%F in (%name%.dll %name%.lib pylib-2.3.4.zip) do (
        copy /y "%out%\%%F" . >nul || exit /b 1
    )
)
echo Built %out%
exit /b 0

:legacy
rem CPython 2.3.4 shipped a VC6 .dsp. Build the fixed BF2 source set directly.
if not exist "%bin%" mkdir "%bin%" || exit /b 1
(
    for /f %%F in (legacy\pythoncore.files) do echo %src%\%%F
    echo legacy\config.c
    for %%F in (adler32 crc32 inffast inflate inftrees zutil deflate trees compress) do echo build\zlib\%%F.c
) >"%bin%\sources.rsp"
set "flags=/LD /MT /O2 /DNDEBUG"
if "%1"=="Debug" set "flags=/LDd /MTd /Od /Z7"
cl /nologo /MP %flags% /DWIN32 /DPy_BUILD_CORE /D_USE_32BIT_TIME_T ^
    /DHAVE_INET_PTON /DHAVE_SNPRINTF /D_CRT_SECURE_NO_WARNINGS /D_CRT_NONSTDC_NO_DEPRECATE ^
    /I%src%\Include /I%src%\PC /I%src%\Python /Ibuild\zlib ^
    /Fo%bin%\ /Fe:%bin%\%name%.dll @%bin%\sources.rsp ^
    /link /machine:x86 /incremental:no /implib:%bin%\%name%.lib ^
    user32.lib advapi32.lib shell32.lib ws2_32.lib || exit /b 1
exit /b 0

:modern
msbuild "%src%\PCbuild\pcbuild.proj" /m /nologo /v:minimal ^
    /p:Platform=Win32 /p:Configuration=%1 /p:PlatformToolset=%PlatformToolset% ^
    /p:WindowsTargetPlatformVersion=%UCRTVersion% ^
    /p:IncludeExternals=false /p:IncludeTests=false || exit /b 1

rem PCbuild shares its output folder between configurations.
if not exist "%out%\python" mkdir "%out%\python" || exit /b 1
for %%F in ("%bin%\*.pyd") do (
    call :extension "%%F" %1 || exit /b 1
)
exit /b 0

:extension
set "stem=%~n1"
set "kind=Release"
if /i "%stem:~-2%"=="_d" set "kind=Debug"
if "%2"=="%kind%" copy /y "%~1" "%out%\python\" >nul || exit /b 1
exit /b 0
