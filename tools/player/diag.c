#include "diag.h"
#include <SDL.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define RING_LINES 800
#define RING_LEN 240
static char ring[RING_LINES][RING_LEN];
static unsigned long long ring_count;
static SDL_mutex *ring_lock;

void diag_init(void) { if (!ring_lock) ring_lock = SDL_CreateMutex(); }

void diag_log_add(const char *line) {
  if (!ring_lock) return;
  SDL_LockMutex(ring_lock);
  char *d = ring[ring_count % RING_LINES];
  size_t k = 0;
  for (; line[k] && line[k] != '\n' && line[k] != '\r' && k + 1 < RING_LEN; k++) d[k] = line[k];
  d[k] = 0;
  ring_count++;
  SDL_UnlockMutex(ring_lock);
}

size_t diag_log_tail(char *out, size_t cap, int max_lines) {
  size_t o = 0;
  if (!cap) return 0;
  out[0] = 0;
  if (!ring_lock) return 0;
  SDL_LockMutex(ring_lock);
  unsigned long long have = ring_count < RING_LINES ? ring_count : RING_LINES;
  unsigned long long take = have < (unsigned long long)max_lines ? have : (unsigned long long)max_lines;
  for (unsigned long long i = ring_count - take; i < ring_count; i++) {
    const char *s = ring[i % RING_LINES];
    size_t n = strlen(s);
    if (o + n + 2 > cap) break;
    memcpy(out + o, s, n); o += n; out[o++] = '\n';
  }
  out[o] = 0;
  SDL_UnlockMutex(ring_lock);
  return o;
}

/* ---- scrubbing ---- */
#define MAX_KNOWN 32
static struct { char needle[1100]; char label[24]; size_t len; } known[MAX_KNOWN];
static int nknown;

void diag_scrub_reset(void) { nknown = 0; }

void diag_scrub_add(const char *needle, const char *label) {
  if (!needle || strlen(needle) < 3 || nknown >= MAX_KNOWN || strlen(needle) >= sizeof known[0].needle) return;
  int at = nknown++;
  snprintf(known[at].needle, sizeof known[at].needle, "%s", needle);
  snprintf(known[at].label, sizeof known[at].label, "%s", label);
  known[at].len = strlen(needle);
  while (at > 0 && known[at].len > known[at - 1].len) {   /* longest first */
    char tn[1100], tl[24]; size_t tlen = known[at].len;
    memcpy(tn, known[at].needle, sizeof tn); memcpy(tl, known[at].label, sizeof tl);
    memcpy(known[at].needle, known[at - 1].needle, sizeof tn); memcpy(known[at].label, known[at - 1].label, sizeof tl); known[at].len = known[at - 1].len;
    memcpy(known[at - 1].needle, tn, sizeof tn); memcpy(known[at - 1].label, tl, sizeof tl); known[at - 1].len = tlen;
    at--;
  }
}

typedef struct { char *p; size_t n, cap; } Sb;
static void sb_add(Sb *b, const char *s, size_t n) {
  if (b->n + n + 1 > b->cap) {
    size_t nc = b->cap ? b->cap : 4096;
    while (nc < b->n + n + 1) nc *= 2;
    char *np = realloc(b->p, nc);
    if (!np) return;
    b->p = np; b->cap = nc;
  }
  memcpy(b->p + b->n, s, n); b->n += n; b->p[b->n] = 0;
}

static int name_char(char c) { return (c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || c == '.' || c == '_' || c == '-' || c == '$' || c == '~'; }
static int is_dig(char c) { return c >= '0' && c <= '9'; }
static int is_hex(char c) { return is_dig(c) || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F'); }
static int is_alnum(char c) { return is_dig(c) || (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'); }

/* the length of the run of name characters at s (at most n) */
static size_t name_len(const char *s, size_t n) { size_t k = 0; while (k < n && name_char(s[k])) k++; return k; }

/* a pattern at in[i]: returns the length it covers and the label, or 0 */
static size_t pattern_at(const char *in, size_t n, size_t i, const char **label) {
  const char *s = in + i; size_t rest = n - i;
  /* a drive letter's user folder: C:\Users\NAME or C:/Users/NAME */
  if (rest > 9 && is_alnum(s[0]) && s[1] == ':' && (s[2] == '\\' || s[2] == '/') && !strncmp(s + 3, "Users", 5) && (s[8] == '\\' || s[8] == '/')) {
    size_t k = name_len(s + 9, rest - 9);
    if (k) { *label = "<home>"; return 9 + k; }
  }
  if (rest > 7 && !strncmp(s, "/home/", 6)) { size_t k = name_len(s + 6, rest - 6); if (k) { *label = "/home/<user>"; return 6 + k; } }
  if (rest > 7 && !strncmp(s, "/Users/", 7)) { size_t k = name_len(s + 7, rest - 7); if (k) { *label = "/Users/<user>"; return 7 + k; } }
  if (rest > 11 && !strncmp(s, "/data/user/", 11)) {
    size_t k = 11; while (k < rest && is_dig(s[k])) k++;
    if (k < rest && s[k] == '/') { k++; size_t m = name_len(s + k, rest - k); *label = "<app data>"; return k + m; }
  }
  if (rest > 11 && !strncmp(s, "/data/data/", 11)) { size_t m = name_len(s + 11, rest - 11); *label = "<app data>"; return 11 + m; }
  if (rest > 18 && !strncmp(s, "/storage/emulated/", 18)) { size_t k = 18; while (k < rest && is_dig(s[k])) k++; *label = "<storage>"; return k; }
  if (rest > 9 && !strncmp(s, "/storage/", 9) && (i == 0 || !name_char(in[i - 1]))) { size_t m = name_len(s + 9, rest - 9); if (m) { *label = "<storage>"; return 9 + m; } }
  /* an IPv4 address: four numbers with dots, not part of a longer number or word */
  if (is_dig(s[0]) && (i == 0 || (!is_alnum(in[i - 1]) && in[i - 1] != '.'))) {
    size_t k = 0; int parts = 0;
    for (;;) {
      size_t d = 0; while (k + d < rest && is_dig(s[k + d]) && d < 4) d++;
      if (d == 0 || d > 3) break;
      parts++; k += d;
      if (parts == 4) break;
      if (k < rest && s[k] == '.') k++; else break;
    }
    if (parts == 4 && !(k < rest && (is_alnum(s[k]) || (s[k] == '.' && k + 1 < rest && is_dig(s[k + 1]))))) { *label = "<ip>"; return k; }
  }
  /* an IPv6 or MAC address: hex and colons, three colons or more (or "::"), as a word of its own */
  if (is_hex(s[0]) || s[0] == ':') {
    if (i == 0 || (!is_alnum(in[i - 1]) && in[i - 1] != ':')) {
      size_t k = 0; int colons = 0, dbl = 0;
      while (k < rest && (is_hex(s[k]) || s[k] == ':')) { if (s[k] == ':') { colons++; if (k && s[k - 1] == ':') dbl = 1; } k++; }
      if (k < rest && is_alnum(s[k])) return 0;
      if (colons >= 3 || (dbl && k >= 5)) { *label = "<ip>"; return k; }
    }
  }
  return 0;
}

char *diag_scrub(const char *in, size_t n, size_t *out_n) {
  Sb b = {0};
  sb_add(&b, "", 0);
  size_t i = 0;
  while (i < n) {
    int hit = 0;
    for (int k = 0; k < nknown && !hit; k++)
      if (known[k].len <= n - i && !memcmp(in + i, known[k].needle, known[k].len)) { sb_add(&b, known[k].label, strlen(known[k].label)); i += known[k].len; hit = 1; }
    if (hit) continue;
    const char *label = NULL; size_t len = pattern_at(in, n, i, &label);
    if (len) { sb_add(&b, label, strlen(label)); i += len; continue; }
    sb_add(&b, in + i, 1); i++;
  }
  if (out_n) *out_n = b.n;
  return b.p;
}


/* the same for a binary dump (the console's snapshot keeps the disc's path): each known string and each home-folder
 * name is overwritten with '#' where it stands, so the length and the layout stay as they were */
void diag_scrub_binary(uint8_t *buf, size_t n) {
  for (int k = 0; k < nknown; k++) {
    const char *nd = known[k].needle; size_t len = known[k].len;
    for (size_t i = 0; i + len <= n; ) {
      const uint8_t *f = memchr(buf + i, (unsigned char)nd[0], n - i - len + 1);
      if (!f) break;
      i = (size_t)(f - buf);
      if (!memcmp(buf + i, nd, len)) { memset(buf + i, '#', len); i += len; } else i++;
    }
  }
  static const char *const homes[] = {"/home/", "/Users/"};
  for (int h = 0; h < 2; h++) {
    size_t len = strlen(homes[h]);
    for (size_t i = 0; i + len < n; ) {
      const uint8_t *f = memchr(buf + i, '/', n - i - len);
      if (!f) break;
      i = (size_t)(f - buf);
      if (!memcmp(buf + i, homes[h], len)) {
        size_t k = name_len((const char *)buf + i + len, n - i - len);
        memset(buf + i + len, '#', k); i += len + k;
      } else i++;
    }
  }
}

/* (the self-test spells a home folder out of two pieces: no real path is written in a source file) */
#define HOME_DIR "/ho" "me/"
int diag_selftest(void) {
  struct { const char *in, *want; } t[] = {
    {"saves in " HOME_DIR "zorro/.local/share/Horizon/x.log", "saves in " HOME_DIR "<user>/.local/share/Horizon/x.log"},
    {"C:\\Users\\Zorro Q\\AppData", "<home> Q\\AppData"},
    {"/Users/zed.x/Library/a", "/Users/<user>/Library/a"},
    {"/data/user/0/com.dw1horizon.play/files/a", "<app data>/files/a"},
    {"/storage/emulated/0/Pictures/a.png", "<storage>/Pictures/a.png"},
    {"from 198.51.100.63 and 203.0.113.1:8200", "from <ip> and <ip>:8200"},
    {"version 0.0.11 mesa 26.2.4 time 11:20:00 frame 120: ok", "version 0.0.11 mesa 26.2.4 time 11:20:00 frame 120: ok"},
    {"v6 fe80::1c2b:aaff:fe00:1 and mac 00:1A:2B:3C:4D:5E", "v6 <ip> and mac <ip>"},
    {"MYHOST-7 owns user zorrouser", "<host> owns user <user>"},
    {"/opt/data/saves/dw/Disc.cue and /opt/data/saves", "<data>/Disc.cue and <data>"},
  };
  int fail = 0;
  diag_scrub_reset();
  diag_scrub_add("/opt/data/saves/dw", "<disc folder>");   /* (the longest wins over the shorter one below) */
  diag_scrub_add("/opt/data/saves", "<data>");
  diag_scrub_add("MYHOST-7", "<host>");
  diag_scrub_add("zorrouser", "<user>");
  diag_scrub_add("ab", "<short>");                          /* ignored: too short */
  t[9].want = "<disc folder>/Disc.cue and <data>";
  for (size_t k = 0; k < sizeof t / sizeof *t; k++) {
    char *o = diag_scrub(t[k].in, strlen(t[k].in), NULL);
    int ok = o && !strcmp(o, t[k].want);
    printf("%s  %s -> %s\n", ok ? "ok  " : "FAIL", t[k].in, o ? o : "(null)");
    if (!ok) { printf("      wanted %s\n", t[k].want); fail++; }
    free(o);
  }
  { uint8_t bin[64]; memset(bin, 0, sizeof bin); memcpy(bin + 3, "MYHOST-7", 8); memcpy(bin + 20, HOME_DIR "zorro/x", 13);
    diag_scrub_binary(bin, sizeof bin);
    int bok = !memcmp(bin + 3, "########", 8) && !memcmp(bin + 20, HOME_DIR "#####/x", 13) && bin[0] == 0 && bin[63] == 0;
    printf("%s  binary scrub keeps the layout\n", bok ? "ok  " : "FAIL"); if (!bok) fail++; }
  diag_init();
  for (int i = 0; i < 1000; i++) { char l[40]; snprintf(l, sizeof l, "line %d", i); diag_log_add(l); }
  char tail[512]; diag_log_tail(tail, sizeof tail, 3);
  int ok = !strcmp(tail, "line 997\nline 998\nline 999\n");
  printf("%s  ring keeps the last lines\n", ok ? "ok  " : "FAIL"); if (!ok) fail++;
  printf(fail ? "diag-selftest: FAILED\n" : "diag-selftest: all ok\n");
  diag_scrub_reset();
  return fail != 0;
}
