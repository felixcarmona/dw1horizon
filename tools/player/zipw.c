#include "zipw.h"
#include <stdlib.h>
#include <string.h>
#include <time.h>

uint32_t zw_crc32(uint32_t crc, const void *data, size_t n) {
  static uint32_t table[256];
  if (!table[1]) for (uint32_t i = 0; i < 256; i++) { uint32_t c = i; for (int k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320u ^ (c >> 1) : c >> 1; table[i] = c; }
  const uint8_t *p = data;
  crc = ~crc;
  while (n--) crc = table[(crc ^ *p++) & 255] ^ (crc >> 8);
  return ~crc;
}

/* ---- deflate: LZ77 (hash chains, a 32 KB window) coded with the fixed Huffman tables ---- */
typedef struct { uint8_t *p; size_t n, cap; uint32_t acc; int bits; int fail; } Bits;

static void put_byte(Bits *b, uint8_t v) {
  if (b->n == b->cap) {
    size_t nc = b->cap ? b->cap * 2 : 65536;
    uint8_t *np = realloc(b->p, nc);
    if (!np) { b->fail = 1; return; }
    b->p = np; b->cap = nc;
  }
  b->p[b->n++] = v;
}
static void put_bits(Bits *b, uint32_t v, int n) {   /* least significant bit first */
  b->acc |= v << b->bits; b->bits += n;
  while (b->bits >= 8) { put_byte(b, b->acc & 255); b->acc >>= 8; b->bits -= 8; }
}
static void put_code(Bits *b, uint32_t code, int n) {   /* Huffman codes go most significant bit first */
  uint32_t r = 0;
  for (int i = 0; i < n; i++) r |= ((code >> i) & 1) << (n - 1 - i);
  put_bits(b, r, n);
}
static void put_lit(Bits *b, int v) {   /* a literal or a length code 0..287 of the fixed table */
  if (v < 144) put_code(b, 0x30 + v, 8);
  else if (v < 256) put_code(b, 0x190 + (v - 144), 9);
  else if (v < 280) put_code(b, v - 256, 7);
  else put_code(b, 0xC0 + (v - 280), 8);
}

static const uint16_t len_base[29] = {3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258};
static const uint8_t len_extra[29] = {0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0};
static const uint16_t dist_base[30] = {1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577};
static const uint8_t dist_extra[30] = {0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13};

static void put_match(Bits *b, int len, int dist) {
  int lc = 28; while (len_base[lc] > len) lc--;
  put_lit(b, 257 + lc);
  if (len_extra[lc]) put_bits(b, (uint32_t)(len - len_base[lc]), len_extra[lc]);
  int dc = 29; while (dist_base[dc] > dist) dc--;
  put_code(b, (uint32_t)dc, 5);
  if (dist_extra[dc]) put_bits(b, (uint32_t)(dist - dist_base[dc]), dist_extra[dc]);
}

#define HBITS 15
#define WIN 32768
size_t zw_deflate(const uint8_t *in, size_t n, uint8_t **out) {
  Bits b = {0};
  int32_t *head = malloc(sizeof(int32_t) << HBITS), *prev = malloc(sizeof(int32_t) * WIN);
  if (!head || !prev) { free(head); free(prev); return 0; }
  for (int i = 0; i < (1 << HBITS); i++) head[i] = -1;
  put_bits(&b, 1, 1); put_bits(&b, 1, 2);   /* the last block, fixed codes */
  size_t i = 0;
  while (i < n && !b.fail) {
    int best = 0, bd = 0;
    if (i + 3 <= n) {
      uint32_t h = ((uint32_t)in[i] * 506832829u ^ (uint32_t)in[i + 1] * 2654435761u ^ (uint32_t)in[i + 2] * 40503u) >> (32 - HBITS);
      int32_t c = head[h]; int chain = 24;
      while (c >= 0 && i - (size_t)c <= WIN && chain--) {
        size_t maxl = n - i < 258 ? n - i : 258, l = 0;
        while (l < maxl && in[c + l] == in[i + l]) l++;
        if ((int)l > best) { best = (int)l; bd = (int)(i - (size_t)c); if (l == maxl) break; }
        c = prev[c & (WIN - 1)];
      }
    }
    size_t adv = 1;
    if (best >= 3) { put_match(&b, best, bd); adv = (size_t)best; } else put_lit(&b, in[i]);
    for (size_t k = 0; k < adv; k++, i++) {   /* every position goes in the table */
      if (i + 3 > n) continue;
      uint32_t h = ((uint32_t)in[i] * 506832829u ^ (uint32_t)in[i + 1] * 2654435761u ^ (uint32_t)in[i + 2] * 40503u) >> (32 - HBITS);
      prev[i & (WIN - 1)] = head[h]; head[h] = (int32_t)i;
    }
  }
  put_lit(&b, 256);
  if (b.bits) put_byte(&b, (uint8_t)b.acc);
  free(head); free(prev);
  if (b.fail) { free(b.p); return 0; }
  *out = b.p;
  return b.n;
}

/* ---- PNG ---- */
static void be32(uint8_t *p, uint32_t v) { p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v; }
static size_t chunk(uint8_t *o, const char *type, const uint8_t *data, size_t n) {
  be32(o, (uint32_t)n); memcpy(o + 4, type, 4); if (n) memcpy(o + 8, data, n);
  be32(o + 8 + n, zw_crc32(0, o + 4, n + 4));
  return n + 12;
}

size_t zw_png_rgb(const uint8_t *rgb, int w, int h, uint8_t **out) {
  if (w < 1 || h < 1) return 0;
  size_t row = (size_t)w * 3, raw_n = (row + 1) * (size_t)h;
  uint8_t *raw = malloc(raw_n), *def = NULL;
  if (!raw) return 0;
  for (int y = 0; y < h; y++) {   /* each row with the filter (none, left, up) whose bytes are the smallest in sum */
    const uint8_t *cur = rgb + row * y, *up = y ? cur - row : NULL;
    uint8_t *o = raw + (row + 1) * y + 1;
    long sums[3] = {0, 0, 0};
    for (size_t x = 0; x < row; x++) {
      int a = x >= 3 ? cur[x - 3] : 0, u = up ? up[x] : 0;
      int f1 = (uint8_t)(cur[x] - a), f2 = (uint8_t)(cur[x] - u);
      sums[0] += cur[x] < 128 ? cur[x] : 256 - cur[x]; sums[1] += f1 < 128 ? f1 : 256 - f1; sums[2] += f2 < 128 ? f2 : 256 - f2;
    }
    int f = sums[1] < sums[0] ? 1 : 0;
    if (sums[2] < sums[f]) f = 2;
    o[-1] = (uint8_t)f;
    for (size_t x = 0; x < row; x++) {
      int a = x >= 3 ? cur[x - 3] : 0, u = up ? up[x] : 0;
      o[x] = (uint8_t)(f == 0 ? cur[x] : f == 1 ? cur[x] - a : cur[x] - u);
    }
  }
  size_t dn = zw_deflate(raw, raw_n, &def);
  if (!dn) { free(raw); return 0; }
  uint32_t s1 = 1, s2 = 0;   /* the zlib wrapper's Adler-32 */
  for (size_t i = 0; i < raw_n; i++) { s1 = (s1 + raw[i]) % 65521; s2 = (s2 + s1) % 65521; }
  free(raw);
  size_t zn = dn + 6;
  uint8_t *z = malloc(zn);
  uint8_t *png = malloc(8 + 25 + zn + 12 + 12);
  if (!z || !png) { free(z); free(png); free(def); return 0; }
  z[0] = 0x78; z[1] = 0x01; memcpy(z + 2, def, dn); be32(z + 2 + dn, (s2 << 16) | s1);
  free(def);
  size_t o = 0;
  memcpy(png, "\x89PNG\r\n\x1a\n", 8); o = 8;
  uint8_t ihdr[13]; be32(ihdr, (uint32_t)w); be32(ihdr + 4, (uint32_t)h); ihdr[8] = 8; ihdr[9] = 2; ihdr[10] = ihdr[11] = ihdr[12] = 0;
  o += chunk(png + o, "IHDR", ihdr, 13);
  o += chunk(png + o, "IDAT", z, zn);
  o += chunk(png + o, "IEND", NULL, 0);
  free(z);
  *out = png;
  return o;
}

/* ---- zip ---- */
struct ZipW {
  FILE *f; long long pos; int bad;
  struct ZEnt { char name[160]; uint32_t crc, csize, usize; uint16_t method, dtime, ddate; long long off; } *ent;
  int n, cap;
};

static void w16(uint8_t *p, unsigned v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); }
static void w32(uint8_t *p, uint32_t v) { w16(p, v & 0xFFFF); w16(p + 2, v >> 16); }

ZipW *zw_open(const char *path) {
  ZipW *z = calloc(1, sizeof *z);
  if (!z) return NULL;
  z->f = fopen(path, "wb");
  if (!z->f) { free(z); return NULL; }
  return z;
}

static void zout(ZipW *z, const void *p, size_t n) { if (n && fwrite(p, 1, n, z->f) != n) z->bad = 1; z->pos += (long long)n; }

int zw_add(ZipW *z, const char *name, const void *data, size_t n, int compress, long long when) {
  if (!z || z->bad || n > 0xFFFFFFF0u || strlen(name) >= sizeof z->ent->name) return -1;
  if (z->n == z->cap) {
    int nc = z->cap ? z->cap * 2 : 16;
    void *np = realloc(z->ent, sizeof *z->ent * (size_t)nc);
    if (!np) return -1;
    z->ent = np; z->cap = nc;
  }
  struct ZEnt *e = &z->ent[z->n];
  memset(e, 0, sizeof *e);
  snprintf(e->name, sizeof e->name, "%s", name);
  time_t t = (time_t)when; struct tm tmv;
#ifdef _WIN32
  gmtime_s(&tmv, &t);
#else
  gmtime_r(&t, &tmv);
#endif
  int year = tmv.tm_year + 1900 < 1980 ? 1980 : tmv.tm_year + 1900;
  e->dtime = (uint16_t)(tmv.tm_hour << 11 | tmv.tm_min << 5 | tmv.tm_sec / 2);
  e->ddate = (uint16_t)((year - 1980) << 9 | (tmv.tm_mon + 1) << 5 | tmv.tm_mday);
  e->crc = zw_crc32(0, data, n); e->usize = (uint32_t)n;
  uint8_t *def = NULL; size_t dn = 0;
  if (compress && n > 0) { dn = zw_deflate(data, n, &def); if (dn && dn >= n) { free(def); def = NULL; dn = 0; } }
  e->method = def ? 8 : 0; e->csize = def ? (uint32_t)dn : (uint32_t)n;
  e->off = z->pos;
  uint8_t h[30]; size_t nl = strlen(name);
  memset(h, 0, sizeof h);
  w32(h, 0x04034b50); w16(h + 4, 20); w16(h + 6, 0x0800); w16(h + 8, e->method);   /* (0x0800: names are UTF-8) */
  w16(h + 10, e->dtime); w16(h + 12, e->ddate); w32(h + 14, e->crc); w32(h + 18, e->csize); w32(h + 22, e->usize);
  w16(h + 26, (unsigned)nl);
  zout(z, h, 30); zout(z, name, nl);
  if (def) zout(z, def, dn); else zout(z, data, n);
  free(def);
  z->n++;
  return z->bad ? -1 : 0;
}

int zw_close(ZipW *z) {
  if (!z) return -1;
  long long start = z->pos;
  for (int i = 0; i < z->n; i++) {
    struct ZEnt *e = &z->ent[i];
    uint8_t h[46]; size_t nl = strlen(e->name);
    memset(h, 0, sizeof h);
    w32(h, 0x02014b50); w16(h + 4, 20); w16(h + 6, 20); w16(h + 8, 0x0800); w16(h + 10, e->method);
    w16(h + 12, e->dtime); w16(h + 14, e->ddate); w32(h + 16, e->crc); w32(h + 20, e->csize); w32(h + 24, e->usize);
    w16(h + 28, (unsigned)nl); w32(h + 42, (uint32_t)e->off);
    zout(z, h, 46); zout(z, e->name, nl);
  }
  uint8_t t[22]; memset(t, 0, sizeof t);
  w32(t, 0x06054b50); w16(t + 8, (unsigned)z->n); w16(t + 10, (unsigned)z->n);
  w32(t + 12, (uint32_t)(z->pos - start)); w32(t + 16, (uint32_t)start);
  zout(z, t, 22);
  int ok = !z->bad && fclose(z->f) == 0;
  free(z->ent); free(z);
  return ok ? 0 : -1;
}
