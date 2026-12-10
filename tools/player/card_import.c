/* Memory card formats Horizon Play imports:
 *  - a whole card, raw (.mcd, .mcr, .srm...) or behind a DexDrive (.gme), VGS (.vgs, .mem) or PSP (.vmp) header
 *  - one save: .mcs (its directory frame and blocks), .psv (PlayStation 3), .psx (Action Replay)
 *  - a .zip with any of them
 * The layouts follow MemcardRex (ps1card.cs). */
#include "card_import.h"
#include <stdlib.h>
#include <string.h>

#define FRAME 128
#define BLOCK 8192
#define SLOTS 15
#define GME_HEADER 3904

static uint32_t le16(const uint8_t *p) { return p[0] | (uint32_t)p[1] << 8; }
static uint32_t le32(const uint8_t *p) { return le16(p) | le16(p + 2) << 16; }

/* ---- the card ---- */
static void seal(uint8_t *frame) {
  uint8_t x = 0;
  for (int i = 0; i < FRAME - 1; i++) x ^= frame[i];
  frame[FRAME - 1] = x;
}

static void free_frame(uint8_t *card, int slot) {
  uint8_t *f = card + (1 + slot) * FRAME;
  memset(f, 0, FRAME);
  f[0] = 0xA0; f[8] = f[9] = 0xFF;
  seal(f);
}

static void format_card(uint8_t *card) {
  memset(card, 0, CI_CARD_BYTES);
  card[0] = 'M'; card[1] = 'C'; seal(card);
  for (int i = 0; i < SLOTS; i++) free_frame(card, i);
  for (int i = 16; i < 36; i++) {   /* the broken sector list: none */
    uint8_t *f = card + i * FRAME;
    memset(f, 0xFF, 4); f[8] = f[9] = 0xFF;
    seal(f);
  }
  memcpy(card + 63 * FRAME, card, FRAME);
}

/* One save of `blocks` blocks into the card, under `name` (20 bytes). A save of the same name is replaced; the
 * others stay. False, with the card as it was, when it does not fit. */
static int put_save(uint8_t *card, const uint8_t *name, const uint8_t *data, int blocks) {
  static uint8_t work[CI_CARD_BYTES];
  if (card[0] == 'M' && card[1] == 'C') memcpy(work, card, sizeof work);
  else format_card(work);
  for (int i = 0; i < SLOTS; i++) {
    const uint8_t *f = work + (1 + i) * FRAME;
    if (f[0] != 0x51 || memcmp(f + 10, name, 20)) continue;
    for (int s = i, n = 0; s < SLOTS && n < SLOTS; n++) {   /* its chain */
      int next = (int)le16(work + (1 + s) * FRAME + 8);
      free_frame(work, s);
      s = next;
    }
  }
  int slot[SLOTS], got = 0;
  for (int pass = 0; pass < 2; pass++)   /* never used blocks first, then those of deleted saves */
    for (int i = 0; i < SLOTS && got < blocks; i++) {
      int state = work[(1 + i) * FRAME];
      if (pass ? state >= 0xA1 && state <= 0xA3 : state == 0xA0) slot[got++] = i;
    }
  if (got < blocks) return 0;
  for (int k = 0; k < blocks; k++) {
    uint8_t *f = work + (1 + slot[k]) * FRAME;
    memset(f, 0, FRAME);
    f[0] = k == 0 ? 0x51 : k == blocks - 1 ? 0x53 : 0x52;
    if (k == 0) {
      uint32_t bytes = (uint32_t)blocks * BLOCK;
      f[4] = bytes & 0xFF; f[5] = bytes >> 8 & 0xFF; f[6] = bytes >> 16 & 0xFF;
      memcpy(f + 10, name, 20);
    }
    if (k == blocks - 1) f[8] = f[9] = 0xFF;
    else f[8] = (uint8_t)slot[k + 1];
    seal(f);
    memcpy(work + (1 + slot[k]) * BLOCK, data + (size_t)k * BLOCK, BLOCK);
  }
  memcpy(card, work, sizeof work);
  return 1;
}

/* ---- the formats ---- */
static int whole(const uint8_t *in, size_t n, size_t at, uint8_t *card) {
  if (n < at + CI_CARD_BYTES || in[at] != 'M' || in[at + 1] != 'C') return CI_UNKNOWN;
  memcpy(card, in + at, CI_CARD_BYTES);
  return CI_CARD;
}

static int save(uint8_t *card, const uint8_t *name_at, const uint8_t *data, size_t bytes) {
  uint8_t name[20] = {0};
  for (int i = 0; i < 20 && name_at[i]; i++) name[i] = name_at[i];
  if (!name[0] || !bytes || bytes % BLOCK || bytes / BLOCK > SLOTS || data[0] != 'S' || data[1] != 'C') return CI_UNKNOWN;
  return put_save(card, name, data, (int)(bytes / BLOCK)) ? CI_SAVE : CI_FULL;
}

/* DuckStation, RetroArch (plain and compressed), Horizon Play's quick save, and gzip (ePSXe, PCSX) */
static int is_state(const uint8_t *in, size_t n) {
  static const struct { const char *magic; int len; } m[] = {
    {"DUCC", 4}, {"RASTATE", 7}, {"#RZIP", 5}, {"HZQSAV", 6}, {"\x1f\x8b", 2}};
  for (size_t i = 0; i < sizeof m / sizeof m[0]; i++)
    if (n >= (size_t)m[i].len && !memcmp(in, m[i].magic, (size_t)m[i].len)) return 1;
  return 0;
}

static int one_file(const uint8_t *in, size_t n, uint8_t *card) {
  if (!n) return CI_EMPTY;
  if (n >= 11 && !memcmp(in, "123-456-STD", 11)) return whole(in, n, GME_HEADER, card);
  if (n >= 4 && !memcmp(in, "VgsM", 4)) return whole(in, n, 64, card);
  if (n >= 4 && !memcmp(in, "\0PMV", 4)) return whole(in, n, 128, card);
  if (n >= 0x84 + BLOCK && !memcmp(in, "\0VSP", 4))
    return in[0x3C] == 1 ? save(card, in + 0x64, in + 0x84, n - 0x84) : CI_UNKNOWN;   /* (2: a PS2 save) */
  if (n == CI_CARD_BYTES && in[0] == 'M' && in[1] == 'C') return whole(in, n, 0, card);
  if (n == GME_HEADER + CI_CARD_BYTES && in[GME_HEADER] == 'M') return whole(in, n, GME_HEADER, card);
  if (n >= FRAME + BLOCK && (n - FRAME) % BLOCK == 0 && in[0] == 0x51 && !in[1] && !in[2] && !in[3])
    return save(card, in + 10, in + FRAME, n - FRAME);
  if (n >= 54 + BLOCK && (n - 54) % BLOCK == 0 && in[54] == 'S' && in[55] == 'C')
    return save(card, in, in + 54, n - 54);
  return is_state(in, n) ? CI_STATE : CI_UNKNOWN;
}

/* ---- zip ---- */
/* deflate (RFC 1951), after zlib's contrib/puff: small, bounded on both sides */
typedef struct { const uint8_t *in; size_t n, at; uint32_t bits; int count; uint8_t *out; size_t cap, len; int bad; } Inf;
typedef struct { uint16_t count[16], symbol[288]; } Huff;

static int take(Inf *s, int need) {
  while (s->count < need) {
    if (s->at >= s->n) { s->bad = 1; return 0; }
    s->bits |= (uint32_t)s->in[s->at++] << s->count;
    s->count += 8;
  }
  int v = (int)(s->bits & ((1u << need) - 1));
  s->bits >>= need; s->count -= need;
  return v;
}

static void build(Huff *h, const uint8_t *len, int n) {
  uint16_t off[16] = {0};
  memset(h->count, 0, sizeof h->count);
  for (int i = 0; i < n; i++) h->count[len[i]]++;
  h->count[0] = 0;
  for (int i = 1; i < 15; i++) off[i + 1] = off[i] + h->count[i];
  for (int i = 0; i < n; i++) if (len[i]) h->symbol[off[len[i]]++] = (uint16_t)i;
}

static int decode(Inf *s, const Huff *h) {
  int code = 0, first = 0, index = 0;
  for (int len = 1; len < 16; len++) {
    code |= take(s, 1);
    int count = h->count[len];
    if (code - first < count) return h->symbol[index + code - first];
    index += count; first = (first + count) << 1; code <<= 1;
  }
  s->bad = 1;
  return -1;
}

static void codes(Inf *s, const Huff *lit, const Huff *dist) {
  static const uint16_t lbase[29] = {3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258};
  static const uint8_t lext[29] = {0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0};
  static const uint16_t dbase[30] = {1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577};
  static const uint8_t dext[30] = {0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13};
  while (!s->bad) {
    int v = decode(s, lit);
    if (v == 256 || v < 0) return;
    if (v < 256) {
      if (s->len >= s->cap) break;
      s->out[s->len++] = (uint8_t)v;
      continue;
    }
    if (v > 285) break;
    size_t len = (size_t)lbase[v - 257] + (size_t)take(s, lext[v - 257]);
    int d = decode(s, dist);
    if (d < 0 || d > 29) break;
    size_t back = (size_t)dbase[d] + (size_t)take(s, dext[d]);
    if (back > s->len || len > s->cap - s->len) break;
    for (; len; len--, s->len++) s->out[s->len] = s->out[s->len - back];
  }
  s->bad = 1;
}

/* true when `in` inflates to exactly `cap` bytes */
static int inflate_raw(const uint8_t *in, size_t n, uint8_t *out, size_t cap) {
  Inf s = {in, n, 0, 0, 0, out, cap, 0, 0};
  Huff lit, dist;
  uint8_t len[320];
  int last = 0;
  while (!last && !s.bad) {
    last = take(&s, 1);
    int type = take(&s, 2);
    if (type == 0) {
      s.bits = 0; s.count = 0;
      if (s.n - s.at < 4) return 0;
      size_t l = le16(s.in + s.at);
      s.at += 4;
      if (l > s.n - s.at || l > s.cap - s.len) return 0;
      memcpy(s.out + s.len, s.in + s.at, l);
      s.at += l; s.len += l;
    } else if (type == 1) {
      for (int i = 0; i < 288; i++) len[i] = i < 144 ? 8 : i < 256 ? 9 : i < 280 ? 7 : 8;
      build(&lit, len, 288);
      memset(len, 5, 30);
      build(&dist, len, 30);
      codes(&s, &lit, &dist);
    } else if (type == 2) {
      static const uint8_t order[19] = {16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15};
      int nl = take(&s, 5) + 257, nd = take(&s, 5) + 1, nc = take(&s, 4) + 4;
      if (nl > 286 || nd > 30) return 0;
      memset(len, 0, sizeof len);
      for (int i = 0; i < nc; i++) len[order[i]] = (uint8_t)take(&s, 3);
      build(&lit, len, 19);
      int i = 0;
      while (i < nl + nd && !s.bad) {
        int v = decode(&s, &lit);
        if (v < 0) return 0;
        if (v < 16) { len[i++] = (uint8_t)v; continue; }
        if (v == 16 && !i) return 0;
        uint8_t fill = v == 16 ? len[i - 1] : 0;
        int r = v == 16 ? 3 + take(&s, 2) : v == 17 ? 3 + take(&s, 3) : 11 + take(&s, 7);
        if (i + r > nl + nd) return 0;
        while (r--) len[i++] = fill;
      }
      build(&lit, len, nl);
      build(&dist, len + nl, nd);
      codes(&s, &lit, &dist);
    } else return 0;
  }
  return !s.bad && s.len == cap;
}

/* the first card or save in the archive; sizes come from the central directory (some zippers leave the local ones 0) */
static int zip_file(const uint8_t *in, size_t n, uint8_t *card) {
  size_t end = n;
  for (size_t back = 22; back <= n && back <= 22 + 65535; back++)
    if (!memcmp(in + n - back, "PK\5\6", 4)) { end = n - back; break; }
  if (end == n) return CI_UNKNOWN;
  int entries = (int)le16(in + end + 10), best = CI_UNKNOWN;
  size_t at = le32(in + end + 16);
  uint8_t *out = malloc(GME_HEADER + CI_CARD_BYTES + 1024);
  if (!out) return CI_UNKNOWN;
  for (int i = 0; i < entries && at < n && n - at >= 46 && !memcmp(in + at, "PK\1\2", 4); i++) {
    uint32_t flags = le16(in + at + 8), method = le16(in + at + 10), packed = le32(in + at + 20),
             size = le32(in + at + 24), local = le32(in + at + 42);
    at += 46 + le16(in + at + 28) + le16(in + at + 30) + le16(in + at + 32);
    if ((flags & 1) || !size || size > GME_HEADER + CI_CARD_BYTES + 1024) continue;   /* encrypted, or not a card */
    if (local > n || n - local < 30 || memcmp(in + local, "PK\3\4", 4)) continue;
    size_t data = (size_t)local + 30 + le16(in + local + 26) + le16(in + local + 28);
    if (data > n || packed > n - data) continue;
    if (method == 0 && packed == size) memcpy(out, in + data, size);
    else if (method != 8 || !inflate_raw(in + data, packed, out, size)) continue;
    int r = one_file(out, size, card);
    if (r == CI_CARD || r == CI_SAVE) { best = r; break; }
    if (r == CI_FULL || (r == CI_STATE && best == CI_UNKNOWN)) best = r;
  }
  free(out);
  return best;
}

int card_import_file(const uint8_t *in, size_t n, uint8_t *card) {
  if (n >= 4 && !memcmp(in, "PK\3\4", 4)) return zip_file(in, n, card);
  return one_file(in, n, card);
}
