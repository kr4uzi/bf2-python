"""Read just the Python runtime and server import table from pinned BF2 1.5 installers."""
from contextlib import contextmanager
import hashlib
from pathlib import Path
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


def extract_windows(installer, root):
    with installer.open("rb") as src:
        for name, (offset, size, digest) in WIN_FILES.items():
            src.seek(offset)
            end = offset + size
            with (root / name).open("wb") as dst:
                # InstallShield stores each raw DEFLATE block after a 16-bit length.
                while src.tell() < end:
                    length = int.from_bytes(src.read(2), "little")
                    if not length or src.tell() + length > end:
                        raise SystemExit("Invalid InstallShield block for " + name)
                    dst.write(zlib.decompress(src.read(length), -15))
            check_hash(root / name, digest)


def extract_linux(installer, root, arch):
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
                if member.name in wanted and member.isfile():
                    path, digest = wanted.pop(member.name)
                    path.write_bytes(files.extractfile(member).read())
                    check_hash(path, digest)
                    if not wanted:
                        return
    raise SystemExit(f"Missing server files: {sorted(wanted)}")


@contextmanager
def original_runtime(source, arch=None):
    """Keep the installation and all extracted files outside the build and artifacts."""
    name, size, digest = LINUX if arch else WINDOWS
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        if source == "download":
            installer = root / name
            subprocess.run(["curl", "-fsS", "--retry", "3", "--max-filesize", str(size),
                            "-o", installer, MIRROR + name], check=True)
        else:
            installer = Path(source)
        if installer.stat().st_size != size:
            raise SystemExit("Unexpected installer size for " + name)
        check_hash(installer, digest)
        if arch:
            extract_linux(installer, root, arch)
        else:
            extract_windows(installer, root)
        print("Verified BF2 1.5 installer and original files for", arch or "Win32", flush=True)
        yield root
