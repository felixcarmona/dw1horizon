#include "stream_twitch.h"
#include <stdio.h>
#include <string.h>
#include <ctype.h>

int tw_parse(const char *text, YtSink sink, char *pong, size_t pn) {
  int handled = 0;
  if (pong && pn) pong[0] = 0;
  const char *l = text;
  while (*l) {
    const char *e = strstr(l, "\r\n"); size_t n = e ? (size_t)(e - l) : strlen(l);
    char line[1200]; if (n >= sizeof line) n = sizeof line - 1;
    memcpy(line, l, n); line[n] = 0;
    l += e ? n + 2 : n;
    if (!strncmp(line, "PING", 4)) { if (pong && pn) snprintf(pong, pn, "PONG%s", line + 4); continue; }
    char *tags = NULL, *p = line;
    if (*p == '@') { tags = p + 1; p = strchr(p, ' '); if (!p) continue; *p++ = 0; }
    char *cmd = strstr(p, " PRIVMSG ");
    if (!cmd) continue;
    char *msg = strstr(cmd, " :");
    if (!msg) continue;
    msg += 2;
    if (!strncmp(msg, "\x01" "ACTION", 7)) continue;
    char uid[80] = "";
    if (tags) {
      const char *u = strstr(tags, "user-id=");
      if (u && (u == tags || u[-1] == ';')) { u += 8; size_t k = strcspn(u, ";"); if (k >= sizeof uid) k = sizeof uid - 1; memcpy(uid, u, k); uid[k] = 0; }
    }
    if (!uid[0] && p[0] == ':') {   /* no tags: the nick */
      size_t k = strcspn(p + 1, "!"); if (k >= sizeof uid) k = sizeof uid - 1; memcpy(uid, p + 1, k); uid[k] = 0;
    }
    if (!uid[0]) continue;
    if (tags) {   /* display-name rides after a separator, only for the overlay */
      const char *u = strstr(tags, "display-name=");
      if (u && (u == tags || u[-1] == ';')) { u += 13; size_t k = strcspn(u, ";"), l = strlen(uid); if (k > 30) k = 30; if (l + 2 + k < sizeof uid) { uid[l] = 0x1f; memcpy(uid + l + 1, u, k); uid[l + 1 + k] = 0; } }
    }
    while (*msg == ' ') msg++;
    if (*msg == '!') msg++;
    char id[2] = { msg[0], 0 };   /* a vote: just 1, 2 or 3; chat does nothing else */
    if (id[0] < '1' || id[0] > '3') continue;
    { const char *r = msg + 1; while (*r == ' ') r++; if (*r) continue; }
    if (sink) sink("twitch", uid, id, 0);
    handled++;
  }
  return handled;
}
