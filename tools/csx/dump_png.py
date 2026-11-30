"""Dump .csx images of a .pak to PNG, one folder per level where it applies.

For levels.pak the layout becomes:

  <out>/<level>/layer.jpg          original background (copied as-is)
  <out>/<level>/minimap.png        bitmaps/minimap.csx
  <out>/<level>/masks/mask_N.png   bitmaps/masks/mask_N.csx
  <out>/<level>/masks_alt/...      bitmaps/masks/alt/mask_N.csx
  <out>/<level>/animated/anim_N.png
  <out>/<level>/static/static_N.png
  <out>/<level>/triggers/trigger_N.png

For any other pak the pak path is mirrored under <out>.

Usage (from the repository root):
  python3 tools/csx/dump_png.py <pak> <out_dir> [--match TEXT] [--limit N]
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pak"))

import csx    # noqa: E402
import pak    # noqa: E402

LEVEL_GROUPS = {
    "bitmaps\\masks": "masks",
    "bitmaps\\masks\\alt": "masks_alt",
    "bitmaps\\animated": "animated",
    "bitmaps\\static": "static",
    "bitmaps\\triggers": "triggers",
}


def target_for(name, out_dir):
    """Map a pak entry name to an output path."""
    parts = name.replace("/", "\\").split("\\")
    low = [p.lower() for p in parts]
    if len(parts) >= 5 and low[0] == "levels" and low[1] == "pack":
        level = parts[2]
        sub = "\\".join(parts[3:-1]).lower()
        base = parts[-1].rsplit(".", 1)[0]
        if sub == "bitmaps":
            return out_dir / level / (base + ".png") if base.lower() != "layer" else None
        folder = LEVEL_GROUPS.get(sub)
        if folder:
            return out_dir / level / folder / (base + ".png")
        return None
    return out_dir / Path(*parts)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pak")
    ap.add_argument("out_dir")
    ap.add_argument("--match", default=None)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--copies", action="store_true",
                    help="also copy layer.jpg / non-csx bitmaps")
    args = ap.parse_args(argv)

    out_dir = Path(args.out_dir)
    blob, entries = pak.read_index(args.pak)
    needle = args.match.lower() if args.match else None
    done = skipped = failed = 0
    t0 = time.time()
    for entry in entries:
        low = entry.name.lower()
        if needle and needle not in low:
            continue
        if low.endswith(".jpg"):
            if not args.copies:
                continue
            dst = target_for(entry.name, out_dir)
            if dst is None and "\\bitmaps\\layer.jpg" in low:
                level = entry.name.replace("/", "\\").split("\\")[2]
                dst = out_dir / level / "layer.jpg"
            if dst is None:
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(pak.read_entry(blob, entry))
            done += 1
            continue
        if not low.endswith(".csx"):
            continue
        dst = target_for(entry.name, out_dir)
        if dst is None:
            skipped += 1
            continue
        try:
            data = pak.read_entry(blob, entry)
            image = csx.parse(data)
            dst.parent.mkdir(parents=True, exist_ok=True)
            csx.write_png(dst, image.width, image.height, csx.rgba_rows(image))
            done += 1
        except (csx.CsxError, OSError) as exc:
            failed += 1
            print("skip %s: %s" % (entry.name, exc))
        if done % 250 == 0 and done:
            print("  %d files, %.0fs" % (done, time.time() - t0), flush=True)
        if args.limit and done >= args.limit:
            break
    print("dumped %d PNG, %d unmapped, %d failed in %.0fs -> %s"
          % (done, skipped, failed, time.time() - t0, out_dir))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())