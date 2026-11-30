"""Anchor-based binary patches for client.dll (read-only unless --install).

Every patch is a list of byte sites (file offset + old bytes + new bytes),
stored in release/patches/*.json and documented in docs/PATCHES.md. A site is
only touched when its current bytes are exactly `old`; otherwise the tool
refuses and prints what it found. Nothing is patched by default: --status and
--check only read, and writing requires --install.

Usage (from the repository root):
  python3 tools/exe/patch.py --status                  # per-site state
  python3 tools/exe/patch.py --check                   # rc 1 if not fully patched
  python3 tools/exe/patch.py --apply ratio_16_9 --install
  python3 tools/exe/patch.py --revert lea_rect --install
  python3 tools/exe/patch.py --apply-all --install
  python3 tools/exe/patch.py --revert-all --install
  python3 tools/exe/patch.py --status --file <copy of client.dll>

The game must be closed before writing: it locks client.dll.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402

STATE_APPLIED = "APPLIED"
STATE_REVERTED = "REVERTED"
STATE_UNKNOWN = "UNKNOWN"


def load_patches():
    """Patch definitions in application order (by "order", then name)."""
    out = []
    for path in sorted(Path(paths.release_dir()).joinpath("patches").glob("*.json")):
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        data.setdefault("order", 99)
        out.append(data)
    out.sort(key=lambda p: (p["order"], p["name"]))
    return out


def sha256_of(data):
    return hashlib.sha256(data).hexdigest()


def site_state(blob, site):
    old = bytes.fromhex(site["old"])
    new = bytes.fromhex(site["new"])
    offset = site["offset"]
    cur = blob[offset:offset + len(old)]
    if cur == new:
        return STATE_APPLIED, cur.hex()
    if cur == old:
        return STATE_REVERTED, cur.hex()
    return STATE_UNKNOWN, cur.hex()


def patch_state(blob, patch):
    states = [site_state(blob, site)[0] for site in patch["sites"]]
    if all(s == STATE_APPLIED for s in states):
        return STATE_APPLIED
    if all(s == STATE_REVERTED for s in states):
        return STATE_REVERTED
    return STATE_UNKNOWN


def effective_state(blob, patch, by_name):
    """APPLIED, или SUPERSEDED — если применён патч, который его замещает."""
    state = patch_state(blob, patch)
    if state == STATE_APPLIED:
        return state
    for other in by_name.values():
        if other["name"] == patch["name"]:
            continue
        if patch["name"] in other.get("supersedes", ()) and \
                patch_state(blob, other) == STATE_APPLIED:
            return "SUPERSEDED"
    return state


def read_target(args):
    path = args.file or paths.install_dir() + "/client.dll"
    return paths.norm(path), Path(path).read_bytes()


def cmd_status(blob, patches, verbose, by_name):
    for patch in patches:
        state = effective_state(blob, patch, by_name)
        print("%-12s %-11s %s" % (patch["name"], state, patch["title"]))
        if verbose or state == STATE_UNKNOWN:
            for site in patch["sites"]:
                st, cur = site_state(blob, site)
                print("    %-9s off %-8d va %-12s %s"
                      % (st, site["offset"], site.get("va", "-"), site.get("note", "")))
                if st == STATE_UNKNOWN:
                    print("              ожидалось old=%s или new=%s, найдено %s"
                          % (site["old"], site["new"], cur))
    print()
    print("sha256: %s" % sha256_of(blob))


def apply_or_revert(blob, patches, direction, install, target):
    """direction = "apply" | "revert". Returns (blob, problems)."""
    data = bytearray(blob)
    problems = []
    for patch in patches:
        for site in patch["sites"]:
            st, cur = site_state(bytes(data), site)
            want_from = site["old"] if direction == "apply" else site["new"]
            want_to = site["new"] if direction == "apply" else site["old"]
            if st == (STATE_APPLIED if direction == "apply" else STATE_REVERTED):
                print("  %-12s off %-8d уже %s" % (patch["name"], site["offset"], st))
                continue
            if st == STATE_UNKNOWN:
                problems.append("%s off %d: ожидалось %s, найдено %s"
                                % (patch["name"], site["offset"], want_from, cur))
                continue
            data[site["offset"]:site["offset"] + len(bytes.fromhex(want_to))] = \
                bytes.fromhex(want_to)
            print("  %-12s off %-8d %s -> %s" % (patch["name"], site["offset"],
                                                 want_from, want_to))
    if problems:
        print("\nНЕ ПРИМЕНЕНО (якоря не совпали):")
        for problem in problems:
            print("  " + problem)
        print("\nВосстановите client.dll из архива или из client.dll.bak и повторите.")
        return blob, problems
    if direction == "apply" and install:
        Path(target).write_bytes(bytes(data))
        print("\nзаписано: %s" % target)
    elif direction == "revert" and install:
        Path(target).write_bytes(bytes(data))
        print("\nзаписано: %s" % target)
    else:
        print("\n--install не указан: файл не изменён (dry run)")
    return bytes(data), problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--status", action="store_true", help="per-patch state (default)")
    ap.add_argument("--check", action="store_true",
                    help="rc 0 only when every patch is applied")
    ap.add_argument("--apply", metavar="NAME", action="append", default=[],
                    help="apply one patch (repeatable)")
    ap.add_argument("--revert", metavar="NAME", action="append", default=[],
                    help="revert one patch (repeatable)")
    ap.add_argument("--apply-all", action="store_true", help="apply every patch")
    ap.add_argument("--revert-all", action="store_true", help="revert every patch")
    ap.add_argument("--install", action="store_true",
                    help="write the file (without it nothing is modified)")
    ap.add_argument("--file", default=None, help="target binary (default: install_dir/client.dll)")
    ap.add_argument("--verbose", action="store_true", help="list every site")
    args = ap.parse_args(argv)

    patches = load_patches()
    by_name = {p["name"]: p for p in patches}
    target, blob = read_target(args)

    if args.check:
        bad = [p["name"] for p in patches
               if effective_state(blob, p, by_name) not in (STATE_APPLIED, "SUPERSEDED")]
        print("%s: %s" % (target, "все патчи на месте" if not bad else
                          "не применены: " + ", ".join(bad)))
        return 0 if not bad else 1

    if args.apply_all:
        args.apply = [p["name"] for p in patches]
    if args.revert_all:
        args.revert = [p["name"] for p in patches]

    if args.apply or args.revert:
        for name in list(args.apply) + list(args.revert):
            if name not in by_name:
                raise SystemExit("unknown patch: %s (known: %s)"
                                 % (name, ", ".join(by_name)))
        if args.apply:
            selected = [by_name[n] for n in args.apply]
            print("apply: %s" % target)
            blob, problems = apply_or_revert(blob, selected, "apply", args.install, target)
            if problems:
                return 1
        if args.revert:
            selected = list(reversed([by_name[n] for n in args.revert]))
            print("revert: %s" % target)
            blob, problems = apply_or_revert(blob, selected, "revert", args.install, target)
            if problems:
                return 1
        print("sha256: %s" % sha256_of(blob))
        return 0

    print("client.dll: %s\n" % target)
    cmd_status(blob, patches, args.verbose, by_name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
