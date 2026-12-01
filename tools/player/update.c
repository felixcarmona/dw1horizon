/* Horizon Play's updater, the portable part (update.h): hashes, the manifest, the planner and the zstd apply. Only the
 * C library, zstd's decoder and the operating system's file mapping; no SDL, no threads, no network. */
#include "update.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#define ZSTD_STATIC_LINKING_ONLY   /* ZSTD_d_stableOutBuffer */
#include <zstd.h>

#ifdef _WIN32
#include <windows.h>
#else
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#endif

const char *upd_error_text(int code) {
  switch (code) {
  case UPD_OK: return "done";
  case UPD_CANCELLED: return "cancelled";
  case UPD_IO: return "a file could not be read or written";
  case UPD_BAD_HASH: return "a downloaded file does not match its checksum";
  case UPD_BAD_PATCH: return "the update patch could not be applied";
  case UPD_NO_SPACE: return "not enough free space on the disk";
  case UPD_NO_PATH: return "no update is available for this disc";
  case UPD_BAD_MANIFEST: return "the update list is damaged";
  case UPD_NET: return "the download failed";
  case UPD_UNSUPPORTED: return "this system cannot update by itself";
  case UPD_TOO_BIG: return "the disc is too big for this system";
  }
  return "an error";
}

/* ---- files: UTF-8 paths on every system ---- */
#ifdef _WIN32
static int wide(const char *s, wchar_t *w, int n) { return MultiByteToWideChar(CP_UTF8, 0, s, -1, w, n) > 0; }
static FILE *u_fopen(const char *p, const char *mode) {
  wchar_t w[2048], m[8];
  if (!wide(p, w, 2048) || !wide(mode, m, 8)) return NULL;
  return _wfopen(w, m);
}
#define u_seek(f, o) _fseeki64(f, (long long)(o), SEEK_SET)
#else
#define u_fopen fopen
#define u_seek(f, o) fseeko(f, (off_t)(o), SEEK_SET)
#endif

long long upd_file_size(const char *path) {
#ifdef _WIN32
  wchar_t w[2048]; WIN32_FILE_ATTRIBUTE_DATA d;
  if (!wide(path, w, 2048) || !GetFileAttributesExW(w, GetFileExInfoStandard, &d)) return -1;
  return ((long long)d.nFileSizeHigh << 32) | d.nFileSizeLow;
#else
  struct stat st;
  return stat(path, &st) == 0 ? (long long)st.st_size : -1;
#endif
}

long long upd_file_mtime(const char *path) {
#ifdef _WIN32
  wchar_t w[2048]; WIN32_FILE_ATTRIBUTE_DATA d;
  if (!wide(path, w, 2048) || !GetFileAttributesExW(w, GetFileExInfoStandard, &d)) return -1;
  return (long long)((((unsigned long long)d.ftLastWriteTime.dwHighDateTime << 32) | d.ftLastWriteTime.dwLowDateTime) / 10000000ULL);
#else
  struct stat st;
  return stat(path, &st) == 0 ? (long long)st.st_mtime : -1;
#endif
}

int upd_make_dir(const char *path) {   /* one folder; fine when it already exists */
#ifdef _WIN32
  wchar_t w[2048];
  if (!wide(path, w, 2048)) return -1;
  return CreateDirectoryW(w, NULL) || GetLastError() == ERROR_ALREADY_EXISTS ? 0 : -1;
#else
  return mkdir(path, 0755) == 0 || errno == EEXIST ? 0 : -1;
#endif
}

int upd_rename(const char *from, const char *to) {
#ifdef _WIN32
  wchar_t a[2048], b[2048];
  return wide(from, a, 2048) && wide(to, b, 2048) && MoveFileExW(a, b, MOVEFILE_REPLACE_EXISTING) ? 0 : -1;
#else
  return rename(from, to);
#endif
}

int upd_remove(const char *path) {
#ifdef _WIN32
  wchar_t w[2048];
  return wide(path, w, 2048) && DeleteFileW(w) ? 0 : -1;
#else
  return remove(path);
#endif
}

long long upd_free_space(const char *path) {
#ifdef _WIN32
  wchar_t w[2048]; ULARGE_INTEGER free_;
  if (!wide(path, w, 2048)) return -1;
  /* a file's own folder: the volume is the same */
  wchar_t *s = wcsrchr(w, L'\\'); wchar_t *s2 = wcsrchr(w, L'/'); if (s2 > s) s = s2;
  if (s && !(GetFileAttributesW(w) & FILE_ATTRIBUTE_DIRECTORY)) *s = 0;
  return GetDiskFreeSpaceExW(w, &free_, NULL, NULL) ? (long long)free_.QuadPart : -1;
#else
  struct statvfs v;
  char dir[2048]; snprintf(dir, sizeof dir, "%s", path);
  struct stat st;
  if (stat(dir, &st) == 0 && !S_ISDIR(st.st_mode)) {
    char *s = strrchr(dir, '/');
    if (s) { if (s == dir) s[1] = 0; else *s = 0; } else snprintf(dir, sizeof dir, ".");
  }
  return statvfs(dir, &v) == 0 ? (long long)v.f_bavail * (long long)v.f_frsize : -1;
#endif
}

/* ---- SHA-1 ---- */
#define ROL(x, n) (((x) << (n)) | ((x) >> (32 - (n))))
static void sha1_block(UpdSha1 *c, const uint8_t *p) {
  uint32_t w[80], a = c->h[0], b = c->h[1], cc = c->h[2], d = c->h[3], e = c->h[4], t;
  for (int i = 0; i < 16; i++) w[i] = (uint32_t)p[4 * i] << 24 | (uint32_t)p[4 * i + 1] << 16 | (uint32_t)p[4 * i + 2] << 8 | p[4 * i + 3];
  for (int i = 16; i < 80; i++) w[i] = ROL(w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16], 1);
  for (int i = 0; i < 80; i++) {
    uint32_t f, k;
    if (i < 20) { f = (b & cc) | (~b & d); k = 0x5A827999; }
    else if (i < 40) { f = b ^ cc ^ d; k = 0x6ED9EBA1; }
    else if (i < 60) { f = (b & cc) | (b & d) | (cc & d); k = 0x8F1BBCDC; }
    else { f = b ^ cc ^ d; k = 0xCA62C1D6; }
    t = ROL(a, 5) + f + e + k + w[i]; e = d; d = cc; cc = ROL(b, 30); b = a; a = t;
  }
  c->h[0] += a; c->h[1] += b; c->h[2] += cc; c->h[3] += d; c->h[4] += e;
}
void upd_sha1_init(UpdSha1 *c) {
  static const uint32_t i[5] = {0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0};
  memcpy(c->h, i, sizeof i); c->n = 0;
}
void upd_sha1_update(UpdSha1 *c, const void *data, size_t n) {
  const uint8_t *p = data; size_t have = (size_t)(c->n & 63);
  c->n += n;
  if (have) {
    size_t k = 64 - have < n ? 64 - have : n;
    memcpy(c->buf + have, p, k); p += k; n -= k;
    if (have + k < 64) return;
    sha1_block(c, c->buf);
  }
  for (; n >= 64; p += 64, n -= 64) sha1_block(c, p);
  memcpy(c->buf, p, n);
}
static void md_finish(uint64_t bits_n, void (*upd)(void *, const void *, size_t), void *c) {
  static const uint8_t pad[64] = {0x80};
  uint8_t len[8]; uint64_t bits = bits_n * 8;
  for (int i = 0; i < 8; i++) len[i] = (uint8_t)(bits >> (56 - 8 * i));
  size_t have = (size_t)(bits_n & 63);
  upd(c, pad, have < 56 ? 56 - have : 120 - have);
  upd(c, len, 8);
}
static void hex_out(const uint32_t *h, int words, char *hex) {
  static const char d[] = "0123456789abcdef";
  for (int i = 0; i < words * 4; i++) {
    uint8_t b = (uint8_t)(h[i / 4] >> (24 - 8 * (i % 4)));
    hex[2 * i] = d[b >> 4]; hex[2 * i + 1] = d[b & 15];
  }
  hex[words * 8] = 0;
}
void upd_sha1_hex(UpdSha1 *c, char hex[41]) {
  md_finish(c->n, (void (*)(void *, const void *, size_t))upd_sha1_update, c);
  hex_out(c->h, 5, hex);
}

/* ---- SHA-256 ---- */
static const uint32_t K256[64] = {
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01,
  0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc,
  0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147,
  0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116, 0x1e376c08,
  0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
  0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
#define ROR(x, n) (((x) >> (n)) | ((x) << (32 - (n))))
static void sha256_block(UpdSha256 *c, const uint8_t *p) {
  uint32_t w[64], v[8];
  for (int i = 0; i < 16; i++) w[i] = (uint32_t)p[4 * i] << 24 | (uint32_t)p[4 * i + 1] << 16 | (uint32_t)p[4 * i + 2] << 8 | p[4 * i + 3];
  for (int i = 16; i < 64; i++) {
    uint32_t s0 = ROR(w[i - 15], 7) ^ ROR(w[i - 15], 18) ^ (w[i - 15] >> 3);
    uint32_t s1 = ROR(w[i - 2], 17) ^ ROR(w[i - 2], 19) ^ (w[i - 2] >> 10);
    w[i] = w[i - 16] + s0 + w[i - 7] + s1;
  }
  memcpy(v, c->h, sizeof v);
  for (int i = 0; i < 64; i++) {
    uint32_t S1 = ROR(v[4], 6) ^ ROR(v[4], 11) ^ ROR(v[4], 25), ch = (v[4] & v[5]) ^ (~v[4] & v[6]);
    uint32_t t1 = v[7] + S1 + ch + K256[i] + w[i];
    uint32_t S0 = ROR(v[0], 2) ^ ROR(v[0], 13) ^ ROR(v[0], 22), mj = (v[0] & v[1]) ^ (v[0] & v[2]) ^ (v[1] & v[2]);
    uint32_t t2 = S0 + mj;
    v[7] = v[6]; v[6] = v[5]; v[5] = v[4]; v[4] = v[3] + t1; v[3] = v[2]; v[2] = v[1]; v[1] = v[0]; v[0] = t1 + t2;
  }
  for (int i = 0; i < 8; i++) c->h[i] += v[i];
}
void upd_sha256_init(UpdSha256 *c) {
  static const uint32_t i[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
  memcpy(c->h, i, sizeof i); c->n = 0;
}
void upd_sha256_update(UpdSha256 *c, const void *data, size_t n) {
  const uint8_t *p = data; size_t have = (size_t)(c->n & 63);
  c->n += n;
  if (have) {
    size_t k = 64 - have < n ? 64 - have : n;
    memcpy(c->buf + have, p, k); p += k; n -= k;
    if (have + k < 64) return;
    sha256_block(c, c->buf);
  }
  for (; n >= 64; p += 64, n -= 64) sha256_block(c, p);
  memcpy(c->buf, p, n);
}
void upd_sha256_hex(UpdSha256 *c, char hex[65]) {
  md_finish(c->n, (void (*)(void *, const void *, size_t))upd_sha256_update, c);
  hex_out(c->h, 8, hex);
}

/* a file's hash, 1 MB at a time */
static int hash_file(const char *path, long long off, long long size, int use256, char *hex, UpdProgress cb, void *user) {
  FILE *f = u_fopen(path, "rb");
  if (!f) return UPD_IO;
  if (size < 0) { long long total = upd_file_size(path); size = total < 0 ? -1 : total - off; }
  if (off && u_seek(f, off) != 0) { fclose(f); return UPD_IO; }
  UpdSha1 s1; UpdSha256 s2;
  upd_sha1_init(&s1); upd_sha256_init(&s2);
  static const size_t CH = 1 << 20;
  uint8_t *buf = malloc(CH);
  if (!buf) { fclose(f); return UPD_IO; }
  long long done = 0; int rc = UPD_OK;
  while (size < 0 || done < size) {
    size_t want = size < 0 || size - done > (long long)CH ? CH : (size_t)(size - done);
    size_t n = fread(buf, 1, want, f);
    if (n == 0) { if (size >= 0 && done < size) rc = UPD_IO; break; }
    if (use256) upd_sha256_update(&s2, buf, n); else upd_sha1_update(&s1, buf, n);
    done += (long long)n;
    if (cb && cb(user, done, size)) { rc = UPD_CANCELLED; break; }
  }
  free(buf); fclose(f);
  if (rc == UPD_OK) { if (use256) upd_sha256_hex(&s2, hex); else upd_sha1_hex(&s1, hex); }
  return rc;
}
int upd_sha1_file(const char *path, long long off, long long size, char hex[41], UpdProgress cb, void *user) {
  return hash_file(path, off, size, 0, hex, cb, user);
}
int upd_sha256_file(const char *path, char hex[65], UpdProgress cb, void *user) {
  return hash_file(path, 0, -1, 1, hex, cb, user);
}

/* ---- the manifest ---- */
static int is_hex(const char *s, size_t n) {
  if (strlen(s) != n) return 0;
  for (; *s; s++) if (!((*s >= '0' && *s <= '9') || (*s >= 'a' && *s <= 'f'))) return 0;
  return 1;
}
/* a name that goes into a path and a URL: no separators, no "..", only plain characters */
static int is_name(const char *s, size_t max) {
  size_t n = strlen(s);
  if (!n || n >= max || s[0] == '.') return 0;
  for (; *s; s++) if (!(isalnum((unsigned char)*s) || *s == '.' || *s == '-' || *s == '_' || *s == '+')) return 0;
  return 1;
}
static int is_number(const char *s, long long *v) {
  char *e; if (!*s) return 0;
  *v = strtoll(s, &e, 10);
  return !*e && *v >= 0;
}

void upd_manifest_free(UpdManifest *m) { free(m->edges); memset(m, 0, sizeof *m); }

int upd_manifest_parse(UpdManifest *m, const char *text, size_t len) {
  memset(m, 0, sizeof *m);
  char *buf = malloc(len + 1); int cap = 0, rc = UPD_BAD_MANIFEST;
  if (!buf) return UPD_IO;
  memcpy(buf, text, len); buf[len] = 0;
  int first = 1;
  for (char *line = buf, *next; line && *line; line = next) {
    char *tok[10]; int nt = 0;
    next = strchr(line, '\n');
    if (next) *next++ = 0;
    for (char *t = line; nt < 10;) {
      t += strspn(t, " \t\r");
      if (!*t) break;
      tok[nt++] = t;
      t += strcspn(t, " \t\r");
      if (*t) *t++ = 0;
    }
    if (!nt || tok[0][0] == '#') continue;
    if (first) {
      if (strcmp(tok[0], "horizon-update") || nt < 2 || strcmp(tok[1], "1")) goto done;
      first = 0; continue;
    }
    if (!strcmp(tok[0], "latest") && nt >= 2) {
      if (strlen(tok[1]) >= sizeof m->latest) goto done;
      strcpy(m->latest, tok[1]);
    } else if (!strcmp(tok[0], "edge") && nt == 8) {
      UpdEdge e; long long sz;
      if (!is_hex(tok[1], 40) || !is_hex(tok[2], 40) || strlen(tok[3]) >= sizeof e.version || !is_name(tok[4], sizeof e.asset) ||
          !is_number(tok[5], &sz) || !is_hex(tok[6], 64) || !is_name(tok[7], sizeof e.tag)) goto done;
      strcpy(e.from, tok[1]); strcpy(e.to, tok[2]); strcpy(e.version, tok[3]); strcpy(e.asset, tok[4]);
      e.size = sz; strcpy(e.sha256, tok[6]); strcpy(e.tag, tok[7]);
      if (m->n_edges == cap) {
        cap = cap ? cap * 2 : 16;
        UpdEdge *g = realloc(m->edges, (size_t)cap * sizeof *g);
        if (!g) { rc = UPD_IO; goto done; }
        m->edges = g;
      }
      m->edges[m->n_edges++] = e;
    } else if (!strcmp(tok[0], "player") && nt == 5) {
      UpdPlayer p; long long sz;
      if (m->n_players >= 8) continue;
      if (strlen(tok[1]) >= sizeof p.platform || !is_name(tok[2], sizeof p.asset) || !is_number(tok[3], &sz) || !is_hex(tok[4], 64)) goto done;
      strcpy(p.platform, tok[1]); strcpy(p.asset, tok[2]); p.size = sz; strcpy(p.sha256, tok[4]);
      m->players[m->n_players++] = p;
    }   /* any other line: from a later format, ignored */
  }
  rc = !first && m->latest[0] ? UPD_OK : UPD_BAD_MANIFEST;
done:
  free(buf);
  if (rc != UPD_OK) upd_manifest_free(m);
  return rc;
}

const UpdPlayer *upd_manifest_player(const UpdManifest *m, const char *platform) {
  for (int i = 0; i < m->n_players; i++) if (!strcmp(m->players[i].platform, platform)) return &m->players[i];
  return NULL;
}

int upd_plan(const UpdManifest *m, const char *from, int *path, int max) {
  int n = m->n_edges;
  /* nodes are the distinct discs: 0 the start, then every edge's target; a node is its SHA-1 */
  const char **node = malloc((size_t)(n + 1) * sizeof *node);
  int *parent = malloc((size_t)(n + 1) * sizeof *parent), *via = malloc((size_t)(n + 1) * sizeof *via);
  int *queue = malloc((size_t)(n + 1) * sizeof *queue);
  int count = 1, head = 0, tail = 0, found = -2;
  if (!node || !parent || !via || !queue) { free(node); free(parent); free(via); free(queue); return -1; }
  node[0] = from; parent[0] = via[0] = -1; queue[tail++] = 0;
  for (int i = 0; i < n; i++)   /* a disc that already is the result of the latest release */
    if (!strcmp(m->edges[i].to, from) && !strcmp(m->edges[i].version, m->latest)) { found = -1; break; }
  while (found == -2 && head < tail) {
    int u = queue[head++];
    for (int i = 0; i < n && found == -2; i++) {
      if (strcmp(m->edges[i].from, node[u])) continue;
      int v = -1;
      for (int k = 0; k < count; k++) if (!strcmp(node[k], m->edges[i].to)) { v = k; break; }
      if (v >= 0) continue;   /* seen: breadth first reached it by a path no longer */
      v = count++; node[v] = m->edges[i].to; parent[v] = u; via[v] = i; queue[tail++] = v;
      if (!strcmp(m->edges[i].version, m->latest)) found = v;
    }
  }
  int result = -1;
  if (found == -1) result = 0;
  else if (found >= 0) {
    int len = 0;
    for (int v = found; v > 0; v = parent[v]) len++;
    if (len <= max) {
      result = len;
      for (int v = found, k = len; v > 0; v = parent[v]) path[--k] = via[v];
    }
  }
  free(node); free(parent); free(via); free(queue);
  return result;
}

/* ---- applying a patch ---- */
typedef struct {
  const uint8_t *p; size_t len;      /* the bytes asked for */
  void *base; size_t maplen;         /* what was mapped (page aligned) */
#ifdef _WIN32
  HANDLE file, map;
#endif
} UpdMap;

static void map_close(UpdMap *m) {
#ifdef _WIN32
  if (m->base) UnmapViewOfFile(m->base);
  if (m->map) CloseHandle(m->map);
  if (m->file && m->file != INVALID_HANDLE_VALUE) CloseHandle(m->file);
#else
  if (m->base) munmap(m->base, m->maplen);
#endif
  memset(m, 0, sizeof *m);
}

static int map_open(UpdMap *m, const char *path, long long off, long long size) {
  memset(m, 0, sizeof *m);
  long long total = upd_file_size(path);
  if (total < 0 || off < 0 || off > total) return UPD_IO;
  if (size < 0) size = total - off;
  if (size <= 0 || off + size > total) return UPD_IO;
  if ((unsigned long long)size > (size_t)-1 / 2) return UPD_TOO_BIG;   /* a 32-bit program cannot map a disc */
#ifdef _WIN32
  wchar_t w[2048]; SYSTEM_INFO si; GetSystemInfo(&si);
  long long g = si.dwAllocationGranularity, aligned = off - off % g;
  if (!wide(path, w, 2048)) return UPD_IO;
  m->file = CreateFileW(w, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
  if (m->file == INVALID_HANDLE_VALUE) { m->file = NULL; return UPD_IO; }
  m->map = CreateFileMappingW(m->file, NULL, PAGE_READONLY, 0, 0, NULL);
  if (!m->map) { map_close(m); return UPD_IO; }
  m->maplen = (size_t)(off - aligned + size);
  m->base = MapViewOfFile(m->map, FILE_MAP_READ, (DWORD)(aligned >> 32), (DWORD)aligned, m->maplen);
  if (!m->base) { map_close(m); return UPD_IO; }
  m->p = (const uint8_t *)m->base + (off - aligned);
#else
  int fd = open(path, O_RDONLY);
  if (fd < 0) return UPD_IO;
  long long g = sysconf(_SC_PAGESIZE), aligned = off - off % g;
  m->maplen = (size_t)(off - aligned + size);
  void *b = mmap(NULL, m->maplen, PROT_READ, MAP_PRIVATE, fd, (off_t)aligned);
  close(fd);
  if (b == MAP_FAILED) return UPD_IO;
  m->base = b; m->p = (const uint8_t *)b + (off - aligned);
#endif
  m->len = (size_t)size;
  return UPD_OK;
}

/* The output file mapped for writing. The decoder (ZSTD_d_stableOutBuffer) writes straight into it, so its window is
 * the output itself: no anonymous RAM the size of a disc, and with the old disc mapped as the reference both are
 * file-backed, which the system can evict at any time. The file is sized first (fallocate), so a full disk fails here,
 * cleanly, and not as a crash while writing into the map. */
typedef struct {
  uint8_t *p; size_t len;
#ifdef _WIN32
  HANDLE file, map;
#else
  int fd;
#endif
} UpdOut;

enum { OUT_FALLBACK = -1 };   /* (internal) the map cannot be made: the caller streams with a write() path instead */

static void out_close(UpdOut *o) {
#ifdef _WIN32
  if (o->p) UnmapViewOfFile(o->p);
  if (o->map) CloseHandle(o->map);
  if (o->file && o->file != INVALID_HANDLE_VALUE) CloseHandle(o->file);
#else
  if (o->p) munmap(o->p, o->len);
  if (o->fd > 0) close(o->fd);
#endif
  memset(o, 0, sizeof *o);
}

static int out_create(UpdOut *o, const char *path, long long size) {
  memset(o, 0, sizeof *o);
  if (size <= 0 || (unsigned long long)size > (size_t)-1 / 2) return OUT_FALLBACK;
#ifdef _WIN32
  wchar_t w[2048]; LARGE_INTEGER li;
  if (!wide(path, w, 2048)) return OUT_FALLBACK;
  o->file = CreateFileW(w, GENERIC_READ | GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
  if (o->file == INVALID_HANDLE_VALUE) { o->file = NULL; return UPD_IO; }
  li.QuadPart = size;
  if (!SetFilePointerEx(o->file, li, NULL, FILE_BEGIN) || !SetEndOfFile(o->file)) {
    DWORD e = GetLastError(); out_close(o);
    return e == ERROR_DISK_FULL || e == ERROR_HANDLE_DISK_FULL ? UPD_NO_SPACE : OUT_FALLBACK;
  }
  o->map = CreateFileMappingW(o->file, NULL, PAGE_READWRITE, 0, 0, NULL);
  if (!o->map) { out_close(o); return OUT_FALLBACK; }
  o->p = MapViewOfFile(o->map, FILE_MAP_WRITE, 0, 0, (size_t)size);
  if (!o->p) { out_close(o); return OUT_FALLBACK; }
#else
  o->fd = open(path, O_RDWR | O_CREAT | O_TRUNC, 0644);
  if (o->fd < 0) { o->fd = 0; return UPD_IO; }
#if defined(__APPLE__)
  fstore_t fs = {F_ALLOCATEALL, F_PEOFPOSMODE, 0, (off_t)size, 0};
  if (fcntl(o->fd, F_PREALLOCATE, &fs) == -1 || ftruncate(o->fd, (off_t)size) != 0) { out_close(o); return OUT_FALLBACK; }
#else
  int e = posix_fallocate(o->fd, 0, (off_t)size);
  if (e == ENOSPC || e == EDQUOT) { out_close(o); return UPD_NO_SPACE; }
  if (e != 0 || ftruncate(o->fd, (off_t)size) != 0) { out_close(o); return OUT_FALLBACK; }   /* no fallocate here */
#endif
  void *m = mmap(NULL, (size_t)size, PROT_READ | PROT_WRITE, MAP_SHARED, o->fd, 0);
  if (m == MAP_FAILED) { out_close(o); return OUT_FALLBACK; }
  o->p = m;
#endif
  o->len = (size_t)size;
  return UPD_OK;
}

/* Written pages go to disk and leave this process's resident set (the data stays in the system's cache, and the next
 * read of a page faults it back): the mapped old disc and the output never count as the program's memory. */
static void out_trim(UpdOut *o, const UpdMap *old, size_t upto) {
#ifndef _WIN32
  if (upto) { msync(o->p, upto, MS_ASYNC); madvise(o->p, upto, MADV_DONTNEED); }
  if (old->base) madvise(old->base, old->maplen, MADV_DONTNEED);
#else
  (void)o; (void)old; (void)upto;
#endif
}

/* streamed into the map: the patch's frame header said how long the result is. Returns OUT_FALLBACK to let the
 * caller use the write() path (the file was not touched then). */
static int apply_mapped(const UpdMap *old, FILE *in, const uint8_t *first, size_t first_n, long long content,
                        const char *new_path, const char *want_sha1, UpdProgress cb, void *user) {
  UpdOut out; int rc = out_create(&out, new_path, content);
  if (rc != UPD_OK) return rc;
  ZSTD_DCtx *d = ZSTD_createDCtx();
  size_t insz = 1 << 18;
  uint8_t *ib = malloc(insz);
  if (!d || !ib) { rc = UPD_IO; goto end; }
  if (ZSTD_isError(ZSTD_DCtx_setParameter(d, ZSTD_d_windowLogMax, 31)) ||
      ZSTD_isError(ZSTD_DCtx_setParameter(d, ZSTD_d_stableOutBuffer, 1)) ||
      ZSTD_isError(ZSTD_DCtx_refPrefix(d, old->p, old->len))) { rc = UPD_BAD_PATCH; goto end; }
  UpdSha1 sha; upd_sha1_init(&sha);
  size_t hashed = 0, trimmed = 0; int frame_done = 0;
  const size_t TRIM = (size_t)4 << 20; size_t slice_n = 4096;
  memcpy(ib, first, first_n);
  size_t got = first_n;
  ZSTD_outBuffer zout = {out.p, out.len, 0};
  while (got) {
    ZSTD_inBuffer zin = {ib, got, 0};
    while (zin.pos < zin.size) {
      if (frame_done) { rc = UPD_BAD_PATCH; goto end; }
      /* a patch expands 200 times or far more: slices of input sized to the ratio keep each call's output (and so the
       * pages held between two trims) to a few MB */
      ZSTD_inBuffer slice = {ib, zin.pos + slice_n < zin.size ? zin.pos + slice_n : zin.size, zin.pos};
      size_t before = zout.pos;
      size_t r = ZSTD_decompressStream(d, &zout, &slice);
      {   /* the next slice is sized to give about 1 MB of output at the ratio just seen */
        size_t used = slice.pos - zin.pos, made = zout.pos - before;
        slice_n = !made ? 65536 : (size_t)((double)used * (1 << 20) / (double)made);
        if (slice_n < 16) slice_n = 16;
        if (slice_n > 65536) slice_n = 65536;
      }
      if (slice.pos == zin.pos && zout.pos == out.len && r != 0) { rc = UPD_BAD_PATCH; goto end; }   /* no progress */
      zin.pos = slice.pos;
      if (ZSTD_isError(r)) { rc = UPD_BAD_PATCH; goto end; }
      if (zout.pos > hashed) { upd_sha1_update(&sha, out.p + hashed, zout.pos - hashed); hashed = zout.pos; }
      if (zout.pos - trimmed >= TRIM) { out_trim(&out, old, zout.pos); trimmed = zout.pos; }
      if (r == 0) frame_done = 1;
      if (cb && cb(user, (long long)zout.pos, content)) { rc = UPD_CANCELLED; goto end; }
    }
    got = fread(ib, 1, insz, in);
  }
  if (!frame_done || zout.pos != out.len) { rc = UPD_BAD_PATCH; goto end; }
  char hex[41]; upd_sha1_hex(&sha, hex);
  if (strcmp(hex, want_sha1)) { rc = UPD_BAD_HASH; goto end; }
#ifdef _WIN32
  if (!FlushViewOfFile(out.p, 0)) rc = UPD_NO_SPACE;
#else
  if (msync(out.p, out.len, MS_SYNC) != 0) rc = UPD_NO_SPACE;
#endif
end:
  if (d) ZSTD_freeDCtx(d);
  free(ib);
  out_close(&out);
  if (rc != UPD_OK) upd_remove(new_path);
  return rc;
}

int upd_apply(const char *old_path, long long old_off, long long old_size, const char *patch_path,
              const char *new_path, const char *want_sha1, UpdProgress cb, void *user) {
  UpdMap old; int rc = map_open(&old, old_path, old_off, old_size);
  if (rc) return rc;
  FILE *in = u_fopen(patch_path, "rb"), *out = NULL;
  ZSTD_DCtx *d = NULL;
  size_t insz = 1 << 18, outsz = ZSTD_DStreamOutSize();
  uint8_t *ib = malloc(insz), *ob = NULL;
  long long patch_size = upd_file_size(patch_path), read_total = 0, made = 0, content = -1;
  int frame_done = 0;
  if (!in || !ib) { rc = UPD_IO; goto end; }
  size_t got = fread(ib, 1, insz, in);
  if (got == 0) { rc = UPD_BAD_PATCH; goto end; }
  {
    unsigned long long cs = ZSTD_getFrameContentSize(ib, got);
    if (cs != ZSTD_CONTENTSIZE_UNKNOWN && cs != ZSTD_CONTENTSIZE_ERROR) content = (long long)cs;
  }
  if (content > 0) {   /* the usual way: decode into the mapped output file */
    rc = apply_mapped(&old, in, ib, got, content, new_path, want_sha1, cb, user);
    if (rc != OUT_FALLBACK) goto end;
    rc = UPD_OK;
  }
  /* the fallback: the decoder keeps its own window (a disc of RAM) and the output is written with fwrite */
  ob = malloc(outsz); out = u_fopen(new_path, "wb"); d = ZSTD_createDCtx();
  if (!out || !d || !ob) { rc = UPD_IO; goto end; }
  /* the patch was made with a window as big as the disc (zstd --long=31): allow it */
  if (ZSTD_isError(ZSTD_DCtx_setParameter(d, ZSTD_d_windowLogMax, 31)) || ZSTD_isError(ZSTD_DCtx_refPrefix(d, old.p, old.len))) {
    rc = UPD_BAD_PATCH; goto end;
  }
  UpdSha1 sha; upd_sha1_init(&sha);
  rewind(in);
  for (;;) {
    got = fread(ib, 1, insz, in);
    if (got == 0) break;
    read_total += (long long)got;
    ZSTD_inBuffer zin = {ib, got, 0};
    while (zin.pos < zin.size) {
      if (frame_done) { rc = UPD_BAD_PATCH; goto end; }   /* more after the frame: not a patch we made */
      ZSTD_outBuffer zout = {ob, outsz, 0};
      size_t r = ZSTD_decompressStream(d, &zout, &zin);
      if (ZSTD_isError(r)) { rc = UPD_BAD_PATCH; goto end; }
      if (zout.pos) {
        upd_sha1_update(&sha, ob, zout.pos);
        if (fwrite(ob, 1, zout.pos, out) != zout.pos) { rc = UPD_NO_SPACE; goto end; }
        made += (long long)zout.pos;
      }
      if (r == 0) frame_done = 1;
      if (cb && cb(user, content > 0 ? made : read_total, content > 0 ? content : patch_size)) { rc = UPD_CANCELLED; goto end; }
    }
  }
  if (!frame_done) { rc = UPD_BAD_PATCH; goto end; }
  if (fclose(out) != 0) { out = NULL; rc = UPD_NO_SPACE; goto end; }
  out = NULL;
  char hex[41]; upd_sha1_hex(&sha, hex);
  if (strcmp(hex, want_sha1)) rc = UPD_BAD_HASH;
end:
  if (in) fclose(in);
  if (out) fclose(out);
  if (d) ZSTD_freeDCtx(d);
  free(ib); free(ob);
  map_close(&old);
  if (rc != UPD_OK) upd_remove(new_path);
  return rc;
}

/* ---- the cue ---- */
int upd_cue_bin(const char *cue_path, char *bin, size_t n) {
  FILE *f = u_fopen(cue_path, "rb");
  char line[1024];
  if (!f) return UPD_IO;
  int rc = UPD_IO;
  while (fgets(line, sizeof line, f)) {
    char *p = line + strspn(line, " \t");
    if (toupper((unsigned char)p[0]) != 'F' || toupper((unsigned char)p[1]) != 'I' || toupper((unsigned char)p[2]) != 'L' ||
        toupper((unsigned char)p[3]) != 'E' || (p[4] != ' ' && p[4] != '\t')) continue;
    p += 4; p += strspn(p, " \t");
    char name[512]; size_t k = 0;
    if (*p == '"') { for (p++; *p && *p != '"' && k < sizeof name - 1; p++) name[k++] = *p; }
    else { for (; *p && !isspace((unsigned char)*p) && k < sizeof name - 1; p++) name[k++] = *p; }
    name[k] = 0;
    if (!k) break;
    const char *s1 = strrchr(cue_path, '/'), *s2 = strrchr(cue_path, '\\');
    const char *s = s1 > s2 ? s1 : s2;
    int w = snprintf(bin, n, "%.*s%s", s ? (int)(s - cue_path + 1) : 0, cue_path, name);
    rc = w > 0 && (size_t)w < n ? UPD_OK : UPD_IO;
    break;
  }
  fclose(f);
  return rc;
}
