"""PAK archive reader/writer for Golden Land data/*.pak (stdlib only).

Format (verified byte-identical on data/scripts.update.4.pak):

  header : b"PAK " + u32 reserved(0) + u32 entry_count
  entry  : u32 name_len, name[name_len] (latin1, backslash separators),
           u32 unpacked_size, u32 data_offset
  data   : u32 method (0 = stored, 1 = zlib) [+ u32 packed_size if method 1]
           + payload

Names are compared case-insensitively by the engine, paths use backslashes.
The engine reads `scripts.update.N.pak` on top of `scripts.pak`, so a script
override needs no repack of the big archive: build a small update pak instead.

Usage (from the repository root):
  python3 tools/pak/pak.py list  <pak>
  python3 tools/pak/pak.py extract <pak> <out_dir> [name ...]
  python3 tools/pak/pak.py cat <pak> <name>
  python3 tools/pak/pak.py verify <pak>
  python3 tools/pak/pak.py build <out.pak> <file> [<file> ...]     # --stored to skip zlib
"""

import argparse
import struct
import sys
import zlib
from pathlib import Path

MAGIC = b"PAK "
METHOD_STORED = 0
METHOD_ZLIB = 1


class PakError(Exception):
    pass


class Entry:
    __slots__ = ("name", "size", "offset", "method", "packed_size")

    def __init__(self, name, size, offset, method=None, packed_size=None):
        self.name = name
        self.size = size
        self.offset = offset
        self.method = method
        self.packed_size = packed_size

    def __repr__(self):
        return "Entry(%r, size=%d, offset=%d)" % (self.name, self.size, self.offset)


def read_index(path):
    """Return (blob, entries). Reads the whole archive; the biggest one here is
    402 MB, which is fine for a one-shot index or extract."""
    blob = Path(path).read_bytes()
    if blob[:4] != MAGIC:
        raise PakError("not a PAK archive: %s (magic %r)" % (path, blob[:4]))
    count = struct.unpack_from("<I", blob, 8)[0]
    pos = 12
    entries = []
    for _ in range(count):
        name_len = struct.unpack_from("<I", blob, pos)[0]
        pos += 4
        name = blob[pos:pos + name_len].decode("latin1")
        pos += name_len
        size, offset = struct.unpack_from("<II", blob, pos)
        pos += 8
        entries.append(Entry(name, size, offset))
    return blob, entries


def read_entry(blob, entry):
    """Return the unpacked bytes of one entry."""
    method = struct.unpack_from("<I", blob, entry.offset)[0]
    if method == METHOD_STORED:
        start = entry.offset + 4
        return blob[start:start + entry.size]
    if method == METHOD_ZLIB:
        packed = struct.unpack_from("<I", blob, entry.offset + 4)[0]
        start = entry.offset + 8
        return zlib.decompress(blob[start:start + packed])
    raise PakError("unknown method %d for %s" % (method, entry.name))


def find(entries, name):
    want = name.replace("/", "\\").lower()
    for entry in entries:
        if entry.name.replace("/", "\\").lower() == want:
            return entry
    raise PakError("entry not found: %s" % name)


def verify(blob, entries):
    """Sanity report: offsets inside the file, names unique, data readable."""
    problems = []
    seen = set()
    for entry in entries:
        key = entry.name.lower()
        if key in seen:
            problems.append("duplicate name: %s" % entry.name)
        seen.add(key)
        if entry.offset + 4 > len(blob):
            problems.append("offset outside file: %s" % entry.name)
            continue
        method = struct.unpack_from("<I", blob, entry.offset)[0]
        if method not in (METHOD_STORED, METHOD_ZLIB):
            problems.append("unknown method %d: %s" % (method, entry.name))
            continue
        try:
            data = read_entry(blob, entry)
        except (zlib.error, struct.error) as exc:
            problems.append("unreadable %s: %s" % (entry.name, exc))
            continue
        if len(data) != entry.size:
            problems.append("size mismatch %s: %d != %d"
                            % (entry.name, len(data), entry.size))
    return problems


def build(files, stored=False):
    """Build a PAK from [(name, bytes)]. Layout: header, index, data."""
    names = []
    payloads = []
    for name, data in files:
        key = name.replace("/", "\\")
        if stored:
            method = METHOD_STORED
            packed = b""
        else:
            method = METHOD_ZLIB
            packed = zlib.compress(data, 9)
        header = struct.pack("<I", method)
        if not stored:
            header += struct.pack("<I", len(packed))
        names.append((key.encode("latin1"), len(data)))
        payloads.append(header + (data if stored else packed))

    index_size = 12
    for key, _ in names:
        index_size += 4 + len(key) + 8
    offsets = []
    pos = index_size
    for payload in payloads:
        offsets.append(pos)
        pos += len(payload)

    out = bytearray()
    out += MAGIC + struct.pack("<II", 0, len(names))
    for (key, size), offset in zip(names, offsets):
        out += struct.pack("<I", len(key)) + key + struct.pack("<II", size, offset)
    for payload in payloads:
        out += payload
    return bytes(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list", help="list entries")
    p.add_argument("pak")

    p = sub.add_parser("extract", help="extract entries (full paths kept)")
    p.add_argument("pak")
    p.add_argument("out_dir")
    p.add_argument("names", nargs="*")

    p = sub.add_parser("cat", help="print one entry to stdout")
    p.add_argument("pak")
    p.add_argument("name")

    p = sub.add_parser("verify", help="sanity-check an archive")
    p.add_argument("pak")

    p = sub.add_parser("build", help="build an update pak from loose files")
    p.add_argument("out")
    p.add_argument("files", nargs="+", help="loose files; names are taken relative to --root")
    p.add_argument("--root", default=None,
                   help="strip this directory from file names (default: each file's own dir)")
    p.add_argument("--stored", action="store_true", help="store uncompressed")

    args = ap.parse_args(argv)

    if args.cmd == "list":
        _, entries = read_index(args.pak)
        for entry in entries:
            print("%10d  %s" % (entry.size, entry.name))
        print("-- %d entries" % len(entries))
        return 0

    if args.cmd == "extract":
        blob, entries = read_index(args.pak)
        out_dir = Path(args.out_dir)
        wanted = [find(entries, n) for n in args.names] if args.names else entries
        for entry in wanted:
            rel = entry.name.replace("\\", "/")
            target = out_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(read_entry(blob, entry))
        print("extracted %d entries to %s" % (len(wanted), out_dir))
        return 0

    if args.cmd == "cat":
        blob, entries = read_index(args.pak)
        data = read_entry(blob, find(entries, args.name))
        sys.stdout.buffer.write(data)
        return 0

    if args.cmd == "verify":
        blob, entries = read_index(args.pak)
        problems = verify(blob, entries)
        print("%s: %d entries, %d bytes" % (args.pak, len(entries), len(blob)))
        for problem in problems:
            print("  PROBLEM %s" % problem)
        print("OK" if not problems else "%d problems" % len(problems))
        return 1 if problems else 0

    if args.cmd == "build":
        files = []
        for name in args.files:
            path = Path(name)
            root = Path(args.root) if args.root else path.parent
            rel = path.relative_to(root).as_posix().replace("/", "\\")
            files.append((rel, path.read_bytes()))
        data = build(files, stored=args.stored)
        Path(args.out).write_bytes(data)
        print("built %s: %d entries, %d bytes" % (args.out, len(files), len(data)))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
