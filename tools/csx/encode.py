"""CSX sprite writer for Golden Land (Burut AGE engine), stdlib only.

Counterpart of `tools/csx/csx.py` (reader). Format, verified by decoding every
.csx entry of data/*.pak:

  header : u32 palette_count
           palette_count * u32 color      COLORREF (0x00BBGGRR)
           u32 reserved (0)
           u32 width
           u32 height
           u32 reserved (0)
  index  : u32 row_end[height]           end of each RLE row, from the RLE block
  rows   : RLE stream, top to bottom:
             0x6B <color>        escaped literal: one pixel of index <color>
             0x69                one transparent pixel
             0x6A <color> <n>    run of n pixels of palette index <color>
             0x6C <n>            skip n transparent pixels
             any other byte      one literal pixel (palette index)

The transparent palette entry is the one equal to the magenta key 0x00FF00FF;
`encode` puts it at index 0 and never emits it as a literal colour.

Usage (from the repository root):
  python3 tools/csx/encode.py roundtrip <file.csx>
  python3 tools/csx/encode.py encode <rows.json> <out.csx>
"""

import argparse
import json
import struct
import sys
from pathlib import Path

OP_ESCAPE = 0x6B
OP_TRANSPARENT = 0x69
OP_RUN = 0x6A
OP_SKIP = 0x6C
COLOR_KEY = 0x00FF00FF
MAX_RUN = 255


class EncodeError(Exception):
    pass


def _encode_row(pixels):
    """RLE-encode one row (list of palette indices, None = transparent)."""
    out = bytearray()
    pos = 0
    end = len(pixels)
    while pos < end:
        value = pixels[pos]
        # measure the run of identical values
        run = 1
        while pos + run < end and pixels[pos + run] == value and run < MAX_RUN:
            run += 1
        if value is None:
            # transparent: 0x6C <n> for runs, 0x69 for a single pixel
            if run > 1:
                out += bytes((OP_SKIP, run))
            else:
                out.append(OP_TRANSPARENT)
        elif run > 1:
            out += bytes((OP_RUN, value, run))
        else:
            # a lone colour: escape it when it would read as a command
            if value in (OP_ESCAPE, OP_TRANSPARENT, OP_RUN, OP_SKIP):
                out += bytes((OP_ESCAPE, value))
            else:
                out.append(value)
        pos += run
    return bytes(out)


def encode(width, height, palette, rows, fill_index=0):
    """Build .csx bytes.

    palette   — list of u32 COLORREF values (index 0 should be the key)
    rows      — list of `height` rows, each `width` palette indices (None = clear)
    """
    if width <= 0 or height <= 0:
        raise EncodeError("bad size %dx%d" % (width, height))
    if len(rows) != height:
        raise EncodeError("expected %d rows, got %d" % (height, len(rows)))
    count = len(palette)
    if count > 256:
        raise EncodeError("palette too large: %d" % count)

    body = bytearray()
    ends = []
    for row in rows:
        if len(row) != width:
            raise EncodeError("row has %d pixels, expected %d"
                              % (len(row), width))
        encoded = _encode_row(row)
        body += encoded
        ends.append(len(body))

    out = bytearray()
    out += struct.pack("<I", count)
    for color in palette:
        out += struct.pack("<I", color)
    out += struct.pack("<IIIII", 0, width, height, 0, 0)[:16]  # reserved,w,h,reserved
    for end in ends:
        out += struct.pack("<I", end)
    out += body
    return bytes(out)


def encode_keyed(width, height, rgba_rows, max_colors=256):
    """Encode RGBA rows (bytes, top-down, 4 bytes per pixel) with a fresh palette.

    Uses median-cut quantisation; alpha < 128 becomes the transparent key.
    Returns (csx_bytes, palette).
    """
    if len(rgba_rows) != height:
        raise EncodeError("expected %d rows, got %d" % (height, len(rgba_rows)))
    # collect opaque colours
    counts = {}
    for row in rgba_rows:
        if len(row) != width * 4:
            raise EncodeError("row is %d bytes, expected %d"
                              % (len(row), width * 4))
        for x in range(width):
            r, g, b, a = row[x * 4:x * 4 + 4]
            if a < 128:
                continue
            counts[(r, g, b)] = counts.get((r, g, b), 0) + 1
    if not counts:
        palette = [COLOR_KEY]
        rows = [[None] * width for _ in range(height)]
        return encode(width, height, palette, rows, 0), palette

    colours = sorted(counts.items(), key=lambda kv: -kv[1])
    if len(colours) <= max_colors - 1:
        chosen = [c for c, _ in colours]
    else:
        chosen = _median_cut(colours, max_colors - 1)

    # map every distinct colour to a palette slot (exact when possible,
    # nearest representative otherwise — lanczos creates many new colours).
    # Memoised on a coarse 5-bit-per-channel bin: lanczos output is smooth, so
    # a bin has one representative and this keeps the search tractable.
    chosen_index = {c: i + 1 for i, c in enumerate(chosen)}
    cache = {}

    def nearest(colour):
        slot = chosen_index.get(colour)
        if slot is not None:
            return slot
        key = (colour[0] >> 3, colour[1] >> 3, colour[2] >> 3)
        hit = cache.get(key)
        if hit is not None:
            return hit
        best = 0
        best_d = None
        r, g, b = colour
        for i, rep in enumerate(chosen):
            d = ((r - rep[0]) ** 2 + (g - rep[1]) ** 2 + (b - rep[2]) ** 2)
            if best_d is None or d < best_d:
                best_d = d
                best = i
        cache[key] = best + 1
        return best + 1

    palette = [COLOR_KEY] + [((c[2] << 16) | (c[1] << 8) | c[0]) for c in chosen]
    rows = []
    for row in rgba_rows:
        out = []
        for x in range(width):
            r, g, b, a = row[x * 4:x * 4 + 4]
            out.append(None if a < 128 else nearest((r, g, b)))
        rows.append(out)
    return encode(width, height, palette, rows, 0), palette


def _median_cut(colours, target):
    """Median-cut over [(rgb, count)] -> list of representative rgb triples."""
    boxes = [list(colours)]
    while len(boxes) < target:
        # split the box with the largest weighted extent
        best = None
        best_extent = -1
        for i, box in enumerate(boxes):
            if len(box) < 2:
                continue
            for ch in range(3):
                lo = min(c[0][ch] for c in box)
                hi = max(c[0][ch] for c in box)
                extent = (hi - lo) * sum(c[1] for c in box)
                if extent > best_extent:
                    best_extent = extent
                    best = (i, ch)
        if best is None:
            break
        i, ch = best
        box = boxes.pop(i)
        box.sort(key=lambda c: c[0][ch])
        total = sum(c[1] for c in box)
        acc = 0
        split = 1
        for j, c in enumerate(box):
            acc += c[1]
            if acc >= total / 2:
                split = max(1, min(j + 1, len(box) - 1))
                break
        boxes.insert(i, box[split:])
        boxes.insert(i, box[:split])
    reps = []
    for box in boxes:
        if not box:
            continue
        total = sum(c[1] for c in box)
        r = sum(c[0][0] * c[1] for c in box) // total
        g = sum(c[0][1] * c[1] for c in box) // total
        b = sum(c[0][2] * c[1] for c in box) // total
        reps.append((r, g, b))
    return reps


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("roundtrip", help="decode then re-encode, compare pixels")
    p.add_argument("files", nargs="+")

    p = sub.add_parser("encode", help="encode RGBA rows from JSON")
    p.add_argument("rows_json")
    p.add_argument("out")

    args = ap.parse_args(argv)

    if args.cmd == "roundtrip":
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import csx
        bad = 0
        for name in args.files:
            data = Path(name).read_bytes()
            image = csx.parse(data)
            again = encode(image.width, image.height, image.palette,
                           image.rows, image.fill_index)
            reparsed = csx.parse(again)
            same = (reparsed.width == image.width
                    and reparsed.height == image.height
                    and reparsed.palette == image.palette
                    and reparsed.rows == image.rows)
            print("%-46s %s  (%d -> %d bytes)"
                  % (Path(name).name, "OK" if same else "MISMATCH",
                     len(data), len(again)))
            if not same:
                bad += 1
        return 1 if bad else 0

    if args.cmd == "encode":
        spec = json.loads(Path(args.rows_json).read_text())
        data, _ = encode_keyed(spec["width"], spec["height"],
                               [bytes(r) for r in spec["rows"]])
        Path(args.out).write_bytes(data)
        print("wrote %s (%d bytes)" % (args.out, len(data)))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())