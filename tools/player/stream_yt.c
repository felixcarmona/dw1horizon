#include "stream_yt.h"
#include "online_ws.h"
#include "sjson.h"
#include <SDL.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#ifndef _WIN32
#include <sys/stat.h>
#endif

/* the two addresses: Google's. A test build (-DHORIZON_STREAM_TEST_BASE=\"http://127.0.0.1:PORT\") points both at a fake server. */
#ifdef HORIZON_STREAM_TEST_BASE
#define YT_OAUTH HORIZON_STREAM_TEST_BASE
#define YT_API HORIZON_STREAM_TEST_BASE
#else
#define YT_OAUTH "https://oauth2.googleapis.com"
#define YT_API "https://www.googleapis.com"
#endif
#ifdef HORIZON_STREAM_TEST_BASE
#define YT_POLL_MIN 1000
#else
#define YT_POLL_MIN 15000
#endif
#define YT_SCOPE "https://www.googleapis.com/auth/youtube.readonly"
#define YT_POLL_MIN_MS YT_POLL_MIN     /* the quota: liveChatMessages.list costs 5 of the project's 10 000 units a day */
#ifdef HORIZON_STREAM_TEST_BASE
#define YT_FIND_MS 2000
#else
#define YT_FIND_MS 90000         /* looking for a live broadcast: 1 unit each */
#endif

typedef enum { S_OFF, S_IDLE, S_CODE, S_LINKED, S_LIVE, S_ERROR } YtState;

static SDL_Thread *thr;
static SDL_mutex *mu;
static volatile int stop_flag, want_connect, want_disconnect;
static YtState state = S_OFF;
static char token_file[1300], client_id[160], client_secret[96], refresh[300], access[2200];
static uint64_t access_until;
static char video_id[24];
static char user_code[24], verify_url[100], message[160];
static YtSink sink_;
static void (*logf_)(const char *);

static void say(const char *s) { if (logf_) logf_(s); }
static void set_state(YtState s, const char *msg) {
  SDL_LockMutex(mu); state = s; snprintf(message, sizeof message, "%s", msg ? msg : ""); SDL_UnlockMutex(mu);
}

/* ---- HTTP helpers ---- */
static void urlenc(const char *s, char *o, size_t n) {
  size_t k = 0;
  for (; *s && k + 4 < n; s++) {
    unsigned char c = (unsigned char)*s;
    if (isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~') o[k++] = (char)c;
    else k += (size_t)snprintf(o + k, n - k, "%%%02X", c);
  }
  o[k] = 0;
}
static char reply_buf[1 << 17];
static int http(const char *method, const char *url, const char *hdr, const char *body, int *status) {
  char err[160];
  int n = ows_http(method, url, hdr, body, body ? strlen(body) : 0, NULL, 20000, status, reply_buf, sizeof reply_buf, err, sizeof err);
  if (n < 0) { set_state(S_ERROR, err); return -1; }
  return n;
}
static int post_form(const char *url, const char *form, int *status) {
  return http("POST", url, "Content-Type: application/x-www-form-urlencoded\r\n", form, status);
}

static void save_token(void) {
  FILE *f = fopen(token_file, "wb");
  if (!f) return;
  fprintf(f, "{\"refresh_token\":\"%s\"}\n", refresh);
  fclose(f);
#ifndef _WIN32
  chmod(token_file, 0600);
#endif
}
static void load_token(void) {
  refresh[0] = 0;
  FILE *f = fopen(token_file, "rb"); if (!f) return;
  char b[512]; size_t r = fread(b, 1, sizeof b - 1, f); b[r] = 0; fclose(f);
  sj_str(b, "refresh_token", refresh, sizeof refresh);
}

static int sleep_ms(int ms) {   /* in slices, so a stop or a button is quick; 1 when woken early */
  for (int t = 0; t < ms; t += 200) {
    if (stop_flag || want_connect || want_disconnect) return 1;
    SDL_Delay(200);
  }
  return 0;
}

/* a fresh access token from the refresh token; 0 done */
static int get_access(void) {
  if (access[0] && SDL_GetTicks64() + 60000 < access_until) return 0;
  char cid[400], sec[200], rt[400], form[1200]; int st;
  urlenc(client_id, cid, sizeof cid); urlenc(client_secret, sec, sizeof sec); urlenc(refresh, rt, sizeof rt);
  snprintf(form, sizeof form, "client_id=%s&client_secret=%s&refresh_token=%s&grant_type=refresh_token", cid, sec, rt);
  if (post_form(YT_OAUTH "/token", form, &st) < 0) return -1;
  if (st != 200) {
    char e[80] = ""; sj_str(reply_buf, "error", e, sizeof e);
    if (!strcmp(e, "invalid_grant")) { refresh[0] = 0; remove(token_file); set_state(S_IDLE, "The sign-in expired: connect again"); }
    else set_state(S_ERROR, "Google refused the sign-in");
    return -1;
  }
  double ex = 3600;
  if (sj_str(reply_buf, "access_token", access, sizeof access)) { set_state(S_ERROR, "no access token in Google's answer"); return -1; }
  sj_num(reply_buf, "expires_in", &ex);
  access_until = SDL_GetTicks64() + (uint64_t)(ex * 1000);
  return 0;
}
static int api_get(const char *url, int *st) {
  char h[2400]; snprintf(h, sizeof h, "Authorization: Bearer %s\r\n", access);
  return http("GET", url, h, NULL, st);
}

/* the device flow: shows the code, waits for the streamer; 0 linked */
static int device_flow(void) {
  char cid[400], sc[200], form[1400]; int st;
  urlenc(client_id, cid, sizeof cid); urlenc(YT_SCOPE, sc, sizeof sc);
  snprintf(form, sizeof form, "client_id=%s&scope=%s", cid, sc);
  if (post_form(YT_OAUTH "/device/code", form, &st) < 0) return -1;
  char dev[200]; double interval = 5, expires = 1800;
  if (st != 200 || sj_str(reply_buf, "device_code", dev, sizeof dev)) { set_state(S_ERROR, "Google would not start the sign-in"); return -1; }
  SDL_LockMutex(mu);
  sj_str(reply_buf, "user_code", user_code, sizeof user_code);
  sj_str(reply_buf, "verification_url", verify_url, sizeof verify_url);
  SDL_UnlockMutex(mu);
  sj_num(reply_buf, "interval", &interval); sj_num(reply_buf, "expires_in", &expires);
  set_state(S_CODE, "Open the address and type the code");
  uint64_t t0 = SDL_GetTicks64();
  while (!stop_flag && !want_disconnect && SDL_GetTicks64() - t0 < (uint64_t)(expires * 1000)) {
    sleep_ms((int)(interval * 1000));
    if (stop_flag || want_disconnect) return -1;
    char sec[200], dc[400];
    urlenc(client_secret, sec, sizeof sec); urlenc(dev, dc, sizeof dc);
    snprintf(form, sizeof form, "client_id=%s&client_secret=%s&device_code=%s&grant_type=urn%%3Aietf%%3Aparams%%3Aoauth%%3Agrant-type%%3Adevice_code", cid, sec, dc);
    if (post_form(YT_OAUTH "/token", form, &st) < 0) return -1;
    if (st == 200 && !sj_str(reply_buf, "refresh_token", refresh, sizeof refresh)) {
      sj_str(reply_buf, "access_token", access, sizeof access);
      double ex = 3600; sj_num(reply_buf, "expires_in", &ex); access_until = SDL_GetTicks64() + (uint64_t)(ex * 1000);
      save_token(); user_code[0] = 0; return 0;
    }
    char e[40] = ""; sj_str(reply_buf, "error", e, sizeof e);
    if (!strcmp(e, "slow_down")) interval += 5;
    else if (strcmp(e, "authorization_pending")) {
      set_state(S_IDLE, !strcmp(e, "access_denied") ? "Sign-in refused" : "Sign-in failed"); user_code[0] = 0; return -1;
    }
  }
  user_code[0] = 0;
  if (!stop_flag) set_state(S_IDLE, "The code expired");
  return -1;
}

static void revoke(void) {
  if (!refresh[0]) return;
  char rt[400], form[450]; int st;
  urlenc(refresh, rt, sizeof rt); snprintf(form, sizeof form, "token=%s", rt);
  post_form(YT_OAUTH "/revoke", form, &st);
}

static int worker(void *unused) {
  (void)unused;
  char chat[100] = "", page[300] = ""; int first = 1; uint64_t next_find = 0, next_poll = 0, backoff = 0;
  load_token();
  set_state(refresh[0] ? S_LINKED : S_IDLE, refresh[0] ? "Signed in: waiting for a live broadcast" : "Not connected");
  while (!stop_flag) {
    if (want_disconnect) {
      want_disconnect = 0; revoke(); refresh[0] = 0; access[0] = 0; remove(token_file); chat[0] = 0;
      set_state(S_IDLE, "Disconnected: the tokens are deleted"); say("stream: youtube disconnected");
    }
    if (want_connect) {
      want_connect = 0;
      if (!refresh[0] && !device_flow()) { set_state(S_LINKED, "Signed in: waiting for a live broadcast"); next_find = 0; }
      continue;
    }
    if (!refresh[0]) { sleep_ms(1000); continue; }
    uint64_t now = SDL_GetTicks64();
    if (now < backoff) { sleep_ms(1000); continue; }
    if (get_access()) { backoff = now + 60000; continue; }
    int st;
    if (!chat[0]) {   /* look for the live broadcast */
      if (now < next_find) { sleep_ms(1000); continue; }
      next_find = now + YT_FIND_MS;
      if (api_get(YT_API "/youtube/v3/liveBroadcasts?"  "part=snippet%2Cstatus&mine=true&maxResults=5", &st) < 0) { backoff = now + 60000; continue; }
      if (st == 403 && strstr(reply_buf, "quotaExceeded")) { set_state(S_ERROR, "YouTube's daily quota is used up: trying again in 30 minutes"); backoff = now + 1800000; continue; }
      if (st != 200) { char m[80]; snprintf(m, sizeof m, "YouTube answered %d", st); set_state(S_ERROR, m); backoff = now + 120000; continue; }
      int n = sj_count(reply_buf, "items");
      for (int i = 0; i < n; i++) {
        char p[64], lc[40], id[100];
        snprintf(p, sizeof p, "items.%d.status.lifeCycleStatus", i);
        if (sj_str(reply_buf, p, lc, sizeof lc) || strcmp(lc, "live")) continue;
        snprintf(p, sizeof p, "items.%d.snippet.liveChatId", i);
        if (sj_str(reply_buf, p, id, sizeof id)) continue;
        snprintf(chat, sizeof chat, "%s", id); page[0] = 0; first = 1; next_poll = 0;
        set_state(S_LIVE, "Reading the live chat"); say("stream: youtube live chat found");
        break;
      }
      if (!chat[0] && video_id[0]) {   /* a Premiere or a given video: its live chat while it runs */
        char u2[200]; snprintf(u2, sizeof u2, YT_API "/youtube/v3/videos?"  "part=liveStreamingDetails&id=%.20s", video_id);
        char id[100];
        if (api_get(u2, &st) >= 0 && st == 200 && !sj_str(reply_buf, "items.0.liveStreamingDetails.activeLiveChatId", id, sizeof id)) {
          snprintf(chat, sizeof chat, "%s", id); page[0] = 0; first = 1; next_poll = 0;
          set_state(S_LIVE, "Reading the chat of the video"); say("stream: youtube video chat found");
        }
      }
      if (!chat[0]) set_state(S_LINKED, "Signed in: waiting for a live broadcast");
      continue;
    }
    if (now < next_poll) { sleep_ms(500); continue; }
    char cu[200], pt[400], url[1000];
    urlenc(chat, cu, sizeof cu); urlenc(page, pt, sizeof pt);
    snprintf(url, sizeof url, YT_API "/youtube/v3/liveChat/messages?"  "liveChatId=%s&part=snippet%%2CauthorDetails&maxResults=200%s%s",
             cu, page[0] ? "&pageToken=" : "", pt);
    if (api_get(url, &st) < 0) { next_poll = now + 30000; continue; }
    if (st == 403 && strstr(reply_buf, "quotaExceeded")) { set_state(S_ERROR, "YouTube's daily quota is used up: trying again in 30 minutes"); backoff = now + 1800000; chat[0] = 0; continue; }
    if (st == 403 || st == 404) { chat[0] = 0; set_state(S_LINKED, "The live chat ended"); next_find = now + 30000; continue; }
    if (st != 200) { next_poll = now + 30000; continue; }
    int poll = 0;
    yt_parse_chat(reply_buf, first, sink_, page, sizeof page, &poll);
    first = 0;
    if (poll < YT_POLL_MIN_MS) poll = YT_POLL_MIN_MS;
    next_poll = SDL_GetTicks64() + (uint64_t)poll;
  }
  return 0;
}

void yt_start(const char *tf, const char *cid, const char *sec, YtSink sink, void (*log)(const char *)) {
  if (thr || !cid || !*cid) return;
  logf_ = log; sink_ = sink;
  snprintf(token_file, sizeof token_file, "%s", tf); snprintf(client_id, sizeof client_id, "%s", cid);
  snprintf(client_secret, sizeof client_secret, "%s", sec ? sec : "");
  if (!mu) mu = SDL_CreateMutex();
  stop_flag = 0; want_connect = want_disconnect = 0;
  thr = SDL_CreateThread(worker, "stream-yt", NULL);
}
void yt_stop(void) { if (!thr) return; stop_flag = 1; SDL_WaitThread(thr, NULL); thr = NULL; state = S_OFF; }
void yt_connect(void) { if (thr) want_connect = 1; }
void yt_set_video(const char *id) {
  SDL_LockMutex(mu ? mu : (mu = SDL_CreateMutex()));
  size_t k = 0; for (; id && *id && k + 1 < sizeof video_id; id++) if (isalnum((unsigned char)*id) || *id == '_' || *id == '-') video_id[k++] = *id;
  video_id[k] = 0; SDL_UnlockMutex(mu);
}
void yt_disconnect(void) { if (thr) want_disconnect = 1; }

static void jq(char *o, size_t n, const char *s) {
  size_t k = 0;
  for (; *s && k + 3 < n; s++) { if (*s == '"' || *s == '\\') o[k++] = '\\'; if ((unsigned char)*s >= 32) o[k++] = *s; }
  o[k] = 0;
}
void yt_status_json(char *out, size_t n) {
  static const char *names[] = { "off", "idle", "code", "linked", "live", "error" };
  if (!mu) { snprintf(out, n, "{\"state\":\"off\",\"code\":\"\",\"url\":\"\",\"message\":\"\"}"); return; }
  char m[200], c[40], u[200];
  SDL_LockMutex(mu); jq(m, sizeof m, message); jq(c, sizeof c, user_code); jq(u, sizeof u, verify_url);
  snprintf(out, n, "{\"state\":\"%s\",\"code\":\"%s\",\"url\":\"%s\",\"message\":\"%s\"}", names[state], c, u, m);
  SDL_UnlockMutex(mu);
}
