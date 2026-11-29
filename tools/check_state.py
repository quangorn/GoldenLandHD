"""Read-only check of the game install against release/manifest.json.

The manifest holds the untouched install (48 files, size + crc32 taken from
your pristine archive). Every file of the install is classified:

  OK               size and crc32 match the pristine entry
  PATCHED          file is listed in release/allowlist.json "patched" and its
                   sha256 matches the canonical patched build
  MUTABLE          path is "mutable" (the game or our installer rewrites it:
                   GoldenLand.ini, DDrawCompat ini, saves, logs) — informational
  KNOWN_DRIFT      path is "known_drift": a documented divergence we do not
                   treat as an error (its note is printed) — informational
  MISSING_ALLOWED  absent, allowed by "missing_allowed"
  MISSING          absent, not allowed — a problem
  CHANGED          crc32 differs and the file is neither patched/mutable/drift
                   — a problem
  EXTRA_ALLOWED    in the install, not in the manifest, allowed (backups,
                   logs, our update pak) — informational
  EXTRA            in the install, not in the manifest, not allowed — a problem

The checker never writes to the game and never fixes anything: it prints the
problem and the 7z command that restores the file from your pristine archive.

Usage (from the repository root):
  python3 tools/check_state.py               # all files, full report
  python3 tools/check_state.py --quick       # code tier only (exe/dll)
  python3 tools/check_state.py --untouched   # informational classes listed
  python3 tools/check_state.py --verbose     # every classified file
  python3 tools/check_state.py --json        # machine-readable report
"""

import argparse
import fnmatch
import hashlib
import json
import os
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: E402

CHUNK = 1 << 20
CORE_EXT = {".exe", ".dll"}

PROBLEMS = ("MISSING", "CHANGED", "EXTRA")
INFO = ("PATCHED", "MUTABLE", "KNOWN_DRIFT", "MISSING_ALLOWED", "EXTRA_ALLOWED")


def crc32_of(path):
    crc = 0
    with open(path, "rb") as fh:
        while True:
            block = fh.read(CHUNK)
            if not block:
                break
            crc = zlib.crc32(block, crc)
    return "%08x" % (crc & 0xFFFFFFFF)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(CHUNK)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def matches_any(rel, patterns):
    for pat in patterns:
        if fnmatch.fnmatchcase(rel, pat):
            return True
    return False


def load_json(name, default):
    path = Path(paths.release_dir()) / name
    if not path.is_file():
        if default is None:
            raise SystemExit("missing %s (build it: python3 tools/base/make_manifest.py)"
                             % paths.norm(path))
        return default
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_allowlist():
    data = load_json("allowlist.json", {})
    return {
        "patched": data.get("patched") or {},
        "mutable": data.get("mutable") or [],
        "known_drift": data.get("known_drift") or {},
        "missing_allowed": data.get("missing_allowed") or [],
        "extra_allowed": data.get("extra_allowed") or [],
    }


def walk_install(root):
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            abs_path = Path(dirpath) / name
            rel = os.path.relpath(abs_path, root).replace(os.sep, "/")
            try:
                out[rel] = abs_path.stat().st_size
            except OSError:
                continue
    return out


def is_core(rel):
    return os.path.splitext(rel)[1].lower() in CORE_EXT


def classify(rel, entry, root, allow, tier):
    """Return (status, detail) for one manifest entry."""
    if tier == "core" and not is_core(rel):
        return "SKIP", ""
    path = Path(root) / rel
    if not path.is_file():
        if matches_any(rel, allow["missing_allowed"]):
            return "MISSING_ALLOWED", ""
        return "MISSING", "файла нет"
    if rel in allow["patched"]:
        want = allow["patched"][rel].get("sha256")
        actual = sha256_of(path)
        if want and actual == want:
            return "PATCHED", ""
        return "CHANGED", "sha256 %s != эталон %s" % (actual, want)
    if matches_any(rel, allow["mutable"]):
        return "MUTABLE", ""
    if rel in allow["known_drift"]:
        return "KNOWN_DRIFT", allow["known_drift"][rel]
    size = path.stat().st_size
    if size != entry["size"]:
        return "CHANGED", "размер %d != %d" % (size, entry["size"])
    actual = crc32_of(path)
    if actual == entry["crc32"]:
        return "OK", ""
    return "CHANGED", "crc32 %s != %s" % (actual, entry["crc32"])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--quick", action="store_true", help="code tier only (exe/dll)")
    ap.add_argument("--untouched", action="store_true",
                    help="full check, informational classes listed")
    ap.add_argument("--verbose", action="store_true", help="print every classified file")
    ap.add_argument("--json", action="store_true", help="machine-readable report")
    args = ap.parse_args(argv)

    manifest = load_json("manifest.json", None)
    allow = load_allowlist()
    root = paths.install_dir()
    if not Path(root).is_dir():
        raise SystemExit("install_dir does not exist: %s" % root)
    tier = "core" if args.quick else "all"

    counts = {}
    problems = {"MISSING": [], "CHANGED": [], "EXTRA": []}
    info = {k: [] for k in INFO}
    info["OK"] = []

    for rel in sorted(manifest["files"]):
        status, detail = classify(rel, manifest["files"][rel], root, allow, tier)
        counts[status] = counts.get(status, 0) + 1
        if status in problems:
            problems[status].append((rel, detail))
        elif status in info:
            info[status].append((rel, detail))

    install = walk_install(root)
    for rel in sorted(install):
        if rel in manifest["files"]:
            continue
        if matches_any(rel, allow["extra_allowed"]):
            status = "EXTRA_ALLOWED"
            info[status].append((rel, ""))
        else:
            status = "EXTRA"
            problems[status].append((rel, "нет в манифесте"))
        counts[status] = counts.get(status, 0) + 1

    failed = [k for k in PROBLEMS if problems[k]]
    if args.json:
        report = {
            "install": root,
            "manifest_files": manifest["files_count"],
            "tier": tier,
            "counts": counts,
            "problems": {k: [r for r, _ in v] for k, v in problems.items() if v},
        }
        print(json.dumps(report, ensure_ascii=False, indent=1))
        return 1 if failed else 0

    print("Златогорье 2: проверка установки")
    print("  install : %s" % root)
    print("  манифест: %d файлов, %d байт" % (manifest["files_count"], manifest["total_size"]))
    print("  ярус    : %s" % tier)
    print()
    for key in ("OK", "PATCHED", "MUTABLE", "KNOWN_DRIFT", "MISSING_ALLOWED",
                "EXTRA_ALLOWED", "SKIP", "MISSING", "CHANGED", "EXTRA"):
        if counts.get(key):
            print("  %-15s %d" % (key, counts[key]))

    if args.verbose or args.untouched:
        print()
        for key in INFO:
            for rel, detail in info.get(key, []):
                print("  %-15s %s%s" % (key, rel, (" — " + detail) if detail else ""))
    elif info["KNOWN_DRIFT"]:
        print()
        for rel, detail in info["KNOWN_DRIFT"]:
            print("  KNOWN_DRIFT     %s — %s" % (rel, detail))

    if not failed:
        print("\nOK: расхождений нет")
        return 0

    print("\nПРОБЛЕМЫ:")
    for key in PROBLEMS:
        for rel, detail in problems[key][:40]:
            print("  %-8s %s%s" % (key, rel, (" (%s)" % detail) if detail else ""))
        if len(problems[key]) > 40:
            print("  ... и ещё %d" % (len(problems[key]) - 40))

    archive = paths.pristine_archive()
    print("\nВосстановление из вашего архива (пример для первого файла):")
    first = None
    for key in ("MISSING", "CHANGED"):
        if problems[key]:
            first = problems[key][0][0]
            break
    if first:
        print('  7z x "%s" "1GL/%s" -o"%s" -y' % (paths.win_path(archive), first, root))
    print("Если EXTRA — это файл нашего патча, добавьте его в release/allowlist.json"
          " (extra_allowed); если это задокументированное расхождение — в known_drift.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
