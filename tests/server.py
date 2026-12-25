"""Start the BF2 1.5 dedicated server with retail and bundled Release runtimes."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

from originals import STDLIB, original_runtime

TESTS = Path(__file__).resolve().parent
CONFIG = """sv.serverName "BF2 Python CI"
sv.internet 0
sv.serverIP "127.0.0.1"
sv.interfaceIP "127.0.0.1"
sv.punkBuster 0
sv.allowNATNegotiation 0
sv.voipEnabled 0
sv.maxPlayers 16
sv.numPlayersNeededToStart 2
sv.useGlobalRank 0
sv.useGlobalUnlocks 0
sv.autoRecord 0
sv.adminScript "ci_probe"
"""
MAP = "mapList.append strike_at_karkand gpm_cq 16\n"
EXPECTED = "playing strike_at_karkand gpm_cq points=4 tickets=100,110"


def install(package, work, arch):
    library = f"bin/{arch}/libdice_py.so" if arch else "dice_py.dll"
    with zipfile.ZipFile(package) as bundle:
        bundle.extract(library, work)
        bundle.extract(STDLIB, work)
        if not arch:
            for name in bundle.namelist():
                if name.startswith("python/") and name.endswith(".pyd") and not name.endswith("_d.pyd"):
                    bundle.extract(name, work)


def run_server(original, arch, version, package=None):
    label = package.name if package else "original BF2 1.5"
    print(f"Starting {arch or 'Win32'} server with {label}", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copytree(original, work, dirs_exist_ok=True)
        if package:
            install(package, work, arch)
        (work / "admin").mkdir()
        shutil.copy2(TESTS / "server_probe.py", work / "admin/ci_probe.py")
        (work / "ci.con").write_text(CONFIG, encoding="ascii")
        (work / "ci-maps.con").write_text(MAP, encoding="ascii")
        report = work / "probe.txt"

        env = os.environ.copy()
        exe = work / "bin" / arch / "bf2" if arch else work / "bf2_w32ded.exe"
        command = [exe, "+config", "ci.con", "+mapList", "ci-maps.con"]
        if arch:
            env.update(LD_LIBRARY_PATH=str(exe.parent), HOME=str(work), TERM="xterm")
            command.extend(["+noStatusMonitor", "1"])
        try:
            subprocess.run(command, cwd=work, env=env, check=True, timeout=90)
        finally:
            lines = report.read_text(errors="replace").splitlines() if report.exists() else []
            print("\n".join(lines) or "The BF2 admin script did not start.", flush=True)

        platform = "win32" if not arch else ("unknown" if version == "2.3.4" else "linux2")
        if f"Python {version} {platform}" not in lines or EXPECTED not in lines:
            raise SystemExit(f"{label} failed to initialize the expected map and runtime")
        print(f"{label} loaded Strike at Karkand and exited cleanly", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arch", choices=("ia-32", "amd-64"))
    parser.add_argument("--version", choices=("2.3.4", "2.7.18"))
    parser.add_argument("--out", type=Path, default=TESTS.parent / "out")
    args = parser.parse_args()
    if bool(args.arch) != (os.name == "posix"):
        parser.error("Specify --arch on Linux only")
    versions = [args.version] if args.version else ["2.3.4", "2.7.18"]
    prefix = f"linux-{args.arch}" if args.arch else "bf2-python"
    source = os.environ.get("BF2_SERVER_INSTALLER", "download")
    with original_runtime(source, args.arch, server=True) as original:
        if "2.3.4" in versions:
            run_server(original, args.arch, "2.3.4")
        for version in versions:
            run_server(original, args.arch, version, args.out / f"{prefix}-{version}.zip")


if __name__ == "__main__":
    main()
