"""CSX sprite reader for Golden Land (Burut AGE engine), stdlib only.

Format (verified by re-decoding every .csx entry of data/*.pak, row by row, and
cross-checked against DarkContact/GoldenLandEditor `src/parsers/CSX_Parser.cpp`):

  header : u32 palette_count
           palette_count * u32 color      COLORREF (0x00BBGGRR); the entry equal
                                         to 0x00FF00FF (magenta) is the key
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

`0x6B` exists so that the four command bytes can appear as colour indices. The
transparent index is the palette entry equal to the magenta key (verified: in
`engineres/gpanel/anim/bar_ap.csx` index 0 = 0x00FF00FF is never used literally,
while 0x69 occurs 22k times). Every row must decode to exactly `width` pixels;
that invariant is what the format was verified against (19 694 entries across
engineres, persons, wear, levels, magic and items paks).

Usage (from the repository root):
  python3 tools/csx/csx.py info <file.csx>
  python3 tools/csx/csx.py png <file.csx> <out.png> [--scale N]
  python3 tools/csx/csx.py dump <pak> <out_dir> [--match TEXT] [--limit N]
  python3 tools/csx/csx.py check <pak> [<pak> ...]
"""

import argparse
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pak"))
import pak  # noqa: E402  (sibling tool, same stdlib-only convention)

OP_ESCAPE = 0x6B
OP_TRANSPARENT = 0x69
OP_RUN = 0x6A
OP_SKIP = 0x6C
COLOR_KEY = 0x00FF00FF


class CsxError(Exception):
    pass


class CsxImage:
    __slots__ = ("width", "height", "palette", "fill_index", "rows")

    def __init__(self, width, height, palette, fill_index, rows):
        self.width = width
        self.height = height
        self.palette = palette
        self.fill_index = fill_index
        self.rows = rows

    def __repr__(self):
        return "CsxImage(%dx%d, %d colors, fill=%d)" % (
            self.width, self.height, len(self.palette), self.fill_index)


def _decode_row(row, width):
    """Decode one RLE row into a list of palette indices (None = transparent)."""
    pixels = []
    pos = 0
    end = len(row)
    while pos < end:
        op = row[pos]
        if op == OP_ESCAPE:
            if pos + 1 >= end:
                raise CsxError("truncated escape at %d" % pos)
            pixels.append(row[pos + 1])
            pos += 2
        elif op == OP_TRANSPARENT:
            pixels.append(None)
            pos += 1
        elif op == OP_RUN:
            if pos + 2 >= end:
                raise CsxError("truncated run at %d" % pos)
            pixels.extend([row[pos + 1]] * row[pos + 2])
            pos += 3
        elif op == OP_SKIP:
            if pos + 1 >= end:
                raise CsxError("truncated skip at %d" % pos)
            pixels.extend([None] * row[pos + 1])
            pos += 2
        else:
            pixels.append(op)
            pos += 1
        if len(pixels) > width:
            raise CsxError("row overflow: %d > %d" % (len(pixels), width))
    if len(pixels) != width:
        raise CsxError("row has %d pixels, expected %d" % (len(pixels), width))
    return pixels


def parse(data):
    """Parse CSX bytes into a CsxImage (palette + decoded index rows)."""
    if len(data) < 20:
        raise CsxError("too short: %d bytes" % len(data))
    count = struct.unpack_from("<I", data, 0)[0]
    if count > 4096:
        raise CsxError("implausible palette size %d" % count)
    palette = list(struct.unpack_from("<%dI" % count, data, 4))
    pos = 4 + 4 * count
    if pos + 16 > len(data):
        raise CsxError("truncated header")
    _reserved, width, height, _reserved2 = struct.unpack_from("<IIII", data, pos)
    pos += 16
    if (width == 0 or height == 0 or width > 200000 or height > 200000):
        raise CsxError("implausible size %dx%d" % (width, height))
    if pos + 4 * height > len(data):
        raise CsxError("truncated row index")
    ends = struct.unpack_from("<%dI" % height, data, pos)
    pos += 4 * height
    fill_index = palette.index(COLOR_KEY) if COLOR_KEY in palette else len(palette)
    rows = []
    prev = 0
    for y in range(height):
        if ends[y] < prev or pos + ends[y] > len(data):
            raise CsxError("bad row %d end offset %d" % (y, ends[y]))
        rows.append(_decode_row(data[pos + prev:pos + ends[y]], width))
        prev = ends[y]
    return CsxImage(width, height, palette, fill_index, rows)


def _rgba_line(pixels, palette, fill_index):
    line = bytearray()
    n = len(palette)
    for index in pixels:
        if index is None or index == fill_index:
            line += b"\x00\x00\x00\x00"
            continue
        color = palette[index] if index < n else COLOR_KEY
        if color == COLOR_KEY:
            line += b"\x00\x00\x00\x00"
        else:
            line += bytes((color & 0xFF, (color >> 8) & 0xFF,
                           (color >> 16) & 0xFF, 0xFF))
    return bytes(line)


def rgba_rows(image):
    """Return the decoded image as top-down RGBA byte rows."""
    return [_rgba_line(row, image.palette, image.fill_index)
            for row in image.rows]


def write_png(path, width, height, rows, scale=1):
    """Write top-down RGBA rows to a PNG (no external deps)."""
    if scale > 1:
        scaled = []
        for row in rows:
            wide = b"".join(row[i:i + 4] * scale for i in range(0, len(row), 4))
            scaled.extend([wide] * scale)
        rows = scaled
        width *= scale
        height *= scale

    def chunk(tag, payload):
        return (struct.pack(">I", len(payload)) + tag + payload
                + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    blob = b"\x89PNG\r\n\x1a\n"
    blob += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
    blob += chunk(b"IDAT", zlib.compress(raw, 9))
    blob += chunk(b"IEND", b"")
    Path(path).write_bytes(blob)


def _iter_csx(pak_path, match):
    """Yield (entry, unpacked bytes) for .csx entries matching a substring."""
    blob, entries = pak.read_index(pak_path)
    needle = match.lower() if match else None
    for entry in entries:
        name = entry.name.lower()
        if not name.endswith(".csx"):
            continue
        if needle and needle not in name:
            continue
        yield entry, pak.read_entry(blob, entry)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("info", help="print header of a .csx file")
    p.add_argument("file")

    p = sub.add_parser("png", help="render one .csx file to PNG")
    p.add_argument("file")
    p.add_argument("out")
    p.add_argument("--scale", type=int, default=1, help="nearest-neighbour zoom")

    p = sub.add_parser("dump", help="extract .csx from a pak as PNG (paths kept)")
    p.add_argument("pak")
    p.add_argument("out_dir")
    p.add_argument("--match", default=None, help="only names containing this text")
    p.add_argument("--limit", type=int, default=0, help="stop after N files")
    p.add_argument("--scale", type=int, default=1)

    p = sub.add_parser("check", help="decode every .csx of the given paks")
    p.add_argument("paks", nargs="+")

    args = ap.parse_args(argv)

    if args.cmd == "info":
        data = Path(args.file).read_bytes()
        image = parse(data)
        print("%s: %dx%d, %d colors, fill index %d, %d bytes"
              % (args.file, image.width, image.height,
                 len(image.palette), image.fill_index, len(data)))
        return 0

    if args.cmd == "png":
        image = parse(Path(args.file).read_bytes())
        write_png(args.out, image.width, image.height,
                  rgba_rows(image), args.scale)
        print("%s -> %s (%dx%d)" % (args.file, args.out,
                                    image.width, image.height))
        return 0

    if args.cmd == "dump":
        out_dir = Path(args.out_dir)
        done = failed = 0
        for entry, data in _iter_csx(args.pak, args.match):
            rel = entry.name.replace("\\", "/").rsplit(".", 1)[0] + ".png"
            target = out_dir / rel
            try:
                image = parse(data)
            except CsxError as exc:
                failed += 1
                print("skip %s: %s" % (entry.name, exc))
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            write_png(target, image.width, image.height,
                      rgba_rows(image), args.scale)
            done += 1
            if args.limit and done >= args.limit:
                break
        print("dumped %d PNG, %d failed -> %s" % (done, failed, out_dir))
        return 1 if failed else 0

    if args.cmd == "check":
        bad = 0
        for name in args.paks:
            total = 0
            for entry, data in _iter_csx(name, None):
                total += 1
                try:
                    parse(data)
                except CsxError as exc:
                    bad += 1
                    print("PROBLEM %s: %s: %s" % (name, entry.name, exc))
            print("%s: %d files OK" % (name, total - bad))
        return 1 if bad else 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
