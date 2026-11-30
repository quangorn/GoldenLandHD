/* csx2x — 2x Lanczos upscale of Golden Land .csx sprites (Burut AGE engine).
 *
 * Pipeline per file:  .csx -> palette indices -> RGBA -> lanczos 2x (a=3)
 *                     -> 5-bit/channel histogram -> median cut (255) -> LUT
 *                     -> .csx (RLE, key at index 0)
 *
 * Build:  gcc -O3 -march=native -fopenmp -o csx2x csx2x.c
 * Usage:  csx2x <in_dir> <out_dir>
 *
 * Format (verified by tools/csx/csx.py against all 19 694 entries):
 *   u32 palette_count; palette[count] u32 COLORREF; u32 0; u32 w; u32 h; u32 0;
 *   u32 row_end[h];  RLE rows:
 *     0x6B <c> | 0x69 | 0x6A <c> <n> | 0x6C <n> | literal index
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
#include <dirent.h>
#include <sys/stat.h>
#include <omp.h>

#define KEY 0x00FF00FFu
#define MAXRUN 255

static uint32_t rd32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
static void wr32(uint8_t *p, uint32_t v) {
    p[0] = v & 0xff; p[1] = (v >> 8) & 0xff;
    p[2] = (v >> 16) & 0xff; p[3] = (v >> 24) & 0xff;
}

/* ---------- lanczos ---------- */

static double sinc(double x) {
    if (x == 0.0) return 1.0;
    x *= M_PI;
    return sin(x) / x;
}

/* separable 2x lanczos (a = 3), RGBA in/out, edge-replicated */
static void lanczos2x(const uint8_t *src, int w, int h, uint8_t *dst) {
    int dw = w * 2, dh = h * 2;
    uint8_t *tmp = (uint8_t *)malloc((size_t)dw * h * 4);
    if (!tmp) { fprintf(stderr, "oom\n"); exit(1); }

    int *idx = (int *)malloc(sizeof(int) * dw * 6);
    double *wgt = (double *)malloc(sizeof(double) * dw * 6);
    for (int x = 0; x < dw; x++) {
        double u = x * 0.5 - 0.25;
        int i0 = (int)floor(u) - 2;
        double sum = 0.0;
        for (int k = 0; k < 6; k++) {
            double d = u - (i0 + k);
            double w = (fabs(d) >= 3.0) ? 0.0 : sinc(d) * sinc(d / 3.0);
            wgt[x * 6 + k] = w;
            sum += w;
        }
        if (sum != 0.0) for (int k = 0; k < 6; k++) wgt[x * 6 + k] /= sum;
        for (int k = 0; k < 6; k++) {
            int j = i0 + k;
            if (j < 0) j = 0;
            if (j >= w) j = w - 1;
            idx[x * 6 + k] = j;
        }
    }

    /* horizontal: src(w,h) -> tmp(dw,h) */
    #pragma omp parallel for
    for (int y = 0; y < h; y++) {
        const uint8_t *s = src + (size_t)y * w * 4;
        uint8_t *t = tmp + (size_t)y * dw * 4;
        for (int x = 0; x < dw; x++) {
            double acc[4] = {0, 0, 0, 0};
            for (int k = 0; k < 6; k++) {
                double w = wgt[x * 6 + k];
                const uint8_t *p = s + (size_t)idx[x * 6 + k] * 4;
                acc[0] += p[0] * w; acc[1] += p[1] * w;
                acc[2] += p[2] * w; acc[3] += p[3] * w;
            }
            uint8_t *q = t + (size_t)x * 4;
            for (int c = 0; c < 4; c++) {
                int v = (int)(acc[c] + 0.5);
                q[c] = (uint8_t)(v < 0 ? 0 : (v > 255 ? 255 : v));
            }
        }
    }

    /* vertical: tmp(dw,h) -> dst(dw,dh) */
    #pragma omp parallel for
    for (int y = 0; y < dh; y++) {
        double u = y * 0.5 - 0.25;
        int i0 = (int)floor(u) - 2;
        double w[6], sum = 0.0;
        for (int k = 0; k < 6; k++) {
            double d = u - (i0 + k);
            w[k] = (fabs(d) >= 3.0) ? 0.0 : sinc(d) * sinc(d / 3.0);
            sum += w[k];
        }
        if (sum != 0.0) for (int k = 0; k < 6; k++) w[k] /= sum;
        uint8_t *q = dst + (size_t)y * dw * 4;
        for (int x = 0; x < dw; x++) {
            double acc[4] = {0, 0, 0, 0};
            for (int k = 0; k < 6; k++) {
                int j = i0 + k;
                if (j < 0) j = 0;
                if (j >= h) j = h - 1;
                const uint8_t *p = tmp + ((size_t)j * dw + x) * 4;
                acc[0] += p[0] * w[k]; acc[1] += p[1] * w[k];
                acc[2] += p[2] * w[k]; acc[3] += p[3] * w[k];
            }
            uint8_t *r = q + (size_t)x * 4;
            for (int c = 0; c < 4; c++) {
                int v = (int)(acc[c] + 0.5);
                r[c] = (uint8_t)(v < 0 ? 0 : (v > 255 ? 255 : v));
            }
        }
    }
    free(tmp); free(idx); free(wgt);
}

/* ---------- quantiser (5-bit LUT + median cut) ---------- */

#define BINS 32768

typedef struct { double r, g, b; double n; int used; } Bin;

/* Box = contiguous range [start,start+len) of the `order` array. */
typedef struct { int start, len; } Box;

static int build_lut(const uint8_t *px, int npix, uint8_t *lut, uint8_t *pal) {
    Bin *bins = (Bin *)calloc(BINS, sizeof(Bin));
    uint64_t *cnt = (uint64_t *)calloc(BINS, sizeof(uint64_t));
    for (int i = 0; i < npix; i++) {
        const uint8_t *p = px + (size_t)i * 4;
        if (p[3] < 128) continue;
        int b = ((p[0] >> 3) << 10) | ((p[1] >> 3) << 5) | (p[2] >> 3);
        bins[b].r += p[0]; bins[b].g += p[1]; bins[b].b += p[2];
        cnt[b]++;
    }
    int n = 0;
    for (int b = 0; b < BINS; b++) {
        if (!cnt[b]) continue;
        bins[b].r /= cnt[b]; bins[b].g /= cnt[b]; bins[b].b /= cnt[b];
        bins[b].n = (double)cnt[b];
        bins[b].used = 1;
        n++;
    }
    if (n == 0) { free(bins); free(cnt); return 0; }

    int *order = (int *)malloc(sizeof(int) * (n < 256 ? 256 : n));
    n = 0;
    for (int b = 0; b < BINS; b++) if (bins[b].used) order[n++] = b;

    int cap = n < 256 ? 256 : n;
    Box *boxes = (Box *)malloc(sizeof(Box) * cap);
    boxes[0].start = 0; boxes[0].len = n;
    int nbox = 1;

    while (nbox < 255) {
        int best = -1, bestch = 0;
        double bestscore = -1.0;
        for (int i = 0; i < nbox; i++) {
            if (boxes[i].len < 2) continue;
            double wsum = 0.0;
            for (int k = 0; k < boxes[i].len; k++)
                wsum += bins[order[boxes[i].start + k]].n;
            for (int ch = 0; ch < 3; ch++) {
                double lo = 1e9, hi = -1e9;
                for (int k = 0; k < boxes[i].len; k++) {
                    Bin *b = &bins[order[boxes[i].start + k]];
                    double v = ch == 0 ? b->r : (ch == 1 ? b->g : b->b);
                    if (v < lo) lo = v;
                    if (v > hi) hi = v;
                }
                double sc = (hi - lo) * wsum;
                if (sc > bestscore) { bestscore = sc; best = i; bestch = ch; }
            }
        }
        if (best < 0) break;
        int s = boxes[best].start, e = s + boxes[best].len;
        /* insertion sort the range by the chosen channel */
        for (int i = s + 1; i < e; i++) {
            int v = order[i];
            double key = bestch == 0 ? bins[v].r : (bestch == 1 ? bins[v].g : bins[v].b);
            int j = i - 1;
            while (j >= s) {
                double kj = bestch == 0 ? bins[order[j]].r
                           : (bestch == 1 ? bins[order[j]].g : bins[order[j]].b);
                if (kj <= key) break;
                order[j + 1] = order[j]; j--;
            }
            order[j + 1] = v;
        }
        double total = 0.0;
        for (int k = s; k < e; k++) total += bins[order[k]].n;
        double acc = 0.0;
        int split = s + 1;
        for (int k = s; k < e; k++) {
            acc += bins[order[k]].n;
            if (acc >= total / 2.0) { split = k + 1; break; }
        }
        if (split <= s) split = s + 1;
        if (split >= e) split = e - 1;
        /* insert the new box right after `best`, shifting the rest */
        for (int i = nbox; i > best + 1; i--) boxes[i] = boxes[i - 1];
        boxes[best].len = split - s;
        boxes[best + 1].start = split;
        boxes[best + 1].len = e - split;
        nbox++;
    }

    int ncol = 0;
    for (int i = 0; i < nbox && ncol < 255; i++) {
        double sr = 0, sg = 0, sb = 0, sn = 0;
        for (int k = 0; k < boxes[i].len; k++) {
            Bin *b = &bins[order[boxes[i].start + k]];
            sr += b->r * b->n; sg += b->g * b->n; sb += b->b * b->n; sn += b->n;
        }
        if (sn <= 0) continue;
        pal[ncol * 3 + 0] = (uint8_t)(sr / sn + 0.5);
        pal[ncol * 3 + 1] = (uint8_t)(sg / sn + 0.5);
        pal[ncol * 3 + 2] = (uint8_t)(sb / sn + 0.5);
        ncol++;
    }

    /* LUT: nearest representative per 5-bit bin (index 0 is the key) */
    for (int b = 0; b < BINS; b++) {
        int br = (b >> 10) & 31, bg = (b >> 5) & 31, bb = b & 31;
        int best = 0;
        long bestd = -1;
        for (int i = 0; i < ncol; i++) {
            int dr = br - (pal[i * 3 + 0] >> 3);
            int dg = bg - (pal[i * 3 + 1] >> 3);
            int db = bb - (pal[i * 3 + 2] >> 3);
            long d = (long)dr * dr + (long)dg * dg + (long)db * db;
            if (bestd < 0 || d < bestd) { bestd = d; best = i; }
        }
        lut[b] = (uint8_t)(best + 1);
    }
    free(bins); free(cnt); free(order); free(boxes);
    return ncol;
}

/* ---------- RLE ---------- */

static size_t enc_row(const uint8_t *px, int w, uint8_t *out) {
    size_t o = 0;
    int pos = 0;
    while (pos < w) {
        int v = px[pos];
        int run = 1;
        while (pos + run < w && px[pos + run] == v && run < MAXRUN) run++;
        if (v == 255) {                    /* transparent */
            if (run > 1) { out[o++] = 0x6C; out[o++] = (uint8_t)run; }
            else out[o++] = 0x69;
        } else if (run > 1) {
            out[o++] = 0x6A; out[o++] = (uint8_t)v; out[o++] = (uint8_t)run;
        } else if (v == 0x6B || v == 0x69 || v == 0x6A || v == 0x6C) {
            out[o++] = 0x6B; out[o++] = (uint8_t)v;
        } else out[o++] = (uint8_t)v;
        pos += run;
    }
    return o;
}

/* ---------- per-file ---------- */

static int process(const char *in, const char *out) {
    FILE *f = fopen(in, "rb");
    if (!f) { fprintf(stderr, "open fail %s\n", in); return -1; }
    fseek(f, 0, SEEK_END); long sz = ftell(f); fseek(f, 0, SEEK_SET);
    if (sz < 20) { fclose(f); return -1; }
    uint8_t *buf = (uint8_t *)malloc(sz);
    if (fread(buf, 1, sz, f) != (size_t)sz) { fclose(f); free(buf); return -1; }
    fclose(f);

    uint32_t count = rd32(buf);
    if (count == 0 || count > 256) { free(buf); return -1; }
    uint32_t *pal = (uint32_t *)malloc(4 * count);
    for (uint32_t i = 0; i < count; i++) pal[i] = rd32(buf + 4 + 4 * i);
    size_t pos = 4 + 4 * count;
    if (pos + 16 > (size_t)sz) { free(pal); free(buf); return -1; }
    uint32_t w = rd32(buf + pos + 4), h = rd32(buf + pos + 8);
    pos += 16;
    if (w == 0 || h == 0 || w > 65535 || h > 65535) { free(pal); free(buf); return -1; }
    /* 2x RGBA of one sheet must stay within the per-thread budget; huge sheets
       (e.g. 1400x41700) would need ~1 GB each and OOM across 24 threads. */
    if ((size_t)w * h * 4u > (size_t)512u << 20) {
        fprintf(stderr, "skip %s: %ux%u too large for 2x\n", in, w, h);
        free(pal); free(buf); return -1;
    }
    if (pos + 4 * (size_t)h > (size_t)sz) { free(pal); free(buf); return -1; }
    uint32_t *ends = (uint32_t *)malloc(4 * h);
    for (uint32_t y = 0; y < h; y++) ends[y] = rd32(buf + pos + 4 * (size_t)y);
    pos += 4 * (size_t)h;

    int fill = 0;
    for (uint32_t i = 0; i < count; i++) if (pal[i] == KEY) { fill = (int)i; break; }

    /* decode to indices (255 = transparent) */
    uint8_t *idx = (uint8_t *)malloc((size_t)w * h);
    size_t prev = 0;
    for (uint32_t y = 0; y < h; y++) {
        uint8_t *row = idx + (size_t)y * w;
        size_t s = pos + prev, e = pos + ends[y];
        if (e > (size_t)sz) { free(idx); free(ends); free(pal); free(buf); return -1; }
        int x = 0;
        while (s < e && x < (int)w) {
            uint8_t op = buf[s];
            if (op == 0x6B) { row[x++] = (s + 1 < e) ? buf[s + 1] : 255; s += 2; }
            else if (op == 0x69) { row[x++] = 255; s += 1; }
            else if (op == 0x6A) {
                uint8_t c = buf[s + 1], n = buf[s + 2];
                for (int k = 0; k < n && x < (int)w; k++) row[x++] = c;
                s += 3;
            } else if (op == 0x6C) {
                uint8_t n = buf[s + 1];
                for (int k = 0; k < n && x < (int)w; k++) row[x++] = 255;
                s += 2;
            } else { row[x++] = op; s += 1; }
        }
        while (x < (int)w) row[x++] = 255;
        prev = ends[y];
    }
    free(ends); free(buf);

    /* RGBA, transparent RGB zeroed */
    int dw = (int)w * 2, dh = (int)h * 2;
    uint8_t *rgba = (uint8_t *)malloc((size_t)w * h * 4);
    for (int i = 0; i < (int)(w * h); i++) {
        uint8_t v = idx[i];
        uint8_t *q = rgba + (size_t)i * 4;
        if (v == 255 || v == fill) { q[0] = q[1] = q[2] = q[3] = 0; }
        else {
            uint32_t c = pal[v];
            q[0] = c & 0xff; q[1] = (c >> 8) & 0xff; q[2] = (c >> 16) & 0xff; q[3] = 255;
        }
    }
    free(idx); free(pal);

    uint8_t *big = (uint8_t *)malloc((size_t)dw * dh * 4);
    lanczos2x(rgba, (int)w, (int)h, big);
    free(rgba);

    /* quantise */
    uint8_t *lut = (uint8_t *)malloc(BINS);
    uint8_t *qpal = (uint8_t *)calloc(256 * 3, 1);
    int ncol = build_lut(big, dw * dh, lut, qpal);
    if (ncol < 1) ncol = 1;
    if (ncol > 255) ncol = 255;
    uint8_t *idx2 = (uint8_t *)malloc((size_t)dw * dh);
    for (int i = 0; i < dw * dh; i++) {
        const uint8_t *p = big + (size_t)i * 4;
        if (p[3] < 128) { idx2[i] = 255; continue; }
        int b = ((p[0] >> 3) << 10) | ((p[1] >> 3) << 5) | (p[2] >> 3);
        idx2[i] = lut[b];
    }
    free(lut); free(big);

    /* encode */
    size_t cap = (size_t)dw * dh * 2 + 1024;
    uint8_t *body = (uint8_t *)malloc(cap);
    uint32_t *oe = (uint32_t *)malloc(4 * dh);
    size_t o = 0;
    for (int y = 0; y < dh; y++) {
        o += enc_row(idx2 + (size_t)y * dw, dw, body + o);
        oe[y] = (uint32_t)o;
    }
    free(idx2);

    uint32_t *op = (uint32_t *)malloc(4 * (ncol + 1));
    op[0] = KEY;
    for (int i = 0; i < ncol; i++)
        op[i + 1] = ((uint32_t)qpal[i * 3 + 2] << 16) | ((uint32_t)qpal[i * 3 + 1] << 8) | qpal[i * 3 + 0];
    free(qpal);
    ncol += 1;   /* the key occupies index 0 */

    size_t total = 4 + 4 * (size_t)ncol + 16 + 4 * (size_t)dh + o;
    uint8_t *outb = (uint8_t *)malloc(total);
    size_t p = 0;
    wr32(outb + p, ncol); p += 4;
    for (int i = 0; i < ncol; i++) { wr32(outb + p, op[i]); p += 4; }
    wr32(outb + p, 0); p += 4;
    wr32(outb + p, dw); p += 4;
    wr32(outb + p, dh); p += 4;
    wr32(outb + p, 0); p += 4;
    for (int y = 0; y < dh; y++) { wr32(outb + p, oe[y]); p += 4; }
    memcpy(outb + p, body, o);
    free(op); free(oe); free(body);

    FILE *g = fopen(out, "wb");
    if (!g) { free(outb); return -1; }
    fwrite(outb, 1, total, g);
    fclose(g);
    free(outb);
    return 0;
}

int main(int argc, char **argv) {
    if (argc != 3) { fprintf(stderr, "usage: %s <in_dir> <out_dir>\n", argv[0]); return 2; }
    DIR *d = opendir(argv[1]);
    if (!d) { perror("opendir"); return 1; }
    mkdir(argv[2], 0755);
    struct dirent *de;
    int n = 0, ok = 0, bad = 0;
    #pragma omp parallel for schedule(dynamic) reduction(+:ok,bad)
    for (int pass = 0; pass < 1; pass++) { (void)pass; }
    /* collect names first (串行), then process in parallel */
    char **names = NULL; size_t nn = 0;
    while ((de = readdir(d))) {
        size_t l = strlen(de->d_name);
        if (l < 5 || strcasecmp(de->d_name + l - 4, ".csx") != 0) continue;
        names = (char **)realloc(names, sizeof(char *) * (nn + 1));
        names[nn] = strdup(de->d_name); nn++;
    }
    closedir(d);
    n = (int)nn;
    char **ins = (char **)malloc(sizeof(char *) * (n ? n : 1));
    char **outs = (char **)malloc(sizeof(char *) * (n ? n : 1));
    for (int i = 0; i < n; i++) {
        ins[i] = (char *)malloc(strlen(argv[1]) + strlen(names[i]) + 2);
        sprintf(ins[i], "%s/%s", argv[1], names[i]);
        outs[i] = (char *)malloc(strlen(argv[2]) + strlen(names[i]) + 2);
        sprintf(outs[i], "%s/%s", argv[2], names[i]);
        free(names[i]);
    }
    free(names);
    #pragma omp parallel for schedule(dynamic) reduction(+:ok,bad)
    for (int i = 0; i < n; i++) {
        if (process(ins[i], outs[i]) == 0) ok++; else bad++;
    }
    printf("csx2x: %d files, %d ok, %d failed\n", n, ok, bad);
    return bad ? 1 : 0;
}