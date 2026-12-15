"""Read the BF2 1.5.3153.0 Linux ABI from a local installation without running it."""
import hashlib
from pathlib import Path
import subprocess
import sys

# kr4uzi/OpenBF2, matching branch, targets/inventory.csv
PINS = {
    "ia-32": ("375142257fd35ccef948701755ec133015251664eb8bdf8b5c1ef0b95379d675",
              "5ada3455f6e2a4db163234cec9beb04f2c52e5991b78ab4abd6b5c84551b8129"),
    "amd-64": ("b60c1d055437daaad51603f2ffa7cacab71c6502cdd9c8011887e64ed19e1719",
               "275b6fd2096fa619ffd662227846f48f1acab6cb7f3c7d86e9900a07f6272454"),
}


def output(*args):
    return subprocess.check_output(args, text=True, errors="replace").splitlines()


def symbols(path):
    result = {}
    for row in output("readelf", "-W", "--dyn-syms", path):
        cols = row.split()
        if len(cols) >= 8 and cols[7].startswith(("Py", "_Py")):
            result[cols[7]] = (cols[3], int(cols[2]), cols[6])
    return result


def builtin_names(path):
    data = path.read_bytes()
    width = 4 if data[4] == 1 else 8
    segments = []
    for row in output("readelf", "-lW", path):
        fields = row.split()
        if fields[:1] == ["LOAD"]:
            segments.append(tuple(int(fields[i], 16) for i in (1, 2, 4)))

    def offset(address):
        for start, base, size in segments:
            if base <= address < base + size:
                return start + address - base
        raise ValueError(hex(address))

    table = next(l for l in output("nm", "-S", path) if l.endswith(" _PyImport_Inittab"))
    address, size = (int(word, 16) for word in table.split()[:2])
    names = []
    for pos in range(offset(address), offset(address) + size, 2 * width):
        ptr = int.from_bytes(data[pos:pos + width], "little")
        if not ptr:
            break
        names.append(data[offset(ptr):].split(b"\0", 1)[0].decode("ascii"))
    return names


def inspect(directory):
    host, library = directory / "bf2", directory / "libdice_py.so"
    for path, digest in zip((host, library), PINS[directory.name]):
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise SystemExit("Unexpected file: " + str(path))
    if not any("[libdice_py.so]" in line for line in output("readelf", "-dW", host)):
        raise SystemExit("Missing libdice_py.so dependency")
    print(directory, "reference")
    exports = symbols(library)
    required = {k: v for k, v in symbols(host).items() if k in exports}
    print("imports", " ".join(sorted(required)))
    print("data", {k: v[1] for k,v in required.items() if v[0] == "OBJECT"})
    print("types", {k: exports[k][1] for k in ("PyInt_Type", "PyString_Type", "_Py_NoneStruct") if k in exports})
    print("symbols", len(exports), hashlib.sha256("\n".join(sorted(exports)).encode()).hexdigest())
    print("builtins", builtin_names(library))
    if directory.name == "ia-32":
        for i in range(0, len(exports), 30):
            print("ABI", " ".join(sorted(exports)[i:i+30]))
    print("init", " ".join(l.split()[-1] for l in output("nm", "-D", library)
                           if l.split() and l.split()[-1].startswith(("init", "Py_InitModule", "PyUnicodeUCS")) and
                           (not l.split()[-1].startswith("PyUnicodeUCS") or l.endswith("FromUnicode"))))
    print("paths", [l for l in output("strings", library) if "pylib-" in l or l in ("linux2", "<prefix>", "<exec prefix>", "<full path>")])
    print("table", [l for l in output("nm", "-S", library) if "Inittab" in l])
    print("dependencies", [l for l in output("readelf", "-dW", library) if "NEEDED" in l or "SONAME" in l])


if __name__ == "__main__":
    for arch in PINS:
        inspect(Path(sys.argv[1]) / "bin" / arch)
