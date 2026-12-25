"""Check Linux BF2 ELF imports and boot a native embedder against packaged files."""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

from compatibility import verify_original
from linux_reference import IMPORTS, check_exports, output, symbols
from verify import SOCKET_234

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent


def check(library, arch, version, debug):
    bits = 32 if arch == "ia-32" else 64
    header = library.read_bytes()[:20]
    if (header[:6] != b"\x7fELF" + bytes([bits // 32, 1])
            or int.from_bytes(header[18:20], "little") != (3 if bits == 32 else 62)):
        raise SystemExit("Wrong ELF target for " + str(library))
    dynamic = output("readelf", "-Wd", library)
    if not any("SONAME" in line and f"[{library.name}]" in line for line in dynamic):
        raise SystemExit("Incorrect shared library name")
    exports = {k: v for k, v in symbols(library).items() if v[2] != "UND"}
    if debug:
        if "Py_InitModule4TraceRefs" not in exports or "Py_InitModule4" in exports:
            raise SystemExit("Unexpected debug ABI")
    else:
        required = IMPORTS.read_text().split()
        missing = set(required).difference(exports)
        if missing:
            raise SystemExit(f"Missing BF2 imports: {sorted(missing)}")
        for name in required:
            if name.endswith("_Type"):
                size = 192 if bits == 32 else 376
            elif name == "_Py_NoneStruct":
                size = bits // 4
            elif name == "PyExc_RuntimeError":
                size = bits // 8
            elif name in ("Py_NoSiteFlag", "Py_VerboseFlag"):
                size = 4
            else:
                continue
            if exports[name][:2] != ("OBJECT", size):
                raise SystemExit(f"Wrong {name} layout: expected {size}, got {exports[name]}")
        print(f"ELF{bits}: all {len(required)} BF2 imports and data sizes passed", flush=True)
        if version == "2.3.4":
            check_exports(exports)


def verify(arch, version, config, package):
    debug = config == "Debug"
    name = "libdice_py_d.so" if debug else "libdice_py.so"
    tree = ROOT / "build" / arch / version / config
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        if package.is_file():
            with zipfile.ZipFile(package) as archive:
                archive.extractall(work)
        else:
            shutil.copy2(package / "pylib-2.3.4.zip", work)
            shutil.copytree(package / "bin" / arch, work / "bin" / arch)
        library = work / "bin" / arch / name
        check(library, arch, version, debug)
        if version == "2.3.4":
            with zipfile.ZipFile(work / "pylib-2.3.4.zip") as lib:
                if hashlib.sha256(lib.read("socket.py")).hexdigest() != SOCKET_234:
                    raise SystemExit("Modified socket.py in the 2.3.4 archive")
            (work / "scripts").mkdir()
            shutil.copy2(ROOT / "examples/bf2_os.py", work / "scripts")
        exe = library.parent / "smoke"
        subprocess.run(["gcc", "-m32" if arch == "ia-32" else "-m64", "-fno-pie", "-no-pie",
                        "-I", tree, "-I", tree / "Include", TESTS / "smoke.c",
                        library, "-Wl,-rpath,$ORIGIN", "-o", exe], check=True)
        env = dict(os.environ, PYTHONHOME="/no/system/python", PYTHONPATH="/no/system/modules")
        env.pop("LD_LIBRARY_PATH", None)
        subprocess.run([exe], cwd=work, env=env, check=True, timeout=30)
        if version == "2.3.4" and not debug:
            verify_original(work, exe, arch, env)


def verify_host(arch):
    """Compile once with 2.3 headers and exercise the same host with both libraries."""
    tree = ROOT / "build" / arch / "2.3.4" / "Release"
    original = ROOT / "out/2.3.4/Release/bin" / arch
    with tempfile.TemporaryDirectory() as tmp:
        host = Path(tmp) / "host"
        subprocess.run(["gcc", "-m32" if arch == "ia-32" else "-m64", "-fno-pie", "-no-pie",
                        "-I", tree, "-I", tree / "Include", TESTS / "linux_host.c",
                        "-L", original, "-ldice_py", "-o", host], check=True)
        for version in ("2.3.4", "2.7.18"):
            work = ROOT / "out" / version / "Release"
            env = dict(os.environ, LD_LIBRARY_PATH=str(work / "bin" / arch))
            subprocess.run([host, version], cwd=work, env=env, check=True, timeout=30)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        verify_host(sys.argv[1])
    else:
        verify(*sys.argv[1:4], Path(sys.argv[4]))
