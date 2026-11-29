"""Build release/manifest.json from the pristine archive (read-only).

The manifest is the reference the checker compares the install against: one
entry per file of the untouched game, `size` + `crc32`. CRC32 comes straight
from the archive index (`7z l -slt`), so nothing is extracted and the 1.1 GB
archive is read once.

The manifest is an authored file (no game data), it is committed. Personal
paths never get into it: only the archive file name is recorded.

Usage (from the repository root):
  python3 tools/base/make_manifest.py            # write release/manifest.json
  python3 tools/base/make_manifest.py --print    # print, do not write
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402

# Entries of the archive are rooted at the install root; drop this prefix.
ARCHIVE_ROOT = "1GL/"

SCHEMA = 1
TITLE = "Golden Land (Златогорье 2) — pristine install"
VERSION = "1GL / ReBuild by Foxx 17.01.26"


def list_archive(archive):
    """Parse `7z l -slt` into [(rel_path, size, crc32_hex)]."""
    proc = subprocess.run(["7z", "l", "-slt", paths.win_path(archive)],
                          capture_output=True)
    if proc.returncode != 0:
        raise SystemExit("7z failed on %s:\n%s"
                         % (paths.norm(archive), proc.stderr.decode("utf-8", "replace")))
    text = proc.stdout.decode("utf-8", "replace")
    entries = []
    cur = {}
    for line in text.splitlines() + [""]:
        if not line.strip():
            if cur.get("Path") and cur.get("Size") is not None and cur.get("CRC"):
                entries.append((cur["Path"], int(cur["Size"]), cur["CRC"].lower()))
            cur = {}
            continue
        if " = " in line:
            key, _, val = line.partition(" = ")
            cur[key.strip()] = val.strip()
    return entries


def build(archive):
    files = {}
    total = 0
    for path, size, crc in list_archive(archive):
        rel = paths.norm(path)
        if rel.startswith(ARCHIVE_ROOT):
            rel = rel[len(ARCHIVE_ROOT):]
        if not rel or rel.endswith("/"):
            continue
        files[rel] = {"size": size, "crc32": crc}
        total += size
    return {
        "schema": SCHEMA,
        "title": TITLE,
        "version": VERSION,
        "source": Path(paths.norm(archive)).name,
        "files_count": len(files),
        "total_size": total,
        "files": dict(sorted(files.items())),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--print", dest="print_only", action="store_true",
                    help="print the manifest instead of writing it")
    args = ap.parse_args(argv)

    manifest = build(paths.pristine_archive())
    text = json.dumps(manifest, ensure_ascii=False, indent=1) + "\n"
    if args.print_only:
        print(text, end="")
        return 0
    out = Path(paths.release_dir()) / "manifest.json"
    out.write_text(text, encoding="utf-8")
    print("manifest: %s" % paths.norm(out))
    print("  files: %d, bytes: %d, source: %s"
          % (manifest["files_count"], manifest["total_size"], manifest["source"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
