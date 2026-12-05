#include "sjson.h"
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

static const char *ws(const char *p) { while (*p == ' ' || *p == '\t' || *p == '\r' || *p == '\n') p++; return p; }

static const char *skip_str(const char *p) {   /* p at the opening quote: after the closing one, NULL if cut */
  for (p++; *p; p++) { if (*p == '\\') { if (!*++p) return NULL; } else if (*p == '"') return p + 1; }
  return NULL;
}

static const char *skip_val(const char *p) {
  p = ws(p);
  if (*p == '"') return skip_str(p);
  if (*p == '{' || *p == '[') {
    char open = *p, close = open == '{' ? '}' : ']';
    p = ws(p + 1);
    if (*p == close) return p + 1;
    for (;;) {
      if (open == '{') { p = ws(p); if (*p != '"') return NULL; p = skip_str(p); if (!p) return NULL; p = ws(p); if (*p != ':') return NULL; p++; }
      p = skip_val(p); if (!p) return NULL;
      p = ws(p);
      if (*p == ',') { p++; continue; }
      if (*p == close) return p + 1;
      return NULL;
    }
  }
  if (!*p) return NULL;
  while (*p && *p != ',' && *p != '}' && *p != ']' && !isspace((unsigned char)*p)) p++;
  return p;
}

/* does the string at p (a quote) equal key (raw, no unescaping: keys are plain ASCII) */
static int key_is(const char *p, const char *k, size_t kl) {
  return !strncmp(p + 1, k, kl) && p[1 + kl] == '"';
}

const char *sj_find(const char *json, const char *path) {
  const char *p = ws(json ? json : "");
  while (path && *path) {
    const char *dot = strchr(path, '.'); size_t kl = dot ? (size_t)(dot - path) : strlen(path);
    if (*p == '{') {
      p = ws(p + 1); const char *hit = NULL;
      while (*p == '"') {
        const char *ks = p; p = skip_str(p); if (!p) return NULL;
        p = ws(p); if (*p != ':') return NULL; p = ws(p + 1);
        if (key_is(ks, path, kl)) { hit = p; break; }
        p = skip_val(p); if (!p) return NULL;
        p = ws(p); if (*p == ',') p = ws(p + 1); else break;
      }
      if (!hit) return NULL;
      p = hit;
    } else if (*p == '[') {
      char *e; long idx = strtol(path, &e, 10);
      if (e != path + kl || idx < 0) return NULL;
      p = ws(p + 1); long i = 0;
      while (*p && *p != ']') {
        if (i == idx) break;
        p = skip_val(p); if (!p) return NULL;
        p = ws(p); if (*p == ',') p = ws(p + 1); else return NULL;
        i++;
      }
      if (i != idx || *p == ']' || !*p) return NULL;
    } else return NULL;
    path = dot ? dot + 1 : path + kl;
  }
  return *p ? p : NULL;
}

static size_t put_utf8(unsigned c, char *o) {
  if (c < 0x80) { o[0] = (char)c; return 1; }
  if (c < 0x800) { o[0] = (char)(0xC0 | c >> 6); o[1] = (char)(0x80 | (c & 63)); return 2; }
  if (c < 0x10000) { o[0] = (char)(0xE0 | c >> 12); o[1] = (char)(0x80 | ((c >> 6) & 63)); o[2] = (char)(0x80 | (c & 63)); return 3; }
  o[0] = (char)(0xF0 | c >> 18); o[1] = (char)(0x80 | ((c >> 12) & 63)); o[2] = (char)(0x80 | ((c >> 6) & 63)); o[3] = (char)(0x80 | (c & 63)); return 4;
}
static int hex4(const char *p, unsigned *v) {
  unsigned r = 0;
  for (int i = 0; i < 4; i++) { if (!isxdigit((unsigned char)p[i])) return -1; r = r << 4 | (unsigned)(isdigit((unsigned char)p[i]) ? p[i] - '0' : (tolower(p[i]) - 'a' + 10)); }
  *v = r; return 0;
}

int sj_str(const char *json, const char *path, char *out, size_t n) {
  if (!n) return -1;
  out[0] = 0;
  const char *p = sj_find(json, path);
  if (!p) return -1;
  size_t o = 0;
  if (*p != '"') {   /* number, true, false, null */
    if (*p == '{' || *p == '[') return -1;
    while (*p && *p != ',' && *p != '}' && *p != ']' && !isspace((unsigned char)*p) && o + 1 < n) out[o++] = *p++;
    out[o] = 0; return 0;
  }
  for (p++; *p && *p != '"'; p++) {
    char tmp[4]; size_t k = 1; unsigned c = (unsigned char)*p; tmp[0] = *p;
    if (*p == '\\') {
      p++;
      switch (*p) {
        case 'n': tmp[0] = '\n'; break; case 't': tmp[0] = '\t'; break; case 'r': tmp[0] = '\r'; break;
        case 'b': tmp[0] = '\b'; break; case 'f': tmp[0] = '\f'; break;
        case 'u': {
          unsigned u;
          if (hex4(p + 1, &u)) return -1;
          p += 4;
          if (u >= 0xD800 && u < 0xDC00 && p[1] == '\\' && p[2] == 'u') {
            unsigned lo; if (!hex4(p + 3, &lo) && lo >= 0xDC00 && lo < 0xE000) { u = 0x10000 + ((u - 0xD800) << 10) + (lo - 0xDC00); p += 6; }
          }
          char u8[4]; k = put_utf8(u, u8); memcpy(tmp, u8, k); (void)c; break;
        }
        case 0: return -1;
        default: tmp[0] = *p;
      }
    }
    if (o + k >= n) break;
    memcpy(out + o, tmp, k); o += k;
  }
  out[o] = 0; return 0;
}

int sj_num(const char *json, const char *path, double *out) {
  const char *p = sj_find(json, path);
  if (!p) return -1;
  if (*p == '"') p++;
  char *e; double v = strtod(p, &e);
  if (e == p) return -1;
  *out = v; return 0;
}

int sj_count(const char *json, const char *path) {
  const char *p = sj_find(json, path);
  if (!p || *p != '[') return -1;
  p = ws(p + 1); if (*p == ']') return 0;
  int n = 0;
  for (;;) {
    p = skip_val(p); if (!p) return -1; n++;
    p = ws(p); if (*p == ',') { p = ws(p + 1); continue; }
    return *p == ']' ? n : -1;
  }
}
