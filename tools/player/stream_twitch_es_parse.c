#include "stream_twitch_es.h"
#include "sjson.h"
#include <stdio.h>
#include <string.h>
#include <ctype.h>

static TesRedemption last_red;
const TesRedemption *tes_last_redemption(void) { return last_red.valid ? &last_red : NULL; }
void tes_clear_redemption(void) { last_red.valid = 0; }
int tes_parse(const char *json, YtSink sink, char *session, size_t sn) {
  char mt[40], type[80];
  if (sj_str(json, "metadata.message_type", mt, sizeof mt)) return 0;
  if (!strcmp(mt, "session_welcome")) { return sj_str(json, "payload.session.id", session, sn) ? 0 : 1; }
  if (!strcmp(mt, "session_reconnect")) return 2;
  if (strcmp(mt, "notification")) return 0;
  if (sj_str(json, "payload.subscription.type", type, sizeof type)) return 0;
  char uid[80], nm[32]; double bits;
  if (!strcmp(type, "channel.cheer")) {
    char anon[8] = "";
    sj_str(json, "payload.event.is_anonymous", anon, sizeof anon);
    if (sj_num(json, "payload.event.bits", &bits)) return 0;
    if (sj_str(json, "payload.event.user_id", uid, sizeof uid) || !strcmp(anon, "true")) snprintf(uid, sizeof uid, "anon");
    if (strcmp(uid, "anon") && !sj_str(json, "payload.event.user_name", nm, sizeof nm)) { size_t l = strlen(uid); snprintf(uid + l, sizeof uid - l, "\x1f%s", nm); }
    if (sink) sink("twitch", uid, "$bits", (int)bits);
    return 3;
  }
  if (!strcmp(type, "channel.channel_points_custom_reward_redemption.add")) {
    char title[80], id[24]; const char *t = title; size_t k = 0;
    if (sj_str(json, "payload.event.reward.title", title, sizeof title) || sj_str(json, "payload.event.user_id", uid, sizeof uid)) return 0;
    while (*t == ' ' || *t == '!') t++;
    for (; *t && !isspace((unsigned char)*t) && k + 1 < sizeof id; t++) id[k++] = (char)tolower((unsigned char)*t);
    id[k] = 0;
    if (!k) return 0;
    if (!sj_str(json, "payload.event.user_name", nm, sizeof nm)) { size_t l = strlen(uid); snprintf(uid + l, sizeof uid - l, "\x1f%s", nm); }
    if (sink) {
      const char *rp = sink("twitchpts", uid, id, 0);   /* paid: may fire a bad effect */
      last_red.valid = 1; snprintf(last_red.reply, sizeof last_red.reply, "%s", rp ? rp : "");
      last_red.id[0] = last_red.reward[0] = 0;
      sj_str(json, "payload.event.id", last_red.id, sizeof last_red.id);
      sj_str(json, "payload.event.reward.id", last_red.reward, sizeof last_red.reward);
    }
    return 3;
  }
  return 0;
}
