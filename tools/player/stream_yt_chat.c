#include "stream_yt.h"
#include "sjson.h"
#include <stdio.h>
#include <string.h>
#include <ctype.h>

/* ---- the pure part ---- */
int yt_parse_chat(const char *json, int first, YtSink sink, char *nextpage, size_t np, int *poll_ms) {
  double d;
  if (nextpage && np) { nextpage[0] = 0; sj_str(json, "nextPageToken", nextpage, np); }
  if (poll_ms) *poll_ms = sj_num(json, "pollingIntervalMillis", &d) ? 0 : (int)d;
  int n = sj_count(json, "items");
  if (n < 0) return -1;
  if (first) return 0;
  int handled = 0;
  for (int i = 0; i < n; i++) {
    char p[64], type[40], text[300], who[100], dn[40];
    snprintf(p, sizeof p, "items.%d.snippet.type", i);
    if (sj_str(json, p, type, sizeof type)) continue;
    if (!strcmp(type, "superChatEvent") || !strcmp(type, "superStickerEvent")) {   /* a paid message */
      double micros; char who2[100];
      snprintf(p, sizeof p, "items.%d.snippet.%s.amountMicros", i, type[5] == 'C' ? "superChatDetails" : "superStickerDetails");
      if (sj_num(json, p, &micros)) continue;
      snprintf(p, sizeof p, "items.%d.authorDetails.channelId", i);
      if (sj_str(json, p, who2, sizeof who2)) continue;
      snprintf(p, sizeof p, "items.%d.authorDetails.displayName", i);
      if (!sj_str(json, p, dn, sizeof dn)) { size_t l = strlen(who2); if (l + 2 + strlen(dn) < sizeof who2) snprintf(who2 + l, sizeof who2 - l, "\x1f%s", dn); }
      if (sink) sink("youtube", who2, "$money", (int)(micros / 10000.0));   /* hundredths of the viewer's currency */
      handled++; continue;
    }
    if (strcmp(type, "textMessageEvent")) continue;
    snprintf(p, sizeof p, "items.%d.snippet.textMessageDetails.messageText", i);
    if (sj_str(json, p, text, sizeof text)) continue;
    snprintf(p, sizeof p, "items.%d.authorDetails.channelId", i);
    if (sj_str(json, p, who, sizeof who)) continue;
    const char *t = text; while (*t == ' ') t++;
    if (*t == '!') t++;
    char id[2] = { t[0], 0 };   /* a vote: just 1, 2 or 3; chat does nothing else */
    if (id[0] < '1' || id[0] > '3') continue;
    { const char *r = t + 1; while (*r == ' ') r++; if (*r) continue; }
    snprintf(p, sizeof p, "items.%d.authorDetails.displayName", i);
    if (!sj_str(json, p, dn, sizeof dn)) { size_t l = strlen(who); if (l + 2 + strlen(dn) < sizeof who) snprintf(who + l, sizeof who - l, "\x1f%s", dn); }
    if (sink) sink("youtube", who, id, 0);
    handled++;
  }
  return handled;
}

