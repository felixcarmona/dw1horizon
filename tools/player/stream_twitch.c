#include "stream_twitch.h"
#include "online_ws.h"
#include <SDL.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

typedef enum { T_OFF, T_IDLE, T_CONNECTING, T_LIVE, T_ERROR } TwState;
static SDL_Thread *thr; static SDL_mutex *mu;
static volatile int stop_flag, changed;
static TwState state = T_OFF;
static char file[1300], channel[40], message[120];
static YtSink sink_; static void (*logf_)(const char *);

static void set_state(TwState s, const char *m) { SDL_LockMutex(mu); state = s; snprintf(message, sizeof message, "%s", m); SDL_UnlockMutex(mu); }
static int name_ok(const char *n) {
  size_t k = strlen(n); if (k < 1 || k > 25) return 0;
  for (; *n; n++) if (!isalnum((unsigned char)*n) && *n != '_') return 0;
  return 1;
}
static void save(void) { FILE *f = fopen(file, "wb"); if (f) { fprintf(f, "%s\n", channel); fclose(f); } }

static int worker(void *unused) {
  (void)unused;
  uint8_t buf[OWS_MAX_MESSAGE + 1];
  OwsConn *c = NULL; uint64_t retry = 0;
  FILE *f = fopen(file, "rb");
  if (f) { char b[40] = ""; if (fgets(b, sizeof b, f)) { b[strcspn(b, "\r\n")] = 0; if (name_ok(b)) { SDL_LockMutex(mu); snprintf(channel, sizeof channel, "%s", b); SDL_UnlockMutex(mu); } } fclose(f); }
  set_state(channel[0] ? T_CONNECTING : T_IDLE, channel[0] ? "Connecting" : "Type your Twitch channel name");
  while (!stop_flag) {
    if (changed) { changed = 0; if (c) { ows_close(c, 1000); c = NULL; } retry = 0; if (!channel[0]) set_state(T_IDLE, "Type your Twitch channel name"); }
    if (!channel[0]) { SDL_Delay(200); continue; }
    if (!c) {
      if (SDL_GetTicks64() < retry) { SDL_Delay(200); continue; }
      char err[160]; set_state(T_CONNECTING, "Connecting");
      c = ows_connect("wss://irc-ws.chat.twitch.tv:443", NULL, 10000, err, sizeof err);
      if (!c) { set_state(T_ERROR, err); retry = SDL_GetTicks64() + 30000; continue; }
      ows_want_text(c, 1);
      char hello[200]; uint8_t r[2]; ows_random(r, 2);
      snprintf(hello, sizeof hello, "PASS SCHMOOPIIE");  ows_send_text(c, hello);
      snprintf(hello, sizeof hello, "NICK justinfan%u", 10000u + (r[0] << 8 | r[1]) % 80000u); ows_send_text(c, hello);
      ows_send_text(c, "CAP REQ :twitch.tv/tags");
      snprintf(hello, sizeof hello, "JOIN #%s", channel); for (char *p = hello + 6; *p; p++) *p = (char)tolower((unsigned char)*p);
      ows_send_text(c, hello);
      set_state(T_LIVE, "Reading the chat"); if (logf_) logf_("stream: twitch chat joined");
      continue;
    }
    int n = ows_recv(c, buf, sizeof buf - 1, 1000);
    if (n < 0) { ows_close(c, 1001); c = NULL; set_state(T_ERROR, "Connection lost: trying again"); retry = SDL_GetTicks64() + 5000; continue; }
    if (n > 0) {
      buf[n] = 0; char pong[200];
      tw_parse((const char *)buf, sink_, pong, sizeof pong);
      if (pong[0]) ows_send_text(c, pong);
    }
  }
  if (c) ows_close(c, 1000);
  return 0;
}

void tw_start(const char *channel_file, YtSink sink, void (*log)(const char *)) {
  if (thr) return;
  snprintf(file, sizeof file, "%s", channel_file); sink_ = sink; logf_ = log;
  if (!mu) mu = SDL_CreateMutex();
  stop_flag = 0; thr = SDL_CreateThread(worker, "stream-twitch", NULL);
}
void tw_stop(void) { if (!thr) return; stop_flag = 1; SDL_WaitThread(thr, NULL); thr = NULL; state = T_OFF; }
int tw_set_channel(const char *name) {
  if (!thr) return -1;
  if (*name && !name_ok(name)) return -1;
  SDL_LockMutex(mu); snprintf(channel, sizeof channel, "%s", name); SDL_UnlockMutex(mu);
  save(); changed = 1; return 0;
}
void tw_status_json(char *out, size_t n) {
  static const char *names[] = { "off", "idle", "connecting", "live", "error" };
  if (!mu) { snprintf(out, n, "{\"state\":\"off\",\"channel\":\"\",\"message\":\"\"}"); return; }
  SDL_LockMutex(mu);
  snprintf(out, n, "{\"state\":\"%s\",\"channel\":\"%s\",\"message\":\"%.100s\"}", names[state], channel, message);
  SDL_UnlockMutex(mu);
}
