#include "release_pick.h"
#include <ctype.h>
#include <stdio.h>
#include <string.h>

int rp_version(const char *tag, int v[3]) {
  int used = 0;
  if (!tag || tag[0] != 'v') return -1;
  if (sscanf(tag, "v%d.%d.%d%n", &v[0], &v[1], &v[2], &used) != 3 || tag[used]) return -1;
  return v[0] < 0 || v[1] < 0 || v[2] < 0 ? -1 : 0;
}

/* a JSON string starting at s[0] == '"': its text (unescaped enough for tags and titles) in out; the position after the
 * closing quote, or NULL when the text ends first */
static const char *read_string(const char *s, const char *end, char *out, size_t n) {
  size_t k = 0;
  for (s++; s < end && *s != '"'; s++) {
    if (*s == '\\' && s + 1 < end) s++;
    if (k + 1 < n) out[k++] = *s;
  }
  if (out && n) out[k] = 0;
  return s < end ? s + 1 : NULL;
}

static int contains_withdrawn(const char *name) {
  static const char word[] = "withdrawn";
  for (; *name; name++) {
    size_t i = 0;
    while (word[i] && tolower((unsigned char)name[i]) == word[i]) i++;
    if (!word[i]) return 1;
  }
  return 0;
}

int rp_pick(const char *json, size_t len, char *out, size_t n) {
  const char *p = json, *end = json + len;
  int depth = 0, best[3] = {-1, -1, -1}, found = 0;
  char tag[64] = "", name[256] = "";
  int draft = 0;
  if (!json || !n) return -1;
  while (p < end) {
    char c = *p;
    if (c == '{' || c == '[') {
      depth++;
      if (depth == 2 && c == '{') { tag[0] = name[0] = 0; draft = 0; }   /* a release starts */
      p++;
    } else if (c == '}' || c == ']') {
      if (depth == 2 && c == '}') {   /* a release ends: is it the best so far */
        int v[3];
        if (!draft && !contains_withdrawn(name) && rp_version(tag, v) == 0) {
          int newer = !found;
          for (int i = 0; i < 3 && found; i++) if (v[i] != best[i]) { newer = v[i] > best[i]; break; }
          if (newer) { memcpy(best, v, sizeof best); snprintf(out, n, "%s", tag); found = 1; }
        }
      }
      depth--; p++;
    } else if (c == '"') {
      char word[64];
      const char *after = read_string(p, end, depth == 2 ? word : NULL, depth == 2 ? sizeof word : 0);
      if (!after) break;
      if (depth == 2) {   /* a string followed by ':' is a key of the release (a value never is) */
        const char *q = after;
        while (q < end && isspace((unsigned char)*q)) q++;
        if (q < end && *q == ':') {
          for (q++; q < end && isspace((unsigned char)*q); q++) {}
          if (q < end && *q == '"' && !strcmp(word, "tag_name")) after = read_string(q, end, tag, sizeof tag);
          else if (q < end && *q == '"' && !strcmp(word, "name")) after = read_string(q, end, name, sizeof name);
          else if (q < end && *q == 't' && !strcmp(word, "draft")) draft = 1;
          if (!after) break;
        }
      }
      p = after;
    } else p++;
  }
  return found ? 0 : -1;
}
