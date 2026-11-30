"""2x Lanczos upscale of every .csx in data/*.pak, driven by tools/csx/csx2x.

Why a C helper: the full set is 19 704 sprites / 6.3 Gpx (25 Gpx at 2x).
Pure Python does ~10 s per 1024x768 sprite; csx2x does the whole engineres.pak
in under a second on 24 cores.

Pipeline per pak:  read index -> dump .csx to a temp dir -> csx2x -> rebuild pak
                   (non-.csx entries copied through untouched)

Usage (from the repository root):
  python3 tools/csx/upscale_all.py <out_dir> [--paks NAME ...] [--match TEXT]
"""

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pak"))
import pak  # noqa: E402

CSX2X = Path("D:/tmp/cygwin/opencode/gl_cache/csx2x.exe")


def find_csx2x():
    if CSX2X.exists():
        return CSX2X
    here = Path(__file__).resolve().parent / "csx2x.exe"
    if here.exists():
        return here
    raise SystemExit("csx2x.exe not built; run: gcc -O3 -march=native "
                     "-fopenmp -o tools/csx/csx2x.exe tools/csx/csx2x.c -lm")


def upscale_pak(src, dst, workdir, match=None, keep=False):
    blob, entries = pak.read_index(src)
    in_dir = workdir / "in"
    out_dir = workdir / "out"
    for d in (in_dir, out_dir):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)

    todo = []
    for entry in entries:
        if not entry.name.lower().endswith(".csx"):
            continue
        if match and match.lower() not in entry.name.lower():
            continue
        (in_dir / Path(entry.name.replace("\\", "/")).name).write_bytes(
            pak.read_entry(blob, entry))
        todo.append(entry.name)
    if not todo:
        shutil.rmtree(workdir, ignore_errors=True)
        return 0, 0

    exe = find_csx2x()
    proc = subprocess.run([str(exe), str(in_dir), str(out_dir)],
                          capture_output=True, text=True)
    made = {p.name: p for p in out_dir.glob("*.csx")}

    files = []
    done = failed = 0
    for entry in entries:
        data = pak.read_entry(blob, entry)
        if entry.name in todo:
            out = made.get(Path(entry.name.replace("\\", "/")).name)
            if out is None:
                failed += 1
            else:
                data = out.read_bytes()
                done += 1
        files.append((entry.name, data))

    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(pak.build(files))
    if not keep:
        shutil.rmtree(workdir, ignore_errors=True)
    if proc.returncode != 0:
        print("  csx2x said: %s" % proc.stdout.strip())
    return done, failed


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out_dir")
    ap.add_argument("--paks", nargs="*", default=None)
    ap.add_argument("--match", default=None)
    args = ap.parse_args(argv)

    base = Path("D:/Games/Golden Land/1GL/data")
    out_dir = Path(args.out_dir)
    work = Path("D:/tmp/cygwin/opencode/gl_cache/upscale_work")
    names = args.paks or ["engineres.pak", "items.pak", "magic.pak",
                          "wear.pak", "persons.pak", "levels.pak"]
    total_done = total_failed = 0
    for name in names:
        src = base / name
        if not src.exists():
            print("%-18s MISSING" % name)
            continue
        t0 = time.time()
        dst = out_dir / name
        done, failed = upscale_pak(src, dst, work / name.replace(".", "_"),
                                   args.match)
        total_done += done
        total_failed += failed
        print("%-18s %5d sprites, %d failed, %6.1fs -> %s"
              % (name, done, failed, time.time() - t0, dst))
    print("TOTAL %d sprites, %d failed" % (total_done, total_failed))
    return 1 if total_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())