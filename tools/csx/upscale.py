"""2x Lanczos upscale of .csx sprites inside a .pak, stdlib + ffmpeg.

Pipeline per entry:  .csx -> RGBA rows -> ffmpeg (scale flags=lanczos)
                    -> RGBA rows -> median-cut 256 colours -> .csx

Why ffmpeg: no PIL/numpy in this environment, and the full sprite set is
6.3 Gpx (25 Gpx at 2x) — a pure-Python scaler is not viable. ffmpeg is used
as a rawvideo filter (no PNG intermediates, no colour management surprises).

Transparency: pixels with alpha < 128 become the magenta key; the RGB of
transparent pixels is dropped before scaling to avoid dark halos, then the
scaled alpha decides what stays transparent.

Usage (from the repository root):
  python3 tools/csx/upscale.py <in.pak> <out.pak> [--match TEXT] [--limit N]
  python3 tools/csx/upscale.py --one <file.csx> <out.csx>
"""

import argparse
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pak"))

import csx          # noqa: E402
import encode       # noqa: E402
import pak          # noqa: E402

FFMPEG = "ffmpeg"


class UpscaleError(Exception):
    pass


def _scale_rgba(width, height, rgba, factor):
    """Run ffmpeg lanczos on raw RGBA and return (w, h, bytes)."""
    cmd = [
        FFMPEG, "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgba",
        "-s", "%dx%d" % (width, height), "-i", "-",
        "-vf", "scale=%d:%d:flags=lanczos" % (width * factor, height * factor),
        "-f", "rawvideo", "-pix_fmt", "rgba", "-",
    ]
    proc = subprocess.run(cmd, input=rgba, capture_output=True)
    if proc.returncode != 0:
        raise UpscaleError("ffmpeg failed: %s"
                           % proc.stderr.decode("utf-8", "replace").strip())
    out = proc.stdout
    want = width * factor * height * factor * 4
    if len(out) != want:
        raise UpscaleError("ffmpeg returned %d bytes, expected %d"
                           % (len(out), want))
    return width * factor, height * factor, out


def _flatten(image):
    """RGBA bytes with transparent pixels' RGB zeroed (kills dark halos)."""
    out = bytearray()
    for row in image.rows:
        line = bytearray()
        for index in row:
            if index is None or index == image.fill_index:
                line += b"\x00\x00\x00\x00"
                continue
            color = image.palette[index]
            line += bytes((color & 0xFF, (color >> 8) & 0xFF,
                           (color >> 16) & 0xFF, 0xFF))
        out += line
    return bytes(out)


def upscale_bytes(data, factor=2):
    """.csx bytes -> upscaled .csx bytes."""
    image = csx.parse(data)
    rgba = _flatten(image)
    w, h, scaled = _scale_rgba(image.width, image.height, rgba, factor)
    rows = [scaled[y * w * 4:(y + 1) * w * 4] for y in range(h)]
    out, _ = encode.encode_keyed(w, h, rows)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--match", default=None, help="only names containing this text")
    ap.add_argument("--limit", type=int, default=0, help="stop after N files")
    ap.add_argument("--factor", type=int, default=2)
    ap.add_argument("--one", action="store_true",
                    help="src/dst are single .csx files, not paks")
    args = ap.parse_args(argv)

    if args.one:
        data = upscale_bytes(Path(args.src).read_bytes(), args.factor)
        Path(args.dst).write_bytes(data)
        print("%s -> %s (%d bytes)" % (args.src, args.dst, len(data)))
        return 0

    blob, entries = pak.read_index(args.src)
    needle = args.match.lower() if args.match else None
    files = []
    done = failed = 0
    for entry in entries:
        name = entry.name.lower()
        if not name.endswith(".csx"):
            files.append((entry.name, pak.read_entry(blob, entry)))
            continue
        if needle and needle not in name:
            files.append((entry.name, pak.read_entry(blob, entry)))
            continue
        try:
            files.append((entry.name, upscale_bytes(pak.read_entry(blob, entry),
                                                    args.factor)))
            done += 1
        except (csx.CsxError, encode.EncodeError, UpscaleError) as exc:
            failed += 1
            print("skip %s: %s" % (entry.name, exc))
            files.append((entry.name, pak.read_entry(blob, entry)))
        if args.limit and done >= args.limit:
            # keep the remaining entries untouched, in original order
            for rest in entries[len(files):]:
                files.append((rest.name, pak.read_entry(blob, rest)))
            break

    Path(args.dst).write_bytes(pak.build(files))
    print("upscaled %d sprites, %d failed -> %s" % (done, failed, args.dst))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())