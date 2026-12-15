"""Join the three tested platform archives without duplicating the standard library."""
from io import BytesIO
from pathlib import Path
import shutil
import sys
from zipfile import ZipFile, ZIP_DEFLATED


def compare_stdlib(windows, linux):
    with ZipFile(BytesIO(windows)) as left, ZipFile(BytesIO(linux)) as right:
        if sorted(left.namelist()) != sorted(right.namelist()):
            raise SystemExit("Standard library paths differ across platforms")
        for name in left.namelist():
            if left.read(name) != right.read(name):
                raise SystemExit("Standard library file differs across platforms: " + name)


def combine(version):
    parts = Path("parts")
    dest = Path("out") / f"bf2-python-{version}.zip"
    dest.parent.mkdir(exist_ok=True)
    shutil.copyfile(parts / dest.name, dest)
    stdlib = "pylib-2.3.4.zip"
    license_name = "LICENSE-Python.txt"
    with ZipFile(dest, "a", ZIP_DEFLATED) as bundle:
        for name in ("dice_py.dll", "dice_py_d.dll", "dice_py.lib", "dice_py_d.lib"):
            bundle.getinfo(name)
        for arch in ("ia-32", "amd-64"):
            libs = [f"bin/{arch}/libdice_py{suffix}.so" for suffix in ("", "_d")]
            with ZipFile(parts / f"linux-{arch}-{version}.zip") as linux:
                if sorted(linux.namelist()) != sorted(libs + [stdlib, license_name]):
                    raise SystemExit("Unexpected Linux package contents for " + arch)
                if bundle.read(license_name) != linux.read(license_name):
                    raise SystemExit("Python licenses differ")
                compare_stdlib(bundle.read(stdlib), linux.read(stdlib))
                for name in libs:
                    bundle.writestr(linux.getinfo(name), linux.read(name))
        if len(set(bundle.namelist())) != len(bundle.namelist()):
            raise SystemExit("Duplicate entries in " + str(dest))
    print("Combined", dest, "with one shared standard library")


if __name__ == "__main__":
    combine(sys.argv[1])
