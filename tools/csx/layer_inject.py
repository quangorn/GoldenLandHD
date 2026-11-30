"""Replace level backgrounds (bitmaps/layer.jpg) inside levels.pak.

Takes a folder of flat `<level>.jpg` files (e.g. `l1_1.jpg`) and rebuilds the
pak with those entries swapped in; every other entry is copied through
unchanged. Names are matched case-insensitively against
`levels\\pack\\<level>\\bitmaps\\layer.jpg`.

The folder defaults to `assets.levels_hd` from config.toml.

Usage (from the repository root):
  python3 tools/csx/layer_inject.py <in.pak> [<layers_dir>] <out.pak> [--dry-run]
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))   # repo root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pak"))
import pak    # noqa: E402
import paths  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pak")
    ap.add_argument("layers_dir", nargs="?",
                    help="flat <level>.jpg folder (default: assets.levels_hd)")
    ap.add_argument("out")
    ap.add_argument("--dry-run", action="store_true",
                    help="report the matches without writing the pak")
    args = ap.parse_args(argv)

    layers_dir = Path(args.layers_dir) if args.layers_dir else Path(paths.levels_hd())

    layers = {}
    for p in layers_dir.glob("*.jpg"):
        layers[p.stem.lower()] = p
    if not layers:
        raise SystemExit("no .jpg files in %s" % layers_dir)

    blob, entries = pak.read_index(args.pak)
    files = []
    replaced = []
    missing = []
    for entry in entries:
        name = entry.name.replace("/", "\\")
        parts = name.split("\\")
        data = pak.read_entry(blob, entry)
        if (len(parts) >= 5 and parts[0].lower() == "levels"
                and parts[1].lower() == "pack"
                and parts[-1].lower() == "layer.jpg"
                and parts[-2].lower() == "bitmaps"):
            level = parts[2].lower()
            src = layers.get(level)
            if src is None:
                missing.append(level)
            else:
                data = src.read_bytes()
                replaced.append((level, len(data)))
        files.append((entry.name, data))

    unused = sorted(set(layers) - {lv for lv, _ in replaced})
    print("replaced: %d, levels without a new background: %d, unused files: %d"
          % (len(replaced), len(missing), len(unused)))
    if missing[:5]:
        print("  no new background for:", ", ".join(missing[:5]))
    if unused[:5]:
        print("  unused jpg files:", ", ".join(unused[:5]))
    if args.dry_run:
        return 0
    Path(args.out).write_bytes(pak.build(files))
    print("built %s (%d entries, %d bytes)"
          % (args.out, len(files), Path(args.out).stat().st_size))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())