# BF2 Python

Embedded Python 2.3.4 and 2.7.18 for Battlefield 2 on Windows and the Linux dedicated server. The original project started because several build errors in the parent fork prevented me from building `dice_py.dll`.

## Downloads

Publishing a [release or prerelease](https://github.com/kr4uzi/bf2-python/releases) builds the tagged code. After the Windows and Linux tests pass, GitHub Actions attaches two ZIPs, `bf2-python-2.3.4.zip` and `bf2-python-2.7.18.zip`. The same bundles are available from successful [workflow runs](https://github.com/kr4uzi/bf2-python/actions/workflows/build.yml).

Choose **one** Python version and back up the originals. Each ZIP contains all three targets and a shared `pylib-2.3.4.zip`. BF2 uses that filename for both versions. Keep the library and its matching ZIP together.

| Target | Release | Debug |
| --- | --- | --- |
| Windows x86 | `dice_py.dll` | `dice_py_d.dll` |
| Linux x86 | `bin/ia-32/libdice_py.so` | `bin/ia-32/libdice_py_d.so` |
| Linux x86-64 | `bin/amd-64/libdice_py.so` | `bin/amd-64/libdice_py_d.so` |

Use **Release** with the retail server. Debug enables CPython reference tracing and requires a host and extensions compiled for that object layout.

- **Linux** — Copy the appropriate `bin/<arch>/libdice_py.so` and `pylib-2.3.4.zip` to the same relative paths in the server directory. The Linux builds use system zlib and search `pylib-2.3.4.zip:scripts` at startup. CI targets glibc 2.35. On older distributions build locally against the installed glibc.
- **Windows** — Copy the DLL and standard library to the game directory. For 2.7.18 also merge the matching extensions from `python/` into the game's `python/` directory. Debug extensions end in `_d.pyd`. The bundles include Windows import libraries and available symbols.

## Build on Linux

On x86-64 Ubuntu 22.04 or newer, install the native tools and optionally the 32-bit toolchain.

```sh
sudo apt-get install build-essential binutils git curl python3 zlib1g-dev
sudo apt-get install gcc-multilib lib32z1-dev  # ia-32 only

python3 build.py --version 2.3.4 --arch amd-64 --test
python3 build.py --version 2.7.18 --arch ia-32 --config Debug --test
```

The default architecture follows the Python 3 interpreter's pointer size. Outputs go to `out/<version>/<config>/bin/<arch>/`, with the standard library in `out/<version>/<config>/`. Run `python3 build.py all --arch amd-64 --bundle --test` to build both versions and configurations for AMD64. The native bundles are named `out/linux-<arch>-<version>.zip`. CI combines them with Windows after comparing the standard library files across platforms.

## Build on Windows

To build locally on Windows, install Python 3 (CI uses 3.12), Git and Visual Studio 2022 with the x86 C++ build tools and Windows SDK. Run the commands below in a regular terminal with `python`, `git`, `curl.exe` and `tar.exe` on PATH. `build.py` sets up the x86 compiler environment, downloads the pinned sources and applies the patches. It uses only the Python standard library.

| Command | Runtime DLL |
| --- | --- |
| `python build.py --version 2.3.4 --config Release` | `out\2.3.4\Release\dice_py.dll` |
| `python build.py --version 2.3.4 --config Debug` | `out\2.3.4\Debug\dice_py_d.dll` |
| `python build.py --version 2.7.18 --config Release` | `out\2.7.18\Release\dice_py.dll` |
| `python build.py --version 2.7.18 --config Debug` | `out\2.7.18\Debug\dice_py_d.dll` |

Each directory contains the matching import library and `pylib-2.3.4.zip`. BF2 uses that archive name for **both** versions. Back up your originals and keep the DLL and ZIP from the same build together. Use Release with the retail server. Debug enables CPython reference tracing and requires a host and extensions built for the debug object layout.

- `python build.py all --test` builds and verifies all four combinations. Append `--test` to an individual build to verify just that target.
- `python build.py all --bundle --test` creates both ZIPs in `out\` and tests the extracted runtimes. Use `python build.py --version 2.3.4 --bundle --test` for just one version.
- `python build.py` defaults to 2.7.18 Release. Use `python build.py --config Debug` for 2.7.18 Debug. Omitting the version on a single build also copies the DLL, import library and ZIP to the repository root.
- Short forms such as `python build.py 2.3.4 Debug` and `python build.py -version:2.3.4 -cfg:debug` work too.
- A normal build refreshes generated sources in `build\`. Use `--skip-patch` to reuse an already patched tree, preferring `python-<version>\` in the repository root over the generated copy.

## Compatibility and tests

The 2.3.4 builds reproduce the original 30 built-in names, including `_socket`. The native threading API is present, but the Python `thread` module is absent. Windows uses modern MSVC and links zlib 1.3.2 statically. The original Windows binaries used MSVC 7.1 and separate zlib DLLs.

Two changes to the pinned CPython 2.3.4 sources affect ZIP imports and sockets.

- **Matches DICE on Windows and Linux.** The [shared ZIP patch](legacy/zipimport.patch) uses `Oi` to pass the integer `-15` to zlib, matching all three original Windows DLLs and both Linux libraries. This [CPython fix](https://github.com/python/cpython/commit/ee8f10fa37335cbbb8830c200edefd91605c22ac) prevents compressed imports from failing on AMD64 Linux.
- **Intentional deviation from DICE on Linux.** The [Linux socket patch](linux/2.3.4.patch) applies [CPython's correction to `inet_ntop`](https://github.com/python/cpython/commit/80961f3ca90ab48470fad8bb2310f19896ec9b7b). Both original Linux 1.5.3153.0 libraries clear one byte beyond the address buffer. Our native `_socket` implementation clears only the buffer. The bundled `socket.py` stays byte-for-byte identical to the original.

Python 2.7.18 adds `thread` and other modules. Linux builds common extensions directly into the library. **2.7.18 compatibility with the retail server is experimental.** The Linux build adapts the type object layout for BF2's copies of Python data objects and provides the original `Py_InitModule4` entry point on AMD64. A 2.3 host loading 2.7.18 reports a Python C API version warning (1012 vs 1013). Use matching patched headers for native extensions.

CI starts each packaged runtime in a native application, registers a host module and checks compressed imports, sockets and shutdown. It also verifies the following properties.

- Both Windows Release versions provide all 47 Python symbols imported by the retail server. Windows 2.3.4 export names and ordinals match the original DLLs (807 Release, 821 Debug).
- Both Linux release versions provide the 47 Python symbols referenced by the BF2 1.5.3153.0 server, including the expected sizes for nine data symbols. The 2.3.4 Release libraries also match all 873 original `Py*` and `_Py*` export names.
- On each Linux architecture, one executable compiled against 2.3.4 calls into both release libraries and exercises Python-to-C callbacks and exceptions.

### Verify against the original BF2 1.5 servers

CI also tests **2.3.4 Release** against the [Windows unranked server](https://ftp.bf-games.net/server-files/bf2/Battlefield-2-Server-Unranked-v1.50.exe) and [Linux dedicated server](https://ftp.bf-games.net/server-files/bf2/bf2-linuxded-1.5.3153.0-installer.tgz). Each job checks the installer's size and SHA-256 before unpacking selected files into a temporary directory. It checks the server executable, Python runtime and standard library against their own SHA-256 pins. The installers never run. The CI jobs reuse the verified installer in the runner's temporary directory and keep all original files out of the build outputs, caches and release bundles.

- The three server executables must import the same [47 Python symbols](tests/bf2-imports.txt). CI compares the actual DLL names and ordinals on Windows and all exported Python names, symbol types and data sizes on Linux.
- The rebuilt ZIP must contain all 992 original Python sources. The comparison allows line ending changes and expanded CVS keywords. The existing byte check for `socket.py` still applies.
- One compiled host runs with the packaged runtime and ZIP, the original pair, and the rebuilt runtime with the original ZIP. It checks Python-to-C callbacks, object types, errors, built-ins, compressed imports, sockets and shutdown. Both original Linux libraries report `sys.platform == 'unknown'`. The 2.3.4 builds reproduce that value. Linux 2.7.18 still reports `linux2`.

To repeat the comparison, set `BF2_SERVER_INSTALLER` to `download` or the path to the same installer. Leave it unset for the regular `--test` checks without a server download.

```powershell
$env:BF2_SERVER_INSTALLER = 'download'
python build.py 2.3.4 --bundle --test
```

```sh
BF2_SERVER_INSTALLER=download python3 build.py 2.3.4 --arch amd-64 --bundle --test

# The original IA-32 library also needs libstdc++.so.5 on Ubuntu 22.04.
sudo dpkg --add-architecture i386
sudo apt-get update
sudo apt-get install libstdc++5:i386
BF2_SERVER_INSTALLER=download python3 build.py 2.3.4 --arch ia-32 --bundle --test
```

For static inspection of a local Linux installation, run `python3 tests/linux_reference.py /path/to/bf2`.

### Dedicated server integration tests

CI starts the real BF2 1.5 dedicated server on Windows x86, Linux IA-32 and Linux AMD64 with three runtimes per platform. The first uses DICE's 2.3.4 library and ZIP. The other two use the Release library, ZIP and applicable Windows extensions from the 2.3.4 and 2.7.18 build bundles.

Each run uses a fresh temporary directory, LAN settings and loopback addresses. Internet listing, PunkBuster and voice are disabled. A [test admin script](tests/server_probe.py) waits for the playing state and five server updates. It reads the active map, game mode, control points and tickets from the stock BF2 game logic. The 16-player Strike at Karkand Conquest map must have four control points and 100/110 tickets. The test checks the Python version and platform, requests `quit` and requires a clean exit within 90 seconds. It does not require a client or exercise the default remote admin script.

To run after building the bundles with `--bundle`, use the matching command below. Set `BF2_SERVER_INSTALLER` to a local pinned installer to skip the download.

```powershell
python tests/server.py --version 2.3.4
python tests/server.py --version 2.7.18
```

```sh
# Ubuntu 22.04, in addition to the build and runtime dependencies above
sudo apt-get install libncurses5 libncurses5:i386
python3 tests/server.py --arch amd-64
python3 tests/server.py --arch ia-32
```

The 2.3.4 test includes the original server baseline. Both Debug and Release embedding tests check Python 2.7.18's platform values on Windows (`sys.platform == 'win32'`, `os.name == 'nt'`) and Linux (`sys.platform == 'linux2'`, `os.name == 'posix'`).

## Optional socket import on BF2 Python 2.3.4

Both the original BF2 library and this build ship the same unmodified `socket.py`. The built-in `_socket` is available directly. The higher-level `socket` module imports `os`, which expects `nt` on Windows or `posix` on Linux. BF2 omits both.

If your script needs the wrapper, put [bf2_os.py](examples/bf2_os.py) on the script search path and run this once at startup, before the first attempt to import `os` or `socket`.

```python
import bf2_os
import os, socket
```

The example temporarily adds an empty `nt` or `posix` module and lists it in `sys.builtin_module_names` so the original `os.py` can load. On Linux, startup can leave `os` partially initialized after a failed import through `warnings`. The example retries that import and then restores the built-in list and removes the temporary module. The limited `os` module stays cached for the whole interpreter. Pure path operations such as `os.path.join` work, but native functions such as `os.getcwd` and `os.listdir` are unavailable. The example is separate from the release bundles. CI checks the original `socket.py` hash and tests the example in a native host.

## Original debugpy experiment with Python 2.7.18

My initial motivation was to test my own BF2 Python debugger's multithreading capabilities and see whether Visual Studio Code's Python debugger (debugpy) would launch. **I was unable to connect to the debugpy session.** I wondered whether an older Python extension for VS Code was needed. Since my own BF2 Python debugger already worked, I didn't investigate further.

These are the steps I tried, updated for the current build paths.

1. Build and install the 2.7.18 Release `dice_py.dll` and `pylib-2.3.4.zip` after backing up the originals.
2. Have a local Python 2.7 installation.
3. Download [debugpy 1.5.1](https://pypi.org/project/debugpy/1.5.1/#files).
4. Install it with `C:\Python27\python.exe -m pip install <downloaded debugpy>.whl`.
5. Copy `C:\Python27\Lib\site-packages\debugpy` to `C:\Battlefield 2\python\debugpy`.
6. Copy the Release `.pyd` files from `out\2.7.18\Release\python\` to `C:\Battlefield 2\python`. Skip files ending in `_d.pyd`.
7. Modify `C:\Battlefield 2\python\bf2\__init__.py` as shown below.

```python
import host
import sys
# debugpy begin
sys.path.insert(0, 'python') # this will allow debugpy to be loaded (which itself needs the *.pyd files in the /python folder)
import debugpy
debugpy.listen(5678)
debugpy.wait_for_client()
# debugpy end

from bf2.Timer import Time
#...
```

I haven't yet found a way to statically link and load all dynamically loaded modules (`*.pyd`).
The standard BF2 Python (2.3.4) includes `_socket` in `PyImport_Inittab` (`config.c`).
