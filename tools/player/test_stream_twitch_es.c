#include "stream_twitch_es.h"
#include <stdio.h>
#include <string.h>
static int bad, calls, amt; static char who[40], idd[24];
static const char *sink(const char *p, const char *u, const char *id, int a) { (void)p; calls++; amt = a; snprintf(who, 40, "%s", u); snprintf(idd, 24, "%s", id); return "ok"; }
#define CHK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); bad++; } } while (0)
int main(void) {
  char ses[64] = "";
  CHK(tes_parse("{\"metadata\":{\"message_type\":\"session_welcome\"},\"payload\":{\"session\":{\"id\":\"AQo\",\"keepalive_timeout_seconds\":10}}}", sink, ses, sizeof ses) == 1 && !strcmp(ses, "AQo"));
  CHK(tes_parse("{\"metadata\":{\"message_type\":\"session_keepalive\"},\"payload\":{}}", sink, ses, sizeof ses) == 0);
  CHK(tes_parse("{\"metadata\":{\"message_type\":\"session_reconnect\"},\"payload\":{}}", sink, ses, sizeof ses) == 2);
  CHK(tes_parse("{\"metadata\":{\"message_type\":\"notification\"},\"payload\":{\"subscription\":{\"type\":\"channel.cheer\"},\"event\":{\"user_id\":\"55\",\"user_name\":\"Cat\",\"is_anonymous\":false,\"bits\":250}}}", sink, ses, sizeof ses) == 3);
  CHK(!strcmp(idd, "$bits") && amt == 250 && !strcmp(who, "55\x1f" "Cat"));
  CHK(tes_parse("{\"metadata\":{\"message_type\":\"notification\"},\"payload\":{\"subscription\":{\"type\":\"channel.channel_points_custom_reward_redemption.add\"},\"event\":{\"user_id\":\"66\",\"reward\":{\"title\":\"!Feast now\",\"cost\":100}}}}", sink, ses, sizeof ses) == 3);
  CHK(!strcmp(idd, "feast") && !strcmp(who, "66"));
  printf(bad ? "FAILED\n" : "stream_twitch_es ok\n"); return bad;
}
