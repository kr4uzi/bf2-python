"""Win32 builds for the two Python runtimes used by Battlefield 2."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
REVISIONS = {
    "2.3.4": "dedb2934aa70cd45d3999bc222f1f97575067fe5",
    "2.7.18": "8d21aa21f2cbc6d50aab3f420bb23be1d081dac4",
}
ZLIB = "da607da739fa6047df13e66a2af6b8bec7c2a498"  # zlib 1.3.2


def run(*args, cwd=ROOT):
    subprocess.run(args, cwd=cwd, check=True)


def unpack(repo, revision, destination, paths=()):
    """Cache the pinned download, and always patch a clean source tree."""
    archive = BUILD / (revision + ".tar.gz")
    if not archive.exists():
        temp = archive.with_suffix(".part")
        run("curl.exe", "-fsSL", "--retry", "3", "-o", temp,
            "https://github.com/{}/archive/{}.tar.gz".format(repo, revision))
        temp.replace(archive)
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True)
    prefix = repo.split("/")[-1] + "-" + revision
    run("tar.exe", "-xzf", archive, "-C", destination, "--strip-components", "1",
        *(prefix + "/" + path for path in paths))


def prepare(version, skip_patch):
    if skip_patch:
        source = ROOT / ("python-" + version)
        if not source.exists():
            source = BUILD / ("python-" + version)
        if not (source / "Include" / "Python.h").is_file():
            raise SystemExit("-skip-patch requires a prepared tree at " + str(source))
        return source

    source = BUILD / ("python-" + version)
    # The 2.3.4 Mac tools include file names that cannot be checked out on NTFS.
    unpack("python/cpython", REVISIONS[version], source,
           ("Include", "Lib", "Modules", "Objects", "Parser", "PC", "PCbuild",
            "Python", "LICENSE", "setup.py"))
    patches = ROOT / ("legacy" if version == "2.3.4" else "patches")
    for patch in sorted(patches.glob("*.patch")):
        run("git", "apply", "--whitespace=nowarn",
            "--directory=" + source.relative_to(ROOT).as_posix(), patch)
    return source


def build_234(source, config, name):
    # Use the upstream core source list, replacing the Windows desktop modules
    # with the BF2 set registered by legacy/config.c.
    project = (source / "PCbuild/pythoncore.dsp").read_text(encoding="latin1")
    core = re.findall(r"^SOURCE=\.\.\\((?:Objects|Parser|Python)\\[^\\\n]+\.c)$",
                      project, re.MULTILINE)
    modules = """
        _codecsmodule _randommodule _sre _weakref arraymodule cPickle cStringIO
        datetimemodule errnomodule gcmodule getbuildinfo itertoolsmodule main
        mathmodule md5c md5module operator shamodule signalmodule socketmodule
        stropmodule structmodule symtablemodule timemodule xxsubtype zipimport zlibmodule
    """.split()
    files = [source / path for path in core]
    files += [source / "PC" / f for f in ("dl_nt.c", "getpathp.c", "import_nt.c")]
    files += [source / "Modules" / (m + ".c") for m in modules]
    files.append(ROOT / "legacy/config.c")
    zlib = BUILD / "zlib"
    files += [zlib / (m + ".c") for m in
              "adler32 crc32 inffast inflate inftrees zutil deflate trees compress".split()]

    obj = BUILD / "2.3.4" / config
    obj.mkdir(parents=True, exist_ok=True)
    flags = (["/MTd", "/Od", "/Z7"] if config == "Debug"
             else ["/MT", "/O2", "/DNDEBUG"])
    run("cl", "/nologo", "/c", "/MP", *flags, "/DWIN32", "/DPy_BUILD_CORE",
        "/D_USE_32BIT_TIME_T", "/DHAVE_INET_PTON", "/DHAVE_SNPRINTF", "/D_CRT_SECURE_NO_WARNINGS",
        "/D_CRT_NONSTDC_NO_DEPRECATE", "/I" + str(source / "Include"),
        "/I" + str(source / "PC"), "/I" + str(source / "Python"),
        "/I" + str(zlib), *files, cwd=obj)
    run("link", "/nologo", "/dll", "/machine:x86", "/incremental:no",
        "/out:" + name + ".dll", "/implib:" + name + ".lib",
        *(["/debug"] if config == "Debug" else []),
        *(file.stem + ".obj" for file in files),
        "user32.lib", "advapi32.lib", "shell32.lib", "ws2_32.lib", cwd=obj)
    return obj


def build_2718(source, config):
    run("msbuild", "PCbuild/pcbuild.proj", "/m", "/nologo", "/v:minimal",
        "/p:Platform=Win32", "/p:Configuration=" + config,
        "/p:PlatformToolset=" + os.environ.get("PlatformToolset", "v143"),
        "/p:WindowsTargetPlatformVersion=" + os.environ["UCRTVersion"],
        "/p:IncludeExternals=false", "/p:IncludeTests=false", cwd=source)
    return source / "PCbuild/win32"


def build(source, version, config):
    name = "dice_py_d" if config == "Debug" else "dice_py"
    print("Building Python", version, config, flush=True)
    if version == "2.3.4":
        binaries = build_234(source, config, name)
    else:
        binaries = build_2718(source, config)

    out = ROOT / "out" / version / config
    out.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source / "LICENSE", out / "LICENSE-Python.txt")
    if version == "2.3.4":
        shutil.copy2(BUILD / "zlib/LICENSE", out / "LICENSE-zlib.txt")
    else:
        # PCbuild shares win32/ between configurations. BF2 searches python/.
        extensions = out / "python"
        extensions.mkdir(exist_ok=True)
        for pyd in binaries.glob("*.pyd"):
            if pyd.stem.endswith("_d") == (config == "Debug"):
                shutil.copy2(pyd, extensions)
    for ext in (".dll", ".lib", ".pdb"):
        if ext != ".pdb" or (binaries / (name + ext)).exists():
            shutil.copy2(binaries / (name + ext), out)
    with zipfile.ZipFile(out / "pylib-2.3.4.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        lib = source / "Lib"
        for f in sorted(lib.rglob("*")):
            if f.is_file() and f.suffix not in (".pyc", ".pyo"):
                archive.write(f, f.relative_to(lib).as_posix())
    print("Built", out, flush=True)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("version", nargs="?", choices=[*REVISIONS, "all"])
    parser.add_argument("config", nargs="?", choices=["Release", "Debug"])
    parser.add_argument("-cfg:debug", dest="debug", action="store_true",
                        help="legacy shorthand for a Debug build")
    parser.add_argument("-skip-patch", action="store_true",
                        help="reuse an already prepared source tree")
    parser.add_argument("--test", action="store_true", help="verify exports and run an embedding test")
    args = parser.parse_args()
    if args.debug:
        if args.config == "Release":
            parser.error("-cfg:debug conflicts with Release")
        args.config = "Debug"
    if args.version == "all" and args.config:
        parser.error("all already includes Release and Debug")

    BUILD.mkdir(exist_ok=True)
    versions = REVISIONS if args.version == "all" else [args.version or "2.7.18"]
    configs = ("Release", "Debug") if args.version == "all" else [args.config or "Release"]
    for version in versions:
        source = prepare(version, args.skip_patch)
        if version == "2.3.4":
            unpack("madler/zlib", ZLIB, BUILD / "zlib")
        for config in configs:
            out = build(source, version, config)
            if args.test:
                run(sys.executable, ROOT / "tests/verify.py", source, version, config)
            if args.version is None:
                # Preserve the original root outputs for the legacy commands.
                for path in out.iterdir():
                    if path.suffix in (".dll", ".lib", ".zip"):
                        shutil.copy2(path, ROOT)


if __name__ == "__main__":
    main()
