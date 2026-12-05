#include "stream_twitch.h"
#include <stdio.h>
#include <string.h>
static int bad, calls; static char who[40], idd[24];
static const char *sink(const char *p, const char *u, const char *id, int a) { (void)p; (void)a; calls++; snprintf(who, 40, "%s", u); snprintf(idd, 24, "%s", id); return "ok"; }
#define CHK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); bad++; } } while (0)
int main(void) {
  char pong[100];
  const char *m = "@badge-info=;color=#FF0000;display-name=Ana;user-id=4242;mod=0 :ana!ana@ana.tmi.twitch.tv PRIVMSG #chan :!2\r\n"
                  "@user-id=1 :bob!bob@bob.tmi.twitch.tv PRIVMSG #chan :hello\r\n"
                  ":tmi.twitch.tv 001 justinfan1 :Welcome\r\n";
  CHK(tw_parse(m, sink, pong, sizeof pong) == 1 && !strcmp(who, "4242\x1f" "Ana") && !strcmp(idd, "2") && !pong[0]);
  CHK(tw_parse("@user-id=5 :e!e@e PRIVMSG #c :!hunger\r\n:e!e@e PRIVMSG #c :1 2\r\n", sink, pong, sizeof pong) == 0);
  CHK(tw_parse("PING :tmi.twitch.tv\r\n", sink, pong, sizeof pong) == 0 && !strcmp(pong, "PONG :tmi.twitch.tv"));
  calls = 0;
  CHK(tw_parse(":cy!cy@cy.tmi.twitch.tv PRIVMSG #c :3\r\n", sink, pong, sizeof pong) == 1 && !strcmp(who, "cy"));
  CHK(tw_parse("@user-id=9 :d!d@d PRIVMSG #c :\x01" "ACTION 1\x01\r\n", sink, pong, sizeof pong) == 0);
  printf(bad ? "FAILED\n" : "stream_twitch ok\n"); return bad;
}
