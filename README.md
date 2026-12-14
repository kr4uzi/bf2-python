# BF2 Python

Drop-in Python runtimes for Battlefield 2 on Win32. The original project started because several build errors in the parent fork prevented me from building `dice_py.dll`.

## Build

Install Visual Studio 2022 with the x86 C++ build tools and Windows SDK, plus Git. Use a Windows command prompt with `git`, `curl.exe` and `tar.exe` on PATH. Only the optional `--test` step requires Python 3. The script finds Visual Studio, downloads the pinned sources and applies the patches.

| Command | Runtime DLL |
| --- | --- |
| `build.bat -version:2.3.4 -cfg:release` | `out\2.3.4\Release\dice_py.dll` |
| `build.bat -version:2.3.4 -cfg:debug` | `out\2.3.4\Debug\dice_py_d.dll` |
| `build.bat -version:2.7.18 -cfg:release` | `out\2.7.18\Release\dice_py.dll` |
| `build.bat -version:2.7.18 -cfg:debug` | `out\2.7.18\Debug\dice_py_d.dll` |

Each directory contains the matching import library and `pylib-2.3.4.zip`. BF2 uses that archive name for **both** versions. Back up your originals and keep the DLL and ZIP from the same build together. Use Release with the retail server. Debug enables CPython reference tracing and requires a host and extensions built for the debug object layout.

- `build.bat all` builds all four combinations. Append `--test` to any build command to verify the DLLs.
- `-version:` accepts `2.3.4` or `2.7.18`. You can also use positional arguments, for example `build.bat 2.3.4 Debug`.
- `build.bat` defaults to 2.7.18 Release. The older `build.bat -cfg:debug` selects 2.7.18 Debug. Both commands also copy the DLL, import library and ZIP to the repository root.
- The normal build refreshes generated sources in `build\`. Use `-skip-patch` to reuse an already patched tree, preferring `python-<version>\` in the repository root over the generated copy.

## Compatibility and tests

The 2.3.4 build reproduces the 30 original built-in module names, including `_socket`. The native threading API is present, but Python's `thread` module is absent from that table. BF2 also omits `nt`, so the bundled `socket.py` avoids importing `os`. Other scripts that require a full `os` module may fail. This build uses modern MSVC and links zlib 1.3.2 statically. The original binaries used MSVC 7.1 and separate zlib DLLs.

The 2.7.18 build includes `thread` and a built-in `_socket`. The matching `.pyd` extensions, including `select`, are in each artifact's `python\` directory. Merge these files into the server's `python\` directory to use them.

The [Windows workflow](https://github.com/kr4uzi/bf2-python/actions/workflows/windows.yml) starts each DLL in a small embedding application, registers a host module and imports from the packaged standard library. For 2.3.4 it also checks all export names and ordinals against fingerprints of the original DLLs (807 Release, 821 Debug). Running the actual game remains a separate test.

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
