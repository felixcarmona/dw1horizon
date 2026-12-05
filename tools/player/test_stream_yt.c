#include "stream_yt.h"
#include <stdio.h>
#include <string.h>
static int bad, calls; static char last[3][64];
static int amt;
static const char *sink(const char *p, const char *u, const char *id, int a) { amt = a; calls++; snprintf(last[0], 64, "%s", p); snprintf(last[1], 64, "%s", u); snprintf(last[2], 64, "%s", id); return "ok"; }
#define CHK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); bad++; } } while (0)
int main(void) {
  const char *j = "{\"kind\":\"youtube#liveChatMessageListResponse\",\"pollingIntervalMillis\":5000,\"nextPageToken\":\"GAS=\","
    "\"items\":[{\"snippet\":{\"type\":\"textMessageEvent\",\"textMessageDetails\":{\"messageText\":\"hola\"}},\"authorDetails\":{\"channelId\":\"UCa\"}},"
    "{\"snippet\":{\"type\":\"textMessageEvent\",\"textMessageDetails\":{\"messageText\":\"  !HUNGER please\"}},\"authorDetails\":{\"channelId\":\"UCb\",\"displayName\":\"Bea\"}},"
    "{\"snippet\":{\"type\":\"superChatEvent\"},\"authorDetails\":{\"channelId\":\"UCc\"}},"
    "{\"snippet\":{\"type\":\"textMessageEvent\",\"textMessageDetails\":{\"messageText\":\"!\"}},\"authorDetails\":{\"channelId\":\"UCd\"}}]}";
  char np[64]; int poll;
  CHK(yt_parse_chat(j, 1, sink, np, sizeof np, &poll) == 0 && calls == 0 && !strcmp(np, "GAS=") && poll == 5000);   /* history skipped */
  CHK(yt_parse_chat(j, 0, sink, np, sizeof np, &poll) == 1 && calls == 1);
  CHK(!strcmp(last[0], "youtube") && !strcmp(last[1], "UCb\x1f" "Bea") && !strcmp(last[2], "hunger"));
  calls = 0;
  CHK(yt_parse_chat("{\"items\":[{\"snippet\":{\"type\":\"superChatEvent\",\"superChatDetails\":{\"amountMicros\":\"5000000\",\"currency\":\"EUR\"}},\"authorDetails\":{\"channelId\":\"UCz\"}}]}", 0, sink, np, sizeof np, &poll) == 1);
  CHK(!strcmp(last[2], "$money") && amt == 500 && !strcmp(last[1], "UCz"));
  CHK(yt_parse_chat("{\"error\":{}}", 0, sink, np, sizeof np, &poll) < 0);
  CHK(yt_parse_chat("{\"items\":[]}", 0, sink, np, sizeof np, &poll) == 0 && poll == 0 && !np[0]);
  printf(bad ? "FAILED\n" : "stream_yt ok\n"); return bad;
}
