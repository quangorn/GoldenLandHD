"""Pick a JPEG quality for AI-upscaled level backgrounds.

Encodes a few reference PNGs at several ffmpeg `-q:v` levels (4:4:4, like the
originals), measures size and fidelity against the source, and reports the
IJG-equivalent quality from the written quantisation tables.

Usage (from the repository root):
  python3 tools/csx/jpeg_quality.py <dir_with_png> file1.png file2.png ...
"""

import json
import math
import re
import struct
import subprocess
import sys
from pathlib import Path

STD_LUM = [
    16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55,
    14, 13, 16, 24, 40, 57, 69, 56, 14, 17, 22, 29, 51, 87, 80, 62,
    18, 22, 37, 56, 68, 109, 103, 77, 24, 35, 55, 64, 81, 104, 113, 92,
    49, 64, 78, 87, 103, 121, 120, 101, 72, 92, 95, 98, 112, 100, 103, 99]


def dqt_luminance(path):
    d = Path(path).read_bytes()
    i = 2
    while i < len(d) - 1:
        if d[i] != 0xFF:
            i += 1
            continue
        m = d[i + 1]
        if m == 0xD9:
            break
        if m == 0x01 or 0xD0 <= m <= 0xD7:
            i += 2
            continue
        ln = struct.unpack(">H", d[i + 2:i + 4])[0]
        if m == 0xDB:
            q = i + 4
            end = i + 2 + ln
            while q < end:
                pq = d[q] >> 4
                tq = d[q] & 15
                q += 1
                if pq == 0:
                    vals = list(d[q:q + 64])
                    q += 64
                else:
                    vals = list(struct.unpack(">64H", d[q:q + 128]))
                    q += 128
                if tq == 0:
                    return vals
        i += 2 + ln
    return None


def ijg_quality(lum):
    """Fit the IJG scaling rule and return the equivalent quality."""
    if not lum:
        return None
    best = (1e18, None)
    for q in range(1, 101):
        s = 5000 // q if q < 50 else 200 - 2 * q
        err = 0
        for a, std in zip(lum, STD_LUM):
            pred = (std * s + 50) // 100
            pred = 1 if pred < 1 else (255 if pred > 255 else pred)
            err += (a - pred) ** 2
        if err < best[0]:
            best = (err, q)
    return best[1], (best[0] / 64) ** 0.5


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def measure(ref, enc):
    proc = run(["ffmpeg", "-hide_banner", "-i", str(ref), "-i", str(enc),
                "-lavfi", "[0:v][1:v]psnr", "-f", "null", "-"])
    txt = proc.stderr
    m = re.search(r"average:([0-9.]+)", txt)
    psnr = float(m.group(1)) if m else float("nan")
    proc = run(["ffmpeg", "-hide_banner", "-i", str(ref), "-i", str(enc),
                "-lavfi", "[0:v][1:v]ssim", "-f", "null", "-"])
    m = re.search(r"All:([0-9.]+)", proc.stderr)
    ssim = float(m.group(1)) if m else float("nan")
    return psnr, ssim


def main(argv=None):
    ap_dir = Path(argv[1])
    names = argv[2:]
    qualities = [1, 2, 3, 4, 5, 6, 8, 10, 12]
    tmp = Path("D:/tmp/cygwin/opencode/gl_cache/jq_sweep")
    tmp.mkdir(parents=True, exist_ok=True)

    rows = {q: [] for q in qualities}
    for name in names:
        ref = ap_dir / name
        src_mb = ref.stat().st_size / 2**20
        print("== %s  (%.1f MB PNG)" % (name, src_mb), file=sys.stderr)
        for q in qualities:
            out = tmp / ("%s_q%02d.jpg" % (ref.stem, q))
            proc = run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                        "-i", str(ref), "-pix_fmt", "yuvj444p",
                        "-q:v", str(q), "-huffman", "optimal", str(out)])
            if proc.returncode != 0:
                print("  encode failed q=%d: %s" % (q, proc.stderr[:200]),
                      file=sys.stderr)
                continue
            mb = out.stat().st_size / 2**20
            psnr, ssim = measure(ref, out)
            eq = ijg_quality(dqt_luminance(out))
            rows[q].append((mb, src_mb / mb, psnr, ssim, eq[0] if eq else None))
            print("  q:v %-2d %8.2f MB  x%-5.1f  PSNR %.2f  SSIM %.4f"
                  % (q, mb, src_mb / mb, psnr, ssim), file=sys.stderr)

    print()
    print("| -q:v | экв. IJG q | МБ (ср.) | сжатие vs PNG | PSNR, дБ | SSIM |")
    print("|---|---|---|---|---|---|")
    for q in qualities:
        vals = rows[q]
        if not vals:
            continue
        mb = sum(v[0] for v in vals) / len(vals)
        ratio = sum(v[1] for v in vals) / len(vals)
        psnr = sum(v[2] for v in vals) / len(vals)
        ssim = sum(v[3] for v in vals) / len(vals)
        eqs = [v[4] for v in vals if v[4]]
        eq = sum(eqs) / len(eqs) if eqs else float("nan")
        print("| %d | %.0f | %.2f | ×%.1f | %.2f | %.4f |"
              % (q, eq, mb, ratio, psnr, ssim))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))