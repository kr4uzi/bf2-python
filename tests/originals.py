"""Read selected files from pinned BF2 1.5 installers without executing them."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tarfile
import tempfile
import zlib

MIRROR = "https://ftp.bf-games.net/server-files/bf2/"
WINDOWS = ("Battlefield-2-Server-Unranked-v1.50.exe", 326055831,
           "69281018c17ab232b8ff71d27cefeed7e2c1fa9cc6c08401d49f913dc1e014f1")
# Matches kr4uzi/OpenBF2 on the matching branch, recon/originals_linux.py.
LINUX = ("bf2-linuxded-1.5.3153.0-installer.tgz", 330688322,
         "4d849218c1725e7bd6a7e7f164e27b036248f8ded2e30340dd0722c1dfffbab6")
STDLIB = "pylib-2.3.4.zip"
STDLIB_SHA256 = "53ef37a9e9a29c3c7dbc48dbe9f5c5e8dc4dded4fbc84f6cc1c6914a3996cf33"

# Absolute data2.cab offsets and compressed lengths from this installer's data1.hdr.
WIN_FILES = {
    "MSVCR71.dll": (229896921, 183987, "8094af5ee310714caebccaeee7769ffb08048503ba478b879edfef5f1a24fefe"),
    "bf2_w32ded.exe": (230115828, 1753505, "6707351b6ecb35198725c69f76dff30edb2c0783745a664b349605e197f7edae"),
    "dice_py.dll": (232289187, 631327, "a7febf8b95f31715590a9ccbbccf13cf8d80c402184155cde0d4f5d01f14341e"),
    STDLIB: (233485924, 2798453, STDLIB_SHA256),
    "zlib122.dll": (236290592, 52489, "c7d224c2cfe8d38582c1b21a6ebb6033b2ec66cab01e8fbf016ae73ff0fe3e99"),
}


def check_hash(path, expected):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise SystemExit(f"Unexpected SHA-256 for {path.name}: {digest.hexdigest()}")


def windows_server_files(src):
    """Look up the native dependencies and one stock map in this InstallShield build."""
    src.seek(767382)  # Embedded data1.hdr
    header = src.read(54780)
    table = 0x2bfb

    def string_at(index):
        offset, = struct.unpack_from("<I", header, index)
        return header[table + offset:].split(b"\0", 1)[0].decode("ascii")

    # File IDs are relative to InstallShield component roots. Exclude the
    # launcher, PunkBuster, remote console, expansion and other maps.
    groups = {
        "": (30, 210, 213, 218, 221, 223),
        "mods/bf2/levels": (87, 88, 115),  # Strike at Karkand
        "mods/bf2/ai": range(128, 137),
        "mods/bf2/python": range(137, 142),
        "mods/bf2/settings": (145, 149),
        "python": range(198, 210),
        "mods/bf2": range(326, 340),
    }
    for prefix, indices in groups.items():
        for index in indices:
            record = 11825 + 87 * index
            size, offset = struct.unpack_from("<QQ", header, record + 8)
            directory, = struct.unpack_from("<H", header, record + 60)
            folder = string_at(table + 4 * directory).replace("\\", "/")
            path = Path(prefix) / folder / string_at(record + 56)
            yield path, 822206 + offset, size  # data2.cab


def inflate_file(src, path, offset, size):
    src.seek(offset)
    end = offset + size
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as dst:
        # InstallShield stores each raw DEFLATE block after a 16-bit length.
        while src.tell() < end:
            length = int.from_bytes(src.read(2), "little")
            if not length or src.tell() + length > end:
                raise SystemExit("Invalid InstallShield block for " + path.name)
            dst.write(zlib.decompress(src.read(length), -15))


def extract_windows(installer, root, server=False):
    with installer.open("rb") as src:
        for name, (offset, size, digest) in WIN_FILES.items():
            inflate_file(src, root / name, offset, size)
            check_hash(root / name, digest)
        if server:
            for path, offset, size in windows_server_files(src):
                inflate_file(src, root / path, offset, size)


def linux_server_file(name, arch):
    if name == f"./bin/{arch}/libaidll.so" or name.startswith("./python/bf2/"):
        return True
    if name.startswith("./mods/bf2/levels/"):
        return name.startswith("./mods/bf2/levels/strike_at_karkand/")
    return name.startswith("./mods/bf2/")


def extract_linux(installer, root, arch, server=False):
    from linux_reference import PINS

    directory = root / "bin" / arch
    directory.mkdir(parents=True)
    wanted = {f"./bin/{arch}/bf2": (directory / "bf2", PINS[arch][0]),
              f"./bin/{arch}/libdice_py.so": (directory / "libdice_py.so", PINS[arch][1]),
              "./" + STDLIB: (root / STDLIB, STDLIB_SHA256)}
    with tarfile.open(installer, "r|gz") as outer:
        script = outer.extractfile(outer.next())
        script.read(8893)  # Skip the Makeself shell header without running it.
        with tarfile.open(fileobj=script, mode="r|gz") as files:
            for member in files:
                if not member.isfile():
                    continue
                if member.name in wanted:
                    path, digest = wanted.pop(member.name)
                    path.write_bytes(files.extractfile(member).read())
                    check_hash(path, digest)
                    if not wanted and not server:
                        return
                elif server and linux_server_file(member.name, arch):
                    dest = root / member.name
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with dest.open("wb") as dst:
                        shutil.copyfileobj(files.extractfile(member), dst)
    if wanted:
        raise SystemExit(f"Missing server files: {sorted(wanted)}")
    (directory / "bf2").chmod(0o700)


@contextmanager
def original_runtime(source, arch=None, *, server=False):
    """Keep the installation and all extracted files outside the build and artifacts."""
    name, size, digest = LINUX if arch else WINDOWS
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "bf2"
        root.mkdir()
        if source == "download":
            # The build and server tests share the download only within this runner job.
            folder = Path(os.environ["RUNNER_TEMP"]) if os.getenv("GITHUB_ACTIONS") else Path(tmp)
            installer = folder / name
            if not installer.exists():
                subprocess.run(["curl", "-fsS", "--retry", "3", "--max-filesize", str(size),
                                "-o", installer, MIRROR + name], check=True)
        else:
            installer = Path(source)
        if installer.stat().st_size != size:
            raise SystemExit("Unexpected installer size for " + name)
        check_hash(installer, digest)
        if arch:
            extract_linux(installer, root, arch, server)
        else:
            extract_windows(installer, root, server)
        print("Verified BF2 1.5 installer and original files for", arch or "Win32", flush=True)
        yield root
