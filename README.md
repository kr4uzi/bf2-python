# BF2 Python

Drop-in Python runtimes for Battlefield 2 on Win32. The original project started because several build errors in the parent fork prevented me from building `dice_py.dll`.

## Downloads

Publishing a [release or prerelease](https://github.com/kr4uzi/bf2-python/releases) triggers the Windows builds for that tag. After both versions pass their tests, GitHub Actions attaches two assets, `bf2-python-2.3.4.zip` and `bf2-python-2.7.18.zip`. The same bundles are available as artifacts on successful [workflow runs](https://github.com/kr4uzi/bf2-python/actions/workflows/windows.yml).

Choose one Python version. Each ZIP contains `dice_py.dll` (Release) and `dice_py_d.dll` (Debug) side by side, their import libraries, available symbols, licenses and one shared `pylib-2.3.4.zip`. The 2.7.18 bundle also contains both sets of extensions under `python\`. Debug extensions end in `_d.pyd`.

## Build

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

The 2.3.4 build reproduces the 30 original built-in module names, including `_socket`. The native threading API is present, but Python's `thread` module is absent from that table. This build uses modern MSVC and links zlib 1.3.2 statically. The original binaries used MSVC 7.1 and separate zlib DLLs.

The 2.7.18 build includes `thread` and a built-in `_socket`. The matching `.pyd` extensions, including `select`, are in each artifact's `python\` directory. Merge these files into the server's `python\` directory to use them.

The [Windows workflow](https://github.com/kr4uzi/bf2-python/actions/workflows/windows.yml) starts each DLL in a small embedding application, registers a host module and imports from the packaged standard library. For 2.3.4 it also checks all export names and ordinals against fingerprints of the original DLLs (807 Release, 821 Debug). Running the actual game remains a separate test.

## Optional socket import on BF2 Python 2.3.4

Both the original BF2 library and this build ship the same unmodified `socket.py`. The built-in `_socket` is available directly. The higher-level `socket` module imports `os`, which expects a native module such as `nt`. BF2 omits it.

If your script needs the wrapper, put [bf2_os.py](examples/bf2_os.py) on the script search path and run this once at startup, before the first attempt to import `os` or `socket`.

```python
import bf2_os
import os, socket
```

The example temporarily adds an empty `nt` module and lists it in `sys.builtin_module_names` so the original `os.py` can load. It then restores both settings. The limited `os` module stays cached for the whole interpreter. Pure path operations such as `os.path.join` work, but native functions such as `os.getcwd` and `os.listdir` are unavailable. The example is separate from the release bundles. CI checks the original `socket.py` hash and tests the example in a native host.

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
