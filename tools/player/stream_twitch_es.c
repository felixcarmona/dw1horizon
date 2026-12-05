#include "stream_twitch_es.h"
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

#define TW_SCOPE "bits:read channel:read:redemptions channel:manage:redemptions"
typedef enum { S_OFF, S_IDLE, S_CODE, S_LINKED, S_LIVE, S_ERROR } EsState;

static SDL_Thread *thr; static SDL_mutex *mu;
static volatile int stop_flag, want_connect, want_disconnect;
static EsState state = S_OFF;
static char token_file[1300], client_id[80], refresh[300], access[300], user_id[24];
static uint64_t access_until;
static char user_code[24], verify_url[100], message[160];
static char rewards_spec[4000]; static volatile int want_rewards;
static YtSink sink_; static void (*logf_)(const char *);

static void set_state(EsState s, const char *m) { SDL_LockMutex(mu); state = s; snprintf(message, sizeof message, "%s", m ? m : ""); SDL_UnlockMutex(mu); }
static void urlenc(const char *s, char *o, size_t n) {
  size_t k = 0;
  for (; *s && k + 4 < n; s++) { unsigned char c = (unsigned char)*s;
    if (isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~') o[k++] = (char)c; else k += (size_t)snprintf(o + k, n - k, "%%%02X", c); }
  o[k] = 0;
}
static char reply_buf[1 << 16];
static int http(const char *method, const char *url, const char *hdr, const char *body, int *status) {
  char err[160];
  int n = ows_http(method, url, hdr, body, body ? strlen(body) : 0, NULL, 20000, status, reply_buf, sizeof reply_buf, err, sizeof err);
  if (n < 0) { set_state(S_ERROR, err); return -1; }
  return n;
}
static int post_form(const char *url, const char *form, int *st) { return http("POST", url, "Content-Type: application/x-www-form-urlencoded\r\n", form, st); }
static void save_token(void) {
  FILE *f = fopen(token_file, "wb"); if (!f) return;
  fprintf(f, "{\"refresh_token\":\"%s\"}\n", refresh); fclose(f);
#ifndef _WIN32
  chmod(token_file, 0600);
#endif
}
static void load_token(void) {
  refresh[0] = 0; FILE *f = fopen(token_file, "rb"); if (!f) return;
  char b[512]; size_t r = fread(b, 1, sizeof b - 1, f); b[r] = 0; fclose(f);
  sj_str(b, "refresh_token", refresh, sizeof refresh);
}
static int sleep_ms(int ms) { for (int t = 0; t < ms; t += 200) { if (stop_flag || want_connect || want_disconnect) return 1; SDL_Delay(200); } return 0; }
static int take_tokens(void) {   /* from reply_buf */
  char rt[300]; double ex = 3600;
  if (sj_str(reply_buf, "access_token", access, sizeof access)) return -1;
  if (!sj_str(reply_buf, "refresh_token", rt, sizeof rt)) { snprintf(refresh, sizeof refresh, "%s", rt); save_token(); }
  sj_num(reply_buf, "expires_in", &ex); access_until = SDL_GetTicks64() + (uint64_t)(ex * 1000);
  return 0;
}
static int get_access(void) {
  if (access[0] && SDL_GetTicks64() + 60000 < access_until) return 0;
  char cid[200], rt[400], form[900]; int st;
  urlenc(client_id, cid, sizeof cid); urlenc(refresh, rt, sizeof rt);
  snprintf(form, sizeof form, "client_id=%s&grant_type=refresh_token&refresh_token=%s", cid, rt);
  if (post_form("https://id.twitch.tv/oauth2/token", form, &st) < 0) return -1;
  if (st != 200 || take_tokens()) {
    if (st == 400 || st == 401) { refresh[0] = 0; access[0] = 0; remove(token_file); set_state(S_IDLE, "The sign-in expired: connect again"); }
    else set_state(S_ERROR, "Twitch refused the sign-in");
    return -1;
  }
  return 0;
}
static int device_flow(void) {
  char cid[200], sc[200], form[1400], dev[200]; int st; double interval = 5, expires = 1800;
  urlenc(client_id, cid, sizeof cid); urlenc(TW_SCOPE, sc, sizeof sc);
  snprintf(form, sizeof form, "client_id=%s&scopes=%s", cid, sc);
  if (post_form("https://id.twitch.tv/oauth2/device", form, &st) < 0) return -1;
  if (st != 200 || sj_str(reply_buf, "device_code", dev, sizeof dev)) { set_state(S_ERROR, "Twitch would not start the sign-in"); return -1; }
  SDL_LockMutex(mu);
  sj_str(reply_buf, "user_code", user_code, sizeof user_code); sj_str(reply_buf, "verification_uri", verify_url, sizeof verify_url);
  SDL_UnlockMutex(mu);
  sj_num(reply_buf, "interval", &interval); sj_num(reply_buf, "expires_in", &expires);
  set_state(S_CODE, "Open the address and type the code");
  uint64_t t0 = SDL_GetTicks64();
  while (!stop_flag && !want_disconnect && SDL_GetTicks64() - t0 < (uint64_t)(expires * 1000)) {
    sleep_ms((int)(interval * 1000));
    if (stop_flag || want_disconnect) break;
    char dc[400];
    urlenc(dev, dc, sizeof dc);
    snprintf(form, sizeof form, "client_id=%s&scopes=%s&device_code=%s&grant_type=urn%%3Aietf%%3Aparams%%3Aoauth%%3Agrant-type%%3Adevice_code", cid, sc, dc);
    if (post_form("https://id.twitch.tv/oauth2/token", form, &st) < 0) break;
    if (st == 200 && !take_tokens()) { user_code[0] = 0; return 0; }
    char m[60] = ""; sj_str(reply_buf, "message", m, sizeof m);
    if (strstr(m, "slow_down")) interval += 5;
    else if (!strstr(m, "authorization_pending")) { set_state(S_IDLE, strstr(m, "access_denied") ? "Sign-in refused" : "Sign-in failed"); break; }
  }
  user_code[0] = 0;
  return -1;
}
static int subscribe(const char *type, const char *session) {
  char h[500], body[700]; int st;
  snprintf(h, sizeof h, "Authorization: Bearer %s\r\nClient-Id: %s\r\nContent-Type: application/json\r\n", access, client_id);
  snprintf(body, sizeof body, "{\"type\":\"%s\",\"version\":\"1\",\"condition\":{\"broadcaster_user_id\":\"%s\"},\"transport\":{\"method\":\"websocket\",\"session_id\":\"%s\"}}", type, user_id, session);
  if (http("POST", "https://api.twitch.tv/helix/eventsub/subscriptions", h, body, &st) < 0) return -1;
  return st == 202 ? 0 : -1;
}

static void json_esc(const char *s, char *o, size_t n) {
  size_t k = 0;
  for (; *s && k + 2 < n; s++) if ((unsigned char)*s >= 32 && *s != '"' && *s != '\\') o[k++] = *s;
  o[k] = 0;
}
static void helix_hdr(char *h, size_t n) { snprintf(h, n, "Authorization: Bearer %s\r\nClient-Id: %s\r\nContent-Type: application/json\r\n", access, client_id); }
/* one reward per line "id|prompt|cost": title is the id with a capital, so a redemption's first word is the effect */
static void create_rewards(void) {
  char spec[sizeof rewards_spec]; int made = 0, had = 0, bad = 0, noscope = 0;
  SDL_LockMutex(mu); snprintf(spec, sizeof spec, "%s", rewards_spec); SDL_UnlockMutex(mu);
  if (get_access()) return;
  char h[500], url[160]; helix_hdr(h, sizeof h);
  snprintf(url, sizeof url, "https://api.twitch.tv/helix/channel_points/custom_rewards?broadcaster_id=%s", user_id);
  for (char *line = strtok(spec, "\n"); line; line = strtok(NULL, "\n")) {
    char *p1 = strchr(line, '|'); if (!p1) continue; *p1++ = 0;
    char *p2 = strchr(p1, '|'); if (!p2) continue; *p2++ = 0;
    char title[40], prompt[200], body[500]; int cost = atoi(p2), st;
    json_esc(line, title, sizeof title); json_esc(p1, prompt, sizeof prompt);
    if (title[0] >= 'a' && title[0] <= 'z') title[0] = (char)(title[0] - 32);
    snprintf(body, sizeof body, "{\"title\":\"%s\",\"prompt\":\"%s\",\"cost\":%d,\"is_enabled\":true}", title, prompt, cost > 0 ? cost : 500);
    if (http("POST", url, h, body, &st) < 0) return;
    if (st == 200) made++;
    else if (st == 400 && strstr(reply_buf, "DUPLICATE")) had++;
    else if (st == 401 || st == 403) { noscope = 1; break; }
    else bad++;
  }
  char m[160];
  if (noscope) snprintf(m, sizeof m, "Twitch did not allow rewards: disconnect and connect again, and channel points need an Affiliate or Partner channel");
  else snprintf(m, sizeof m, "Rewards: %d created, %d already there%s", made, had, bad ? ", some failed" : "");
  set_state(S_LIVE, m);
}
static void settle_redemption(void) {   /* fulfilled when the effect was queued, cancelled (points back) when refused */
  const TesRedemption *r = tes_last_redemption();
  if (!r) return;
  TesRedemption t = *r; tes_clear_redemption();
  if (!t.id[0] || !t.reward[0]) return;
  char h[500], url[400], body[60]; int st;
  helix_hdr(h, sizeof h);
  snprintf(url, sizeof url, "https://api.twitch.tv/helix/channel_points/custom_rewards/redemptions?id=%s&broadcaster_id=%s&reward_id=%s", t.id, user_id, t.reward);
  snprintf(body, sizeof body, "{\"status\":\"%s\"}", !strcmp(t.reply, "queued") ? "FULFILLED" : "CANCELED");
  http("PATCH", url, h, body, &st);   /* (only a reward made by this program can be settled; others stay for the streamer) */
}
static void revoke(void) {
  if (!access[0]) return;
  char cid[200], tk[400], form[700]; int st;
  urlenc(client_id, cid, sizeof cid); urlenc(access, tk, sizeof tk);
  snprintf(form, sizeof form, "client_id=%s&token=%s", cid, tk);
  post_form("https://id.twitch.tv/oauth2/revoke", form, &st);
}

static int worker(void *unused) {
  (void)unused;
  static uint8_t buf[OWS_MAX_MESSAGE + 1];
  OwsConn *c = NULL; uint64_t backoff = 0;
  load_token();
  set_state(refresh[0] ? S_LINKED : S_IDLE, refresh[0] ? "Signed in" : "Not connected");
  while (!stop_flag) {
    if (want_disconnect) {
      want_disconnect = 0; if (c) { ows_close(c, 1000); c = NULL; }
      if (refresh[0] && !get_access()) revoke();
      refresh[0] = 0; access[0] = 0; remove(token_file); set_state(S_IDLE, "Disconnected: the tokens are deleted");
    }
    if (want_connect) { want_connect = 0; if (!refresh[0] && !device_flow()) set_state(S_LINKED, "Signed in"); continue; }
    if (!refresh[0]) { sleep_ms(1000); continue; }
    if (!c) {
      if (SDL_GetTicks64() < backoff) { sleep_ms(1000); continue; }
      if (get_access()) { backoff = SDL_GetTicks64() + 60000; continue; }
      char h[400]; int st;
      snprintf(h, sizeof h, "Authorization: OAuth %s\r\n", access);
      if (http("GET", "https://id.twitch.tv/oauth2/validate", h, NULL, &st) < 0 || st != 200 || sj_str(reply_buf, "user_id", user_id, sizeof user_id)) {
        access[0] = 0; set_state(S_ERROR, "Twitch did not confirm the sign-in"); backoff = SDL_GetTicks64() + 60000; continue; }
      char err[160];
      c = ows_connect("wss://eventsub.wss.twitch.tv/ws", NULL, 10000, err, sizeof err);
      if (!c) { set_state(S_ERROR, err); backoff = SDL_GetTicks64() + 30000; continue; }
      ows_want_text(c, 1);
      set_state(S_LINKED, "Connecting to Twitch events");
      continue;
    }
    if (want_rewards) { want_rewards = 0; if (user_id[0]) create_rewards(); }
    int n = ows_recv(c, buf, sizeof buf - 1, 1000);
    if (n < 0) { ows_close(c, 1001); c = NULL; set_state(S_ERROR, "Connection lost: trying again"); backoff = SDL_GetTicks64() + 5000; continue; }
    if (n == 0) continue;
    buf[n] = 0;
    char ses[80] = "";
    int r = tes_parse((const char *)buf, sink_, ses, sizeof ses);
    if (r == 3) settle_redemption();
    if (r == 1) {
      if (subscribe("channel.cheer", ses) || subscribe("channel.channel_points_custom_reward_redemption.add", ses)) {
        set_state(S_ERROR, "Twitch refused the event subscription (bits and channel points need an Affiliate or Partner channel)");
        ows_close(c, 1000); c = NULL; backoff = SDL_GetTicks64() + 120000;
      } else { set_state(S_LIVE, "Listening for bits and channel points"); if (logf_) logf_("stream: twitch events connected"); }
    } else if (r == 2) { ows_close(c, 1000); c = NULL; backoff = 0; }
  }
  if (c) ows_close(c, 1000);
  return 0;
}

void tes_start(const char *tf, const char *cid, YtSink sink, void (*log)(const char *)) {
  if (thr || !cid || !*cid) return;
  snprintf(token_file, sizeof token_file, "%s", tf); snprintf(client_id, sizeof client_id, "%s", cid); sink_ = sink; logf_ = log;
  if (!mu) mu = SDL_CreateMutex();
  stop_flag = 0; want_connect = want_disconnect = 0;
  thr = SDL_CreateThread(worker, "stream-twitch-es", NULL);
}
void tes_stop(void) { if (!thr) return; stop_flag = 1; SDL_WaitThread(thr, NULL); thr = NULL; state = S_OFF; }
void tes_create_rewards(const char *spec) { if (!thr || !mu) return; SDL_LockMutex(mu); snprintf(rewards_spec, sizeof rewards_spec, "%s", spec); SDL_UnlockMutex(mu); want_rewards = 1; }
void tes_connect(void) { if (thr) want_connect = 1; }
void tes_disconnect(void) { if (thr) want_disconnect = 1; }
void tes_status_json(char *out, size_t n) {
  static const char *names[] = { "off", "idle", "code", "linked", "live", "error" };
  if (!mu) { snprintf(out, n, "{\"state\":\"off\",\"code\":\"\",\"url\":\"\",\"message\":\"\"}"); return; }
  SDL_LockMutex(mu);
  snprintf(out, n, "{\"state\":\"%s\",\"code\":\"%.20s\",\"url\":\"%.90s\",\"message\":\"%.120s\"}", names[state], user_code, verify_url, message);
  SDL_UnlockMutex(mu);
}
