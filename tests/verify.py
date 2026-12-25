"""Check the public ABI, then start the built interpreter in a native host."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

from compatibility import verify_original, windows_exports
from linux_reference import IMPORTS

# SHA256 of "ordinal name\n" records in ordinal order from the original
# 32-bit BF2 DLLs. Addresses and compiler metadata are deliberately ignored.
EXPORTS_234 = {
    "Release": "9a490118c31fe8b61205c7f9ceae69db7233c505cdeb91be46345b180c34bbe4",
    "Debug": "c0eaf25740b5bfd6b9fce2a684aef6a3c5dcde29b73466cbdf2a20e5a0b656bf",
}
# Original BF2 socket.py, also identical to the upstream CPython 2.3.4 file.
SOCKET_234 = "1b8366c4ea3dfc23db5ae57d0e63ff0ddd6db6d8c94d26472814118770a69a5d"


def verify(source, out, version, config, bundled=False):
    debug = config == "Debug"
    name = "dice_py_d" if debug else "dice_py"
    exports = windows_exports(out / (name + ".dll"))
    symbols = {symbol for _, symbol in exports}
    init = "Py_InitModule4TraceRefs" if debug else "Py_InitModule4"
    if init not in symbols or ("_Py_RefTotal" in symbols) != debug:
        raise SystemExit("Unexpected Python ABI for " + name)
    if not debug:
        missing = set(IMPORTS.read_text().split()) - symbols
        if missing:
            raise SystemExit(f"Missing Win32 BF2 imports: {sorted(missing)}")
    print("Found", len(exports), "exports including", init)
    if version == "2.3.4":
        table = "".join("%d %s\n" % row for row in exports)
        if hashlib.sha256(table.encode("ascii")).hexdigest() != EXPORTS_234[config]:
            print(table)
            raise SystemExit("Export names or ordinals differ from the original " + name)

    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "smoke.exe"
        # Keep the host beside its DLL and run with the packaged library on sys.path.
        shutil.copy2(out / (name + ".dll"), tmp)
        shutil.copy2(out / "pylib-2.3.4.zip", tmp)
        if version == "2.3.4":
            with zipfile.ZipFile(Path(tmp) / "pylib-2.3.4.zip") as lib:
                if hashlib.sha256(lib.read("socket.py")).hexdigest() != SOCKET_234:
                    raise SystemExit("socket.py differs from the original BF2 library")
            # Only the test caller opts in. The example stays outside the bundle.
            scripts = Path(tmp) / "python"
            scripts.mkdir()
            shutil.copy2(Path(__file__).resolve().parents[1] / "examples/bf2_os.py", scripts)
        else:
            extensions = out / "python"
            if not bundled and any(p.stem.endswith("_d") != debug for p in extensions.glob("*.pyd")):
                raise SystemExit("Mixed Debug and Release extensions")
            shutil.copytree(extensions, Path(tmp) / "python")
        subprocess.run(["cl", "/nologo", "/MTd" if debug else "/MT",
                        "/I" + str(source / "Include"), "/I" + str(source / "PC"),
                        Path(__file__).with_name("smoke.c").resolve(), "/Fe:" + str(exe),
                        "/link", "/LIBPATH:" + str(out)], cwd=tmp, check=True)
        subprocess.run([exe], cwd=tmp, check=True, timeout=30)
        if version == "2.3.4" and not debug:
            verify_original(Path(tmp), exe)


def verify_bundle(source, version, config, filename):
    required = {"dice_py.dll", "dice_py_d.dll", "dice_py.lib", "dice_py_d.lib",
                "pylib-2.3.4.zip", "LICENSE-Python.txt"}
    if version == "2.3.4":
        required.add("LICENSE-zlib.txt")
    else:
        required.update(("python/select.pyd", "python/select_d.pyd"))
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(filename) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise SystemExit("Duplicate paths in " + filename)
        missing = required.difference(names)
        if missing:
            raise SystemExit(f"Missing files in {filename}: {sorted(missing)}")
        archive.extractall(tmp)
        print(f"Testing {version} {config} from {filename} ({len(names)} files)", flush=True)
        verify(source, Path(tmp), version, config, bundled=True)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    source, version, config, *archive = sys.argv[1:]
    if archive:
        verify_bundle(Path(source), version, config, *archive)
    else:
        verify(Path(source), root / "out" / version / config, version, config)
