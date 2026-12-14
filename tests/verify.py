"""Check the public ABI, then start the built interpreter in a native host."""
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

# SHA256 of "ordinal name\n" records in ordinal order from the original
# 32-bit BF2 DLLs. Addresses and compiler metadata are deliberately ignored.
EXPORTS_234 = {
    "Release": "9a490118c31fe8b61205c7f9ceae69db7233c505cdeb91be46345b180c34bbe4",
    "Debug": "c0eaf25740b5bfd6b9fce2a684aef6a3c5dcde29b73466cbdf2a20e5a0b656bf",
}


def verify(source, out, version, config):
    debug = config == "Debug"
    name = "dice_py_d" if debug else "dice_py"
    dump = subprocess.check_output(["dumpbin", "/nologo", "/exports", out / (name + ".dll")])
    rows = re.findall(rb"^\s*(\d+)\s+[0-9A-Fa-f]+\s+[0-9A-Fa-f]{8}\s+(\S+)", dump, re.M)
    exports = sorted((int(i), symbol.decode("ascii")) for i, symbol in rows)
    symbols = {symbol for _, symbol in exports}
    init = "Py_InitModule4TraceRefs" if debug else "Py_InitModule4"
    if init not in symbols or ("_Py_RefTotal" in symbols) != debug:
        raise SystemExit("Unexpected Python ABI for " + name)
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
        if version == "2.7.18":
            extensions = out / "python"
            if any(p.stem.endswith("_d") != debug for p in extensions.glob("*.pyd")):
                raise SystemExit("Mixed Debug and Release extensions")
            shutil.copytree(extensions, Path(tmp) / "python")
        subprocess.run(["cl", "/nologo", "/MTd" if debug else "/MT",
                        "/I" + str(source / "Include"), "/I" + str(source / "PC"),
                        Path(__file__).with_name("smoke.c").resolve(), "/Fe:" + str(exe),
                        "/link", "/LIBPATH:" + str(out)], cwd=tmp, check=True)
        subprocess.run([exe], cwd=tmp, check=True, timeout=30)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    source, version, config = sys.argv[1:]
    verify(Path(source), root / "out" / version / config, version, config)
