/* Horizon Play's quick saves: the slot files (quicksave.h). Layout of slotN.hqs, little endian:
 *   256-byte header: "HZQSAVE\0", format u32, flags u32, time i64, disc[48], core[64], version[32], thumb w u32,
 *   thumb h u32, state raw size u32, state zstd size u32, compat size u32, 12 reserved u32, CRC-32 of the first 252
 *   bytes u32
 *   the thumbnail (w * h * 3 RGB), the zstd snapshot (with zstd's own checksum), the compat blob (raw; the game's
 *   own save, written by a later phase, 0 bytes for now).
 * Every size is checked against the limits and the file's length before anything is allocated. */
#include "quicksave.h"
#include "update.h"
#include <SDL.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <time.h>
#include <zstd.h>

#define HEADER 256
#define FORMAT 1
#define MAX_STATE (64u << 20)
#define MAX_COMPAT (1u << 20)

static char dir[1100];
static const char MAGIC[8] = {'H', 'Z', 'Q', 'S', 'A', 'V', 'E', 0};

void qs_set_dir(const char *saves_dir) { snprintf(dir, sizeof dir, "%s", saves_dir); }

const char *qs_slot_path(int slot, char *buf, size_t n) {
  snprintf(buf, n, "%s/quicksaves/slot%d.hqs", dir, slot + 1);
  return buf;
}

static uint32_t crc32(const uint8_t *p, size_t n) {
  uint32_t c = 0xFFFFFFFFu;
  for (size_t i = 0; i < n; i++) {
    c ^= p[i];
    for (int k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1)));
  }
  return ~c;
}
static void put32(uint8_t *p, uint32_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); p[2] = (uint8_t)(v >> 16); p[3] = (uint8_t)(v >> 24); }
static uint32_t get32(const uint8_t *p) { return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24; }
static void put64(uint8_t *p, uint64_t v) { put32(p, (uint32_t)v); put32(p + 4, (uint32_t)(v >> 32)); }
static uint64_t get64(const uint8_t *p) { return get32(p) | (uint64_t)get32(p + 4) << 32; }

/* the header, parsed and checked against the file's length: QS_OK, or QS_BAD */
static int parse(const uint8_t *h, long long file_size, QsInfo *o) {
  if (memcmp(h, MAGIC, 8) || get32(h + 8) != FORMAT || get32(h + 252) != crc32(h, 252)) return QS_BAD;
  o->time = (long long)get64(h + 16);
  memcpy(o->disc, h + 24, 48); memcpy(o->core, h + 72, 64); memcpy(o->version, h + 136, 32);
  o->disc[47] = o->core[63] = o->version[31] = 0;
  o->thumb_w = get32(h + 168); o->thumb_h = get32(h + 172);
  o->state_size = get32(h + 176); uint32_t zst = get32(h + 180); o->compat_size = get32(h + 184);
  if (!o->thumb_w || !o->thumb_h || o->thumb_w > QS_THUMB_MAX_W || o->thumb_h > QS_THUMB_MAX_H) return QS_BAD;
  if (!o->state_size || o->state_size > MAX_STATE || !zst || zst > MAX_STATE || o->compat_size > MAX_COMPAT) return QS_BAD;
  long long want = HEADER + (long long)o->thumb_w * o->thumb_h * 3 + zst + o->compat_size;
  return want == file_size ? QS_OK : QS_BAD;
}

/* reads the header of slot into h (HEADER bytes); the open file is returned (or NULL), with its length */
static SDL_RWops *open_slot(int slot, uint8_t *h, long long *size) {
  char p[1300];
  SDL_RWops *f = SDL_RWFromFile(qs_slot_path(slot, p, sizeof p), "rb");
  if (!f) return NULL;
  *size = SDL_RWsize(f);
  if (*size < HEADER || SDL_RWread(f, h, 1, HEADER) != HEADER) memset(h, 0, HEADER);
  return f;
}

int qs_info(int slot, QsInfo *o) {
  uint8_t h[HEADER]; long long size = 0;
  memset(o, 0, sizeof *o); o->slot = slot;
  if (slot < 0 || slot >= QS_SLOTS) { o->status = QS_BAD; return QS_BAD; }
  SDL_RWops *f = open_slot(slot, h, &size);
  if (!f) { o->status = QS_EMPTY; return QS_EMPTY; }
  SDL_RWclose(f);
  o->status = parse(h, size, o);
  if (o->status != QS_OK) { memset(o, 0, sizeof *o); o->slot = slot; o->status = QS_BAD; }
  return o->status;
}

int qs_read_thumb(int slot, uint8_t *rgb, size_t cap) {
  uint8_t h[HEADER]; long long size = 0; QsInfo i; memset(&i, 0, sizeof i);
  SDL_RWops *f = open_slot(slot, h, &size);
  if (!f) return QS_EMPTY;
  size_t n = 0; int rc = QS_BAD;
  if (parse(h, size, &i) == QS_OK) { n = (size_t)i.thumb_w * i.thumb_h * 3; rc = n <= cap && SDL_RWread(f, rgb, 1, n) == n ? QS_OK : QS_BAD; }
  SDL_RWclose(f);
  return rc;
}

static int read_payload(int slot, void **out, size_t *out_size, int what) {   /* what: 0 the state, 1 the compat blob */
  uint8_t h[HEADER]; long long size = 0; QsInfo i; memset(&i, 0, sizeof i);
  *out = NULL; *out_size = 0;
  SDL_RWops *f = open_slot(slot, h, &size);
  if (!f) return QS_EMPTY;
  int rc = QS_BAD;
  if (parse(h, size, &i) == QS_OK) {
    uint32_t zst = get32(h + 180);
    long long at = HEADER + (long long)i.thumb_w * i.thumb_h * 3;
    size_t n = what ? i.compat_size : zst;
    if (what) at += zst;
    uint8_t *buf = n ? malloc(n) : NULL;
    if (n && buf && SDL_RWseek(f, at, RW_SEEK_SET) == at && SDL_RWread(f, buf, 1, n) == n) {
      if (what) { *out = buf; *out_size = n; buf = NULL; rc = QS_OK; }
      else {
        void *raw = malloc(i.state_size);
        if (raw && ZSTD_decompress(raw, i.state_size, buf, n) == i.state_size) { *out = raw; *out_size = i.state_size; rc = QS_OK; }
        else free(raw);
      }
    }
    free(buf);
  }
  SDL_RWclose(f);
  return rc;
}
int qs_read_state(int slot, void **state, size_t *size) { return read_payload(slot, state, size, 0); }
int qs_read_compat(int slot, void **blob, size_t *size) { return read_payload(slot, blob, size, 1); }

int qs_write(int slot, long long time_, const char *disc, const char *core, const char *version,
             const uint8_t *thumb, uint32_t tw, uint32_t th, const void *state, size_t state_size,
             const void *compat, size_t compat_size) {
  char p[1300], tmp[1310], d[1300];
  if (slot < 0 || slot >= QS_SLOTS || !thumb || !tw || !th || tw > QS_THUMB_MAX_W || th > QS_THUMB_MAX_H) return QS_BAD;
  if (!state_size || state_size > MAX_STATE || compat_size > MAX_COMPAT || (compat_size && !compat)) return QS_BAD;
  size_t cap = ZSTD_compressBound(state_size);
  uint8_t *zst = malloc(cap);
  if (!zst) return QS_IO;
  size_t zn = 0;
  ZSTD_CCtx *cc = ZSTD_createCCtx();
  if (cc) {
    ZSTD_CCtx_setParameter(cc, ZSTD_c_compressionLevel, 3);
    ZSTD_CCtx_setParameter(cc, ZSTD_c_checksumFlag, 1);
    zn = ZSTD_compress2(cc, zst, cap, state, state_size);
    ZSTD_freeCCtx(cc);
  }
  if (!cc || ZSTD_isError(zn) || !zn || zn > MAX_STATE) { free(zst); return QS_IO; }
  uint8_t h[HEADER]; memset(h, 0, sizeof h);
  memcpy(h, MAGIC, 8); put32(h + 8, FORMAT); put64(h + 16, (uint64_t)time_);
  snprintf((char *)h + 24, 48, "%s", disc ? disc : ""); snprintf((char *)h + 72, 64, "%s", core ? core : "");
  snprintf((char *)h + 136, 32, "%s", version ? version : "");
  put32(h + 168, tw); put32(h + 172, th); put32(h + 176, (uint32_t)state_size); put32(h + 180, (uint32_t)zn);
  put32(h + 184, (uint32_t)compat_size); put32(h + 252, crc32(h, 252));
  snprintf(d, sizeof d, "%s/quicksaves", dir);
  upd_make_dir(d);
  qs_slot_path(slot, p, sizeof p); snprintf(tmp, sizeof tmp, "%s.new", p);
  SDL_RWops *f = SDL_RWFromFile(tmp, "wb");
  size_t tn = (size_t)tw * th * 3;
  int ok = f && SDL_RWwrite(f, h, 1, HEADER) == HEADER && SDL_RWwrite(f, thumb, 1, tn) == tn
           && SDL_RWwrite(f, zst, 1, zn) == zn && (!compat_size || SDL_RWwrite(f, compat, 1, compat_size) == compat_size);
  if (f) ok = SDL_RWclose(f) == 0 && ok;
  free(zst);
  if (ok && upd_rename(tmp, p) == 0) return QS_OK;
  upd_remove(tmp);
  return QS_IO;
}

int qs_delete(int slot) {
  char p[1300];
  if (slot < 0 || slot >= QS_SLOTS) return QS_BAD;
  qs_slot_path(slot, p, sizeof p);
  if (upd_file_size(p) < 0) return QS_EMPTY;
  return upd_remove(p) == 0 ? QS_OK : QS_IO;
}

int qs_same_build(const QsInfo *i, const char *disc, const char *core) {
  return i->status == QS_OK && disc && core && disc[0] && core[0] && !strcmp(i->disc, disc) && !strcmp(i->core, core);
}

/* ---- self-test ---- */
static int failures;
static void check(int ok, const char *what) { printf("%s: %s\n", ok ? "ok  " : "FAIL", what); if (!ok) failures++; }

static void fill(uint8_t *p, size_t n, uint32_t seed) {   /* a compressible but not trivial snapshot */
  uint32_t s = seed;
  for (size_t i = 0; i < n; i++) { s = s * 1664525u + 1013904223u; p[i] = (i % 97 < 60) ? (uint8_t)(i >> 8) : (uint8_t)(s >> 24); }
}

int qs_selftest(const char *folder) {
  const char *disc1 = "1111111111111111111111111111111111111111", *disc2 = "2222222222222222222222222222222222222222";
  const char *core1 = "aaaa-W426-S100", *core2 = "bbbb-W426-S100", *core3 = "aaaa-W0-S100";
  const size_t N = 3 << 20;
  qs_set_dir(folder);
  upd_make_dir(folder);
  uint8_t *a = malloc(N), *b = malloc(N), thumb[200 * 150 * 3], got[256 * 192 * 3];
  fill(a, N, 1); fill(b, N, 2);
  for (size_t i = 0; i < sizeof thumb; i++) thumb[i] = (uint8_t)(i * 7);
  QsInfo in; void *st; size_t sn;

  check(qs_info(0, &in) == QS_EMPTY, "an empty slot is empty");
  check(qs_write(0, 1700000000, disc1, core1, "0.0.99", thumb, 200, 150, a, N, NULL, 0) == QS_OK, "write slot 1");
  check(qs_info(0, &in) == QS_OK && in.time == 1700000000 && in.thumb_w == 200 && in.thumb_h == 150 && in.state_size == N
        && !strcmp(in.disc, disc1) && !strcmp(in.core, core1) && !strcmp(in.version, "0.0.99") && !in.compat_size, "its header reads back");
  check(qs_read_thumb(0, got, sizeof got) == QS_OK && !memcmp(got, thumb, sizeof thumb), "its thumbnail reads back");
  check(qs_read_state(0, &st, &sn) == QS_OK && sn == N && !memcmp(st, a, N), "its snapshot round-trips");
  free(st);
  { char p[1300]; long long z = upd_file_size(qs_slot_path(0, p, sizeof p)); printf("     %zu KB of state is %lld KB on disk\n", N >> 10, z >> 10); check(z > 0 && z < (long long)N, "the snapshot is compressed"); }
  check(qs_same_build(&in, disc1, core1), "same disc and core: loads as it is");
  check(!qs_same_build(&in, disc2, core1), "another disc: not the same build");
  check(!qs_same_build(&in, disc1, core2), "another core: not the same build");
  check(!qs_same_build(&in, disc1, core3), "another picture setup: not the same build");

  /* overwrite keeps the slot whole and takes the new content */
  check(qs_write(0, 1700000500, disc1, core1, "0.0.99", thumb, 200, 150, b, N, "compat!", 7) == QS_OK, "overwrite slot 1");
  check(qs_read_state(0, &st, &sn) == QS_OK && !memcmp(st, b, N), "the overwritten snapshot is the new one");
  free(st);
  check(qs_info(0, &in) == QS_OK && in.time == 1700000500 && in.compat_size == 7, "the overwritten header is the new one");
  check(qs_read_compat(0, &st, &sn) == QS_OK && sn == 7 && !memcmp(st, "compat!", 7), "the compat blob round-trips");
  free(st);

  /* a second slot is separate; delete takes one */
  check(qs_write(3, 1700000900, disc2, core2, "0.0.98", thumb, 200, 150, a, N, NULL, 0) == QS_OK, "write slot 4");
  check(qs_info(0, &in) == QS_OK && in.time == 1700000500, "slot 1 is untouched by slot 4");
  check(qs_delete(0) == QS_OK && qs_info(0, &in) == QS_EMPTY, "delete slot 1");
  check(qs_delete(0) == QS_EMPTY, "deleting an empty slot says so");
  check(qs_info(3, &in) == QS_OK && !strcmp(in.disc, disc2), "slot 4 survives the delete");

  /* damaged files are damaged slots, never a crash */
  char p[1300]; qs_slot_path(3, p, sizeof p);
  long long full = upd_file_size(p);
  uint8_t *file = malloc((size_t)full); SDL_RWops *f = SDL_RWFromFile(p, "rb"); SDL_RWread(f, file, 1, (size_t)full); SDL_RWclose(f);
  struct { const char *name; long long cut; long long flip; } cases[] = {
    {"a truncated file", full - 100, -1}, {"a file cut to the header", 100, -1}, {"a flipped header byte", full, 30},
    {"a flipped snapshot byte", full, full - 50}, {"an empty file", 0, -1}};
  for (int c = 0; c < 5; c++) {
    uint8_t *m = malloc((size_t)full); memcpy(m, file, (size_t)full);
    if (cases[c].flip >= 0) m[cases[c].flip] ^= 0x55;
    f = SDL_RWFromFile(p, "wb"); if (cases[c].cut) SDL_RWwrite(f, m, 1, (size_t)cases[c].cut); SDL_RWclose(f); free(m);
    int bad_snapshot = qs_read_state(3, &st, &sn) != QS_OK;
    if (!bad_snapshot) free(st);
    check(bad_snapshot && (qs_info(3, &in) == QS_BAD || cases[c].flip == full - 50), cases[c].name);
  }
  f = SDL_RWFromFile(p, "wb"); SDL_RWwrite(f, "not a quick save", 1, 16); SDL_RWclose(f);
  check(qs_info(3, &in) == QS_BAD, "a foreign file is damaged, not loaded");
  check(qs_write(3, 1700001000, disc1, core1, "0.0.99", thumb, 200, 150, a, N, NULL, 0) == QS_OK && qs_info(3, &in) == QS_OK,
        "a damaged slot can be written over");
  check(qs_write(9, 0, disc1, core1, "x", thumb, 200, 150, a, N, NULL, 0) == QS_BAD, "a slot out of range is refused");
  check(qs_write(1, 0, disc1, core1, "x", thumb, 300, 150, a, N, NULL, 0) == QS_BAD, "a thumbnail too big is refused");
  qs_delete(3); qs_delete(0);
  free(file); free(a); free(b);
  printf("quicksave-selftest: %s\n", failures ? "FAILED" : "all ok");
  return failures ? 1 : 0;
}
