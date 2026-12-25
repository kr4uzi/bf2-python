"""Compare a packaged 2.3.4 Release with the original BF2 dedicated server."""
import os
import re
import shutil
import subprocess
import zipfile

from linux_reference import IMPORTS, inspect, symbols
from originals import STDLIB, original_runtime


def windows_exports(dll):
    dump = subprocess.check_output(["dumpbin", "/nologo", "/exports", dll])
    rows = re.findall(rb"^\s*(\d+)\s+[0-9A-Fa-f]+\s+[0-9A-Fa-f]{8}\s+(\S+)", dump, re.M)
    return sorted((int(i), symbol.decode("ascii")) for i, symbol in rows)


def check_windows(root, library):
    host = root / "bf2_w32ded.exe"
    dump = subprocess.check_output(["dumpbin", "/nologo", "/imports:dice_py.dll", host])
    imports = sorted(s.decode("ascii") for s in re.findall(rb"^\s*[\da-fA-F]+\s+(_?Py\w+)\s*$", dump, re.M))
    if imports != IMPORTS.read_text().split():
        raise SystemExit(f"Unexpected Win32 BF2 Python imports: {imports}")
    exports = windows_exports(library)
    if exports != windows_exports(root / library.name):
        raise SystemExit("Win32 export names or ordinals differ from the original DLL")
    print(f"Matched {len(imports)} server imports and {len(exports)} Win32 exports and ordinals")


def check_linux(directory, library):
    reference = inspect(directory)
    built = {k: v for k, v in symbols(library).items() if v[2] != "UND"}
    if built.keys() != reference.keys():
        raise SystemExit(f"ELF export differences: {sorted(built.keys() ^ reference.keys())}")
    for name, (kind, size, _) in reference.items():
        if built[name][0] != kind or (kind == "OBJECT" and built[name][1] != size):
            raise SystemExit(f"{name}: expected {reference[name]}, got {built[name]}")
    print(f"Matched all {len(built)} ELF symbol types and exported data sizes")


def source_lines(data):
    # DICE shipped a CVS checkout. Git stores unexpanded keywords and LF endings.
    return re.sub(rb"\$(Id|Revision|Date|Author|Source|Header): [^$\r\n]* \$", rb"$\1$", data).splitlines()


def check_sources(original, rebuilt):
    with zipfile.ZipFile(original) as retail, zipfile.ZipFile(rebuilt) as package:
        sources = [name for name in retail.namelist() if name.endswith(".py")]
        for name in sources:
            if source_lines(retail.read(name)) != source_lines(package.read(name)):
                raise SystemExit("Standard library differs from BF2: " + name)
    print(f"Matched all {len(sources)} original Python sources")


def verify_original(work, exe, arch=None, env=None):
    """Use the exact smoke executable that just passed with the packaged files."""
    source = os.environ.get("BF2_SERVER_INSTALLER")
    if not source:
        return
    with original_runtime(source, arch) as root:
        check_sources(root / STDLIB, work / STDLIB)
        if arch:
            directory = root / "bin" / arch
            scripts = "scripts"
            check_linux(directory, exe.parent / "libdice_py.so")
        else:
            directory = root
            scripts = "python"
            check_windows(root, exe.parent / "dice_py.dll")

        # The host resolves the DLL or $ORIGIN relative to its own directory.
        host = directory / exe.name
        shutil.copy2(exe, host)
        (root / scripts).mkdir()
        shutil.copy2(work / scripts / "bf2_os.py", root / scripts)
        print("Testing the original runtime and original ZIP", flush=True)
        subprocess.run([host], cwd=root, env=env, check=True, timeout=30)

        # work is the disposable test directory, never the build output.
        shutil.copy2(root / STDLIB, work / STDLIB)
        print("Testing the replacement runtime with the original ZIP", flush=True)
        subprocess.run([exe], cwd=work, env=env, check=True, timeout=30)
