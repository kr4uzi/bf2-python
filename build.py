"""Build BF2's embedded Python runtimes on Windows or Linux."""
import argparse
import filecmp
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
CONFIGS = ("Release", "Debug")


def setup_msvc():
    """Import the x86 developer environment into this Python process."""
    if os.name != "nt":
        raise SystemExit("Building the Win32 runtimes requires Windows.")
    if os.environ.get("VSCMD_ARG_TGT_ARCH") == "x86":
        return

    vswhere = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
    if not vswhere.is_file():
        raise SystemExit("Install Visual Studio 2022 with the x86 C++ build tools and Windows SDK.")
    install = subprocess.check_output(
        [vswhere, "-latest", "-products", "*", "-requires",
         "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath", "-utf8"],
        encoding="utf-8-sig",
    ).strip()
    if not install:
        raise SystemExit("Visual Studio with the x86 C++ build tools was not found.")

    # VsDevCmd sets PATH, INCLUDE, LIB and the SDK version in its own shell.
    devcmd = Path(install) / "Common7/Tools/VsDevCmd.bat"
    environment = subprocess.check_output(
        f'cmd.exe /d /u /c call "{devcmd}" -arch=x86 -host_arch=x64 >nul && set',
        encoding="utf-16-le",
    )
    for line in environment.splitlines():
        key, separator, value = line.partition("=")
        if key and separator:
            os.environ[key] = value
    if os.environ.get("VSCMD_ARG_TGT_ARCH") != "x86":
        raise SystemExit("Failed to initialize the x86 Visual Studio environment.")


def run(*args, cwd=ROOT):
    subprocess.run(args, cwd=cwd, check=True)


def unpack(repo, revision, destination, paths=()):
    """Cache the pinned download, and always patch a clean source tree."""
    archive = BUILD / (revision + ".tar.gz")
    if not archive.exists():
        temp = archive.with_suffix(".part")
        run("curl", "-fsSL", "--retry", "3", "-o", temp,
            "https://github.com/{}/archive/{}.tar.gz".format(repo, revision))
        temp.replace(archive)
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True)
    prefix = repo.split("/")[-1] + "-" + revision
    run("tar", "-xzf", archive, "-C", destination, "--strip-components", "1",
        *(prefix + "/" + path for path in paths))


def prepare(version, skip_patch, arch):
    if arch:
        source = BUILD / arch / ("python-" + version)
        if skip_patch:
            if not (source / "Include/Python.h").is_file():
                raise SystemExit("--skip-patch requires a prepared tree at " + str(source))
            return source
        unpack("python/cpython", REVISIONS[version], source)
        directory = source.relative_to(ROOT).as_posix()
        run("git", "apply", "--directory=" + directory, ROOT / "linux" / (version + ".patch"))
        if version == "2.7.18":
            # Both platforms ship one shared standard library.
            for patch in sorted((ROOT / "patches").glob("*.patch")):
                run("git", "apply", "--whitespace=nowarn", "--directory=" + directory,
                    "--include=" + directory + "/Lib/*", patch)
        return source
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
    if not core:
        raise SystemExit("No CPython core sources found in PCbuild/pythoncore.dsp")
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


def build_linux(source, version, config, arch):
    """Use CPython's own configure checks and make rules for each target ABI."""
    tree = BUILD / arch / version / config
    if tree.exists():
        shutil.rmtree(tree)
    shutil.copytree(source, tree, symlinks=True)
    linux = ROOT / "linux"
    modules = tree / "Modules"
    shutil.copy2(linux / "getpath.c", modules / "getpath.c")
    if version == "2.3.4":
        shutil.copy2(ROOT / "legacy/config.c", modules / "config.c.in")
        (modules / "Setup.dist").write_text("")
    (modules / "Setup.local").write_text(
        (linux / "Setup.common").read_text() + (linux / ("Setup." + version)).read_text())

    flag = "-m32" if arch == "ia-32" else "-m64"
    debug = config == "Debug"
    options = ["--with-pydebug"] if debug else []
    cc = "gcc " + flag + " -std=gnu89"
    run("env", "CC=" + cc, "MACHDEP=linux2", "sh", "configure", "--quiet",
        "--enable-unicode=ucs2", "--with-threads", *options, cwd=tree)
    flags = "-fPIC -fno-strict-aliasing -fwrapv -fcommon "
    flags += "-O0 -g" if debug else "-O2 -DNDEBUG"
    static = "libpython" + version.rsplit(".", 1)[0] + ".a"
    # DICE exported the grammar printer and Unicode tables without registering
    # unicodedata as a built-in. The retail library omits Py_FrozenMain.
    extra = ["Parser/printgrammar.o", "Modules/unicodedata.o"] if version == "2.3.4" else []
    run("make", "-s", "-j4", "CFLAGS=" + flags, static, *extra, cwd=tree)
    if version == "2.3.4":
        run("ar", "d", static, "frozenmain.o", cwd=tree)

    name = "libdice_py_d.so" if debug else "libdice_py.so"
    link = []
    if version == "2.7.18" and arch == "amd-64":
        # Keep CPython's _64 entry point and also provide BF2's original name.
        init = "Py_InitModule4TraceRefs" if debug else "Py_InitModule4"
        link.append(f"-Wl,--defsym,{init}={init}_64")
    run("gcc", flag, "-shared", "-Wl,-z,defs,-soname," + name, *link, "-o", name,
        "-Wl,--whole-archive", static, "-Wl,--no-whole-archive", *extra,
        "-lz", "-lm", "-lutil", "-ldl", "-lpthread", cwd=tree)
    return tree / name


def package(source, version, config, files):
    out = ROOT / "out" / version / config
    out.mkdir(parents=True, exist_ok=True)
    files["LICENSE-Python.txt"] = source / "LICENSE"
    for relative, path in files.items():
        (out / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, out / relative)

    stdlib = out / "pylib-2.3.4.zip"
    with zipfile.ZipFile(stdlib, "w", zipfile.ZIP_DEFLATED) as archive:
        lib = source / "Lib"
        for f in sorted(lib.rglob("*")):
            if f.is_file() and f.suffix not in (".pyc", ".pyo"):
                archive.write(f, f.relative_to(lib).as_posix())
    print("Built", out, flush=True)
    return [out / relative for relative in files] + [stdlib]


def bundle(version, outputs, arch):
    """Combine only files from this build, sharing identical libraries and licenses."""
    members = {}
    for config, paths in outputs.items():
        for path in paths:
            relative = path.relative_to(ROOT / "out" / version / config).as_posix()
            if relative in members and not filecmp.cmp(members[relative], path, shallow=False):
                raise SystemExit(f"Conflicting {relative} in the {version} builds")
            members[relative] = path

    prefix = f"linux-{arch}" if arch else "bf2-python"
    destination = ROOT / "out" / f"{prefix}-{version}.zip"
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
        for relative, path in sorted(members.items()):
            archive.write(path, relative)
    print("Bundled", destination, flush=True)
    return destination


def build(source, version, config, arch):
    print("Building", arch or "Win32", "Python", version, config, flush=True)
    if arch:
        library = build_linux(source, version, config, arch)
        return package(source, version, config, {f"bin/{arch}/{library.name}": library})

    files = {}
    name = "dice_py_d" if config == "Debug" else "dice_py"
    if version == "2.3.4":
        binaries = build_234(source, config, name)
        files["LICENSE-zlib.txt"] = BUILD / "zlib/LICENSE"
    else:
        binaries = build_2718(source, config)
        # PCbuild shares win32/ between configurations. BF2 searches python/.
        for pyd in binaries.glob("*.pyd"):
            if pyd.stem.endswith("_d") == (config == "Debug"):
                files["python/" + pyd.name] = pyd
    for ext in (".dll", ".lib", ".pdb"):
        if ext != ".pdb" or (binaries / (name + ext)).exists():
            files[name + ext] = binaries / (name + ext)
    return package(source, version, config, files)


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("targets", nargs="*", metavar="TARGET",
                        help="all, or a version and configuration (e.g. 2.3.4 Debug)")
    parser.add_argument("--version", choices=REVISIONS, help="Python version (default 2.7.18)")
    parser.add_argument("--arch", choices=("ia-32", "amd-64"), help="Linux server architecture")
    parser.add_argument("--config", type=str.title, choices=CONFIGS, help="build configuration (default Release)")
    parser.add_argument("--skip-patch", "-skip-patch", action="store_true",
                        help="reuse an already prepared source tree")
    parser.add_argument("--test", action="store_true", help="verify exports and run an embedding test")
    parser.add_argument("--bundle", action="store_true", help="package Release and Debug in one ZIP per version")

    # Accept the old switches as aliases for positional targets.
    aliases = {"-version:" + v: v for v in REVISIONS}
    aliases.update({"-cfg:" + c.lower(): c for c in CONFIGS})
    args = parser.parse_intermixed_args([aliases.get(arg.lower(), arg) for arg in argv])
    args.all = False
    for target in args.targets:
        if target.lower() == "all" and not args.all:
            args.all = True
        elif target in REVISIONS and not args.version:
            args.version = target
        elif target.title() in CONFIGS and not args.config:
            args.config = target.title()
        else:
            parser.error("invalid or duplicate target: " + target)
    if args.all and (args.version or args.config):
        parser.error("all already includes both versions and configurations")
    if args.bundle and args.config:
        parser.error("--bundle includes both Release and Debug")
    return args


def main():
    args = parse_args(sys.argv[1:])
    if sys.platform.startswith("linux"):
        args.arch = args.arch or ("amd-64" if sys.maxsize > 2**32 else "ia-32")
    elif args.arch:
        raise SystemExit("--arch is supported on Linux only")
    else:
        setup_msvc()
    BUILD.mkdir(exist_ok=True)
    versions = REVISIONS if args.all else [args.version or "2.7.18"]
    configs = CONFIGS if args.all or args.bundle else [args.config or "Release"]
    for version in versions:
        source = prepare(version, args.skip_patch, args.arch)
        if not args.arch and version == "2.3.4":
            unpack("madler/zlib", ZLIB, BUILD / "zlib")
        outputs = {config: build(source, version, config, args.arch) for config in configs}
        archive = bundle(version, outputs, args.arch) if args.bundle else None
        for config, files in outputs.items():
            if args.test and args.arch:
                run(sys.executable, ROOT / "tests/verify_linux.py", args.arch, version,
                    config, archive or ROOT / "out" / version / config)
            elif args.test:
                run(sys.executable, ROOT / "tests/verify.py", source, version, config,
                    *([archive] if archive else []))
            if not args.arch and not args.all and not args.bundle and args.version is None:
                # Preserve the original root outputs for the legacy commands.
                for path in files:
                    if path.suffix in (".dll", ".lib", ".zip"):
                        shutil.copy2(path, ROOT)
    if args.arch and args.all and args.test:
        run(sys.executable, ROOT / "tests/verify_linux.py", args.arch)


if __name__ == "__main__":
    main()
