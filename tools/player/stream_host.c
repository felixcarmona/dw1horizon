#include "stream_host.h"
#include "stream.h"
#include "stream_queue.h"
#include "online_ws.h"
#include "stream_yt.h"
#include "stream_twitch.h"
#include "stream_twitch_es.h"
#include "stream_ids.h"
#include <SDL.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
typedef SOCKET sh_sock;
#define SH_BAD INVALID_SOCKET
#define sh_close closesocket
#else
#include <sys/types.h>
#include <sys/socket.h>
#include <sys/select.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <unistd.h>
typedef int sh_sock;
#define SH_BAD (-1)
#define sh_close close
#endif

static SDL_mutex *mu;
static SqState sq;
static SDL_Thread *thr;
static volatile int stop_flag, running;
static sh_sock lsock = SH_BAD;
static int port;
static char key[40];
static void (*logf_)(const char *);
static StGame game;
static int attached, game_free, last_seen_free;
static unsigned retry;
static char last_msg[96], last_user[48];
static unsigned applied, refused;

static void say(const char *fmt, const char *a, const char *b) {
  char line[256]; snprintf(line, sizeof line, fmt, a ? a : "", b ? b : "");
  if (logf_) logf_(line);
}

/* ---- donations: money (in hundredths of a unit) and bits map to effects by tiers; config lines
 *   money=100:bits,500:feast,1000:bless      the highest tier at or below the amount wins
 *   bits=100:pamper,500:feast,1000:vitality
 * (the defaults are these) */
typedef struct { int min; char id[24]; } Tier;
static Tier tiers[2][8]; static int ntiers[2];
static int parse_tiers(int k, const char *v) {
  Tier t[8]; int n = 0; size_t en; const StEffect *ef = st_effects(&en);
  while (*v && n < 8) {
    int m; char id[24];
    if (sscanf(v, "%d:%23[a-z]", &m, id) != 2 || m <= 0) break;
    int ok = 0; for (size_t i = 0; i < en; i++) if (!strcmp(ef[i].id, id)) ok = 1;
    if (!ok) break;
    t[n].min = m; snprintf(t[n].id, sizeof t[n].id, "%s", id); n++;
    v = strchr(v, ','); if (!v) break; v++;
  }
  if (!n) return -1;
  for (int i = 0; i < n; i++) for (int j = i + 1; j < n; j++) if (t[j].min < t[i].min) { Tier x = t[i]; t[i] = t[j]; t[j] = x; }
  memcpy(tiers[k], t, sizeof t); ntiers[k] = n; return 0;
}
static void default_tiers(void) { parse_tiers(0, "100:bits,300:pamper,500:feast,1000:bless,2000:vitality"); parse_tiers(1, "100:pamper,300:feast,500:bless,1000:vitality"); }

/* ---- the config file (stream-config.txt, next to the key): a profile, then one optional line per effect.
 *   profile=calm|balanced|chaos
 *   gap=5                         seconds between any two effects
 *   hunger=1,120,2,0              effect=enabled,cooldown seconds,uses per viewer,amount (0: default)
 * Lines starting with # are notes. The panel writes only the profile line; everything else is the streamer's. */
static char cfg_path[1300], profile[12] = "balanced";
static int vote_secs = 30, autovote_min = 0;
static void apply_profile(const char *name) {
  size_t n; const StEffect *e = st_effects(&n);
  int calm = !strcmp(name, "calm"), chaos = !strcmp(name, "chaos");
  snprintf(profile, sizeof profile, "%s", calm ? "calm" : chaos ? "chaos" : "balanced");
  sq.global_gap_s = calm ? 10 : chaos ? 2 : 5;
  for (size_t i = 0; i < n; i++) {
    int cd = e[i].kind < 0 ? 60 : 30;
    cd = calm ? cd * 2 : chaos ? (cd / 3 < 5 ? 5 : cd / 3) : cd;
    sq_set_rule(&sq, e[i].id, !(calm && e[i].kind < 0), cd, 0, 0);
  }
}
static void load_config(void) {
  apply_profile("balanced"); default_tiers();
  FILE *f = cfg_path[0] ? fopen(cfg_path, "rb") : NULL;
  if (!f) return;
  char l[200], pr[12] = "";
  /* the profile first, then the rest as overrides */
  while (fgets(l, sizeof l, f)) if (!strncmp(l, "profile=", 8)) { sscanf(l + 8, "%11s", pr); }
  if (pr[0]) apply_profile(pr);
  rewind(f);
  while (fgets(l, sizeof l, f)) {
    char *eq = strchr(l, '='); if (!eq || l[0] == '#') continue;
    *eq = 0; char *k = l; while (*k == ' ') k++;
    for (char *t = k + strlen(k); t > k && (t[-1] == ' ' || t[-1] == '\t'); ) *--t = 0;
    if (!strcmp(k, "profile")) continue;
    if (!strcmp(k, "money") || !strcmp(k, "bits")) { parse_tiers(k[0] == 'b', eq + 1); continue; }
    if (!strcmp(k, "vote")) { int v = atoi(eq + 1); if (v >= 10 && v <= 300) vote_secs = v; continue; }        /* seconds a vote stays open */
    if (!strcmp(k, "autovote")) { int v = atoi(eq + 1); if (v >= 0 && v <= 600) autovote_min = v; continue; }  /* a vote every N minutes, 0: off */
    if (!strcmp(k, "gap")) { int g = atoi(eq + 1); if (g >= 0 && g <= 600) sq.global_gap_s = g; continue; }
    int en, cd, pv, am;
    if (sscanf(eq + 1, "%d,%d,%d,%d", &en, &cd, &pv, &am) == 4 && cd >= 0 && cd <= 86400 && pv >= 0 && pv <= 1000 && am >= 0) {
      size_t n; const StEffect *e = st_effects(&n);
      for (size_t i = 0; i < n; i++) if (!strcmp(e[i].id, k)) { sq_set_rule(&sq, k, en != 0, cd, pv, am); break; }
    }
  }
  fclose(f);
}
static void save_profile(void) {   /* keeps the streamer's other lines */
  char keep[4000] = ""; size_t k = 0;
  FILE *f = cfg_path[0] ? fopen(cfg_path, "rb") : NULL;
  if (f) { char l[200]; while (fgets(l, sizeof l, f)) if (strncmp(l, "profile=", 8) && k + strlen(l) < sizeof keep) { strcpy(keep + k, l); k += strlen(l); } fclose(f); }
  f = fopen(cfg_path, "wb");
  if (f) { fprintf(f, "profile=%s\n%s", profile, keep); fclose(f); }
}

static uint64_t now_ms(void) { return SDL_GetTicks64(); }

/* the last effects asked, for the overlay (an OBS browser source polls /events) */
static struct { char platform[12], id[24], name[36], text[100]; unsigned seq; } ring[8];
static unsigned ring_seq;


/* ---- votes: the streamer opens one (panel button, or every N minutes); chat only votes 1, 2 or 3; the winner is queued ---- */
static struct { int open; uint64_t ends; char opt[3][24]; int n[3]; char voted[256][56]; int nvoted; uint64_t next_auto; } vote;
static void ring_text(const char *pl, const char *id, const char *text) {
  unsigned k = ring_seq % 8;
  snprintf(ring[k].platform, sizeof ring[k].platform, "%s", pl); snprintf(ring[k].id, sizeof ring[k].id, "%s", id);
  ring[k].name[0] = 0; snprintf(ring[k].text, sizeof ring[k].text, "%s", text); ring[k].seq = ++ring_seq;
}
static const char *vote_ballot(const char *platform, const char *user, const char *id) {   /* mutex held */
  if (!vote.open) return "chat commands are off: effects come from donations and votes";
  int o = (id[0] >= '1' && id[0] <= '3' && !id[1]) ? id[0] - '1' : -1;
  if (o < 0) return "vote 1, 2 or 3";
  char key[56]; snprintf(key, sizeof key, "%s:%s", platform, user);
  for (int i = 0; i < vote.nvoted; i++) if (!strcmp(vote.voted[i], key)) return "already voted";
  if (vote.nvoted < 256) snprintf(vote.voted[vote.nvoted++], 56, "%s", key);
  vote.n[o]++;
  return "vote counted";
}
static const char *vote_start(void) {   /* mutex held */
  if (vote.open) return "a vote is already open";
  if (sq.paused) return "paused";
  size_t n; const StEffect *e = st_effects(&n); int cand[64], nc = 0;
  for (size_t i = 0; i < n && nc < 64; i++) for (int j = 0; j < sq.nrules; j++) if (!strcmp(sq.rules[j].id, e[i].id) && sq.rules[j].enabled) { cand[nc++] = (int)i; break; }
  if (nc < 3) return "not enough effects are on";
  for (int i = 0; i < 3; i++) { int j = i + rand() % (nc - i), t = cand[i]; cand[i] = cand[j]; cand[j] = t; snprintf(vote.opt[i], 24, "%s", e[cand[i]].id); vote.n[i] = 0; }
  vote.nvoted = 0; vote.open = 1; vote.ends = now_ms() + (uint64_t)vote_secs * 1000;
  char t[100]; snprintf(t, sizeof t, "VOTE! 1 %s, 2 %s, 3 %s: type 1, 2 or 3", vote.opt[0], vote.opt[1], vote.opt[2]);
  ring_text("vote", "start", t);
  return "vote open";
}
static void vote_poll(void) {
  if (!mu) return;
  SDL_LockMutex(mu);
  uint64_t t = now_ms();
  if (!vote.open && autovote_min > 0 && !sq.paused) {
    if (!vote.next_auto) vote.next_auto = t + (uint64_t)autovote_min * 60000;
    else if (t >= vote.next_auto) { vote.next_auto = t + (uint64_t)autovote_min * 60000; vote_start(); }
  }
  if (vote.open && t >= vote.ends) {
    vote.open = 0;
    int best = 0, tot = vote.n[0] + vote.n[1] + vote.n[2];
    for (int i = 1; i < 3; i++) if (vote.n[i] > vote.n[best] || (vote.n[i] == vote.n[best] && rand() % 2)) best = i;
    if (!tot) ring_text("vote", "none", "Nobody voted");
    else if (sq_donate(&sq, "vote", "chat", vote.opt[best], t) == SQ_OK) {
      size_t n; const StEffect *e = st_effects(&n); const char *tx = vote.opt[best];
      for (size_t i = 0; i < n; i++) if (!strcmp(e[i].id, vote.opt[best])) tx = e[i].text;
      char m[100]; snprintf(m, sizeof m, "Chat chose (%d votes): %s", vote.n[best], tx);
      ring_text("vote", vote.opt[best], m);
    }
  }
  SDL_UnlockMutex(mu);
}

const char *sh_request(const char *platform, const char *user_in, const char *id, int amount) {
  if (!mu) return "stream mode is off";
  /* adapters may send "key\x1fDisplay name": the key limits the viewer, the name is only shown in the overlay */
  char user[64], name[36] = "";
  { const char *sp = strchr(user_in, 0x1f); size_t kn = sp ? (size_t)(sp - user_in) : strlen(user_in);
    if (kn >= sizeof user) kn = sizeof user - 1;
    memcpy(user, user_in, kn); user[kn] = 0;
    if (sp) { size_t j = 0; for (sp++; *sp && j + 1 < sizeof name; sp++) if ((unsigned char)*sp >= 32) name[j++] = *sp; name[j] = 0; } }
  int chat = !strcmp(platform, "youtube") || !strcmp(platform, "twitch");   /* a chat message: it never acts on the game, it can only vote */
  if (!strcmp(platform, "twitchpts")) platform = "twitch";                    /* a channel-point reward: paid, acts */
  SDL_LockMutex(mu);
  SqReply r;
  if (chat && id[0] != '$') { const char *v = vote_ballot(platform, user, id); SDL_UnlockMutex(mu); return v; }
  if (id[0] == '$') {   /* a donation: $money (amount in hundredths) or $bits */
    int k = !strcmp(id, "$bits"), best = -1;
    for (int i = 0; i < ntiers[k]; i++) if (amount >= tiers[k][i].min) best = i;
    if (best < 0) { SDL_UnlockMutex(mu); return "too small for a tier"; }
    id = tiers[k][best].id; amount = 0;
    r = sq_donate(&sq, platform, user, id, now_ms());
  } else r = sq_request(&sq, platform, user, id, now_ms());
  if (r == SQ_OK && amount > 0 && sq.qn > 0) sq.q[sq.qn - 1].amount = amount;
  if (r == SQ_OK) { unsigned k = ring_seq % 8; snprintf(ring[k].platform, sizeof ring[k].platform, "%s", platform); snprintf(ring[k].id, sizeof ring[k].id, "%s", id); snprintf(ring[k].name, sizeof ring[k].name, "%s", name); ring[k].text[0] = 0; ring[k].seq = ++ring_seq; }
  SDL_UnlockMutex(mu);
  return sq_reply_text(r);
}

/* ---- the frame loop ---- */
void sh_reset(void) { attached = 0; retry = 0; }

void sh_tick(uint8_t *ram, size_t size, int blocked) {
  if (!mu || !ram) return;
  vote_poll();
  if (attached) { game.ram = ram; if (!st_alive(&game)) attached = 0; }
  if (!attached) {
    if (++retry % 120 != 1) { game_free = 0; return; }   /* the scan costs a little: twice a second at most */
    attached = st_attach(&game, ram, size);
    if (!attached) { game_free = 0; return; }
  }
  game_free = !blocked && st_free(&game);
  if (!game_free) return;
  SDL_LockMutex(mu);
  const SqItem *it = sq_next(&sq, now_ms(), 0);
  SqItem copy; int have = 0;
  if (it) { copy = *it; have = 1; }
  SDL_UnlockMutex(mu);
  if (!have) return;
  char msg[96] = "";
  StResult r = st_apply(&game, copy.id, copy.amount, msg, sizeof msg);
  if (r == ST_NOT_NOW) return;   /* stays queued */
  SDL_LockMutex(mu);
  sq_next(&sq, now_ms(), 1);
  if (r != ST_DONE) { sq_refund(&sq, &copy); refused++; } else applied++;
  snprintf(last_msg, sizeof last_msg, "%s", msg);
  snprintf(last_user, sizeof last_user, "%s:%s", copy.platform, copy.user);
  SDL_UnlockMutex(mu);
  say("stream: %s by someone applied", copy.id, NULL);   /* (no names or chat text in the log) */
}

/* ---- the HTTP server (127.0.0.1 only) ---- */
static int hexv(int c) { return c >= '0' && c <= '9' ? c - '0' : (c | 32) >= 'a' && (c | 32) <= 'f' ? (c | 32) - 'a' + 10 : -1; }
static void urldecode(char *s) {
  char *o = s;
  for (; *s; s++) {
    if (*s == '+') *o++ = ' ';
    else if (*s == '%' && hexv(s[1]) >= 0 && hexv(s[2]) >= 0) { *o++ = (char)(hexv(s[1]) * 16 + hexv(s[2])); s += 2; }
    else *o++ = *s;
  }
  *o = 0;
}
static int qparam(const char *q, const char *name, char *out, size_t n) {
  size_t l = strlen(name);
  for (const char *p = q; p && *p;) {
    if (!strncmp(p, name, l) && p[l] == '=') {
      const char *v = p + l + 1; size_t k = strcspn(v, "&");
      if (k >= n) k = n - 1;
      memcpy(out, v, k); out[k] = 0; urldecode(out); return 1;
    }
    p = strchr(p, '&'); if (p) p++;
  }
  return 0;
}
static void send_all(sh_sock s, const char *b, size_t n) {
  while (n) { int w = (int)send(s, b, (int)n, 0); if (w <= 0) return; b += w; n -= (size_t)w; }
}
static void reply(sh_sock s, int code, const char *type, const char *body) {
  char h[256]; int n = snprintf(h, sizeof h, "HTTP/1.1 %d X\r\nContent-Type: %s; charset=utf-8\r\nContent-Length: %zu\r\n"
                                "Cache-Control: no-store\r\nConnection: close\r\n\r\n", code, type, strlen(body));
  send_all(s, h, (size_t)n); send_all(s, body, strlen(body));
}
static void json_str(char *o, size_t n, const char *s) {   /* a JSON-safe copy */
  size_t k = 0; if (n) o[k++] = '"';
  for (; *s && k + 8 < n; s++) { unsigned char c = (unsigned char)*s; if (c < 32) continue; if (c == '"' || c == '\\') o[k++] = '\\'; o[k++] = (char)c; }
  if (k < n) o[k++] = '"';
  if (k < n) o[k] = 0;
}

static void panel(sh_sock s) {
  static char page[10000];
  size_t n; const StEffect *e = st_effects(&n);
  int k = snprintf(page, sizeof page,
    "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
    "<title>Horizon Play: viewer effects</title><style>body{font:16px sans-serif;margin:20px;background:#f4f2fa}"
    "button{margin:4px;padding:10px 14px;border:0;border-radius:8px;background:#cfd8f6;font-size:15px}"
    "button.bad{background:#f3d3e0}button.good{background:#c9efd5}#r{margin:12px 0;font-weight:600}</style>"
    "<h1>Viewer effects</h1><p id=r>Ready.</p><p>");
  for (size_t i = 0; i < n && k < (int)sizeof page - 400; i++)
    k += snprintf(page + k, sizeof page - (size_t)k, "<button class=%s onclick=\"go('%s')\">%s</button>",
                  e[i].kind > 0 ? "good" : e[i].kind < 0 ? "bad" : "", e[i].id, e[i].id);
  snprintf(page + k, sizeof page - (size_t)k,
    "</p><p><button onclick=\"cmd('vote')\">Start a chat vote</button><button onclick=\"cmd('pause')\">Pause all</button><button onclick=\"cmd('resume')\">Resume</button></p>"
    "<p>Profile: <button onclick=\"pf('calm')\">Calm</button><button onclick=\"pf('balanced')\">Balanced</button>"
    "<button onclick=\"pf('chaos')\">Chaos</button></p><h2>Twitch</h2><p id=t>...</p><p><input id=tc placeholder='your channel name'><button onclick=\"tw()\">Connect Twitch</button></p>"
    "<p id=te>...</p><p><button onclick=\"te_('connect')\">Connect Twitch bits and channel points</button><button onclick=\"te_('rewards')\">Create the reward list</button><button onclick=\"te_('disconnect')\">Disconnect</button></p>"
    "<h2>YouTube</h2><p id=y>...</p><p><button onclick=\"yt('connect')\">Connect YouTube</button>"
    "<button onclick=\"yt('disconnect')\">Disconnect</button></p>"
    "<script>const K='%s';async function call(p){const r=await fetch(p+(p.includes('?')?'&':'?')+'key='+K);return r.json()}"
    "async function go(id){const j=await call('/effect?platform=panel&user=streamer&id='+id);r.textContent=j.reply}"
    "async function cmd(c){const j=await call('/'+c);r.textContent=j.reply}"
    "async function yt(a){const j=await call('/youtube?do='+a);ys(j)}"
    "async function pf(n){const j=await call('/profile?name='+n);r.textContent=j.reply}"
    "async function te_(a){tes(await call('/twitchevents?do='+a))}"
    "function tes(j){te.textContent='Twitch events: '+(j.state=='code'?'open '+j.url+' and type '+j.code:(j.message||j.state))}"
    "async function tw(){ts(await call('/twitch?channel='+encodeURIComponent(tc.value.trim())))}"
    "function ts(j){t.textContent=j.channel?(j.channel+': '+(j.message||j.state)):(j.message||j.state)}"
    "function ys(j){y.textContent=j.state=='code'?'Open '+j.url+' and type '+j.code:(j.message||j.state)}"
    "setInterval(async()=>{ys(await call('/youtube'));ts(await call('/twitch'));tes(await call('/twitchevents'))},3000);yt('');</script>", key);
  reply(s, 200, "text/html", page);
}

static void handle(sh_sock c) {
  char req[2048]; int n = (int)recv(c, req, sizeof req - 1, 0);
  if (n <= 0) return;
  req[n] = 0;
  char want[64]; snprintf(want, sizeof want, "Host: 127.0.0.1:%d", port);
  char want2[64]; snprintf(want2, sizeof want2, "Host: localhost:%d", port);
  if (!strstr(req, want) && !strstr(req, want2)) { reply(c, 403, "text/plain", "bad host"); return; }   /* (no DNS rebinding) */
  char *path = strchr(req, ' '); if (!path) return;
  path++; char *end = strchr(path, ' '); if (!end) return; *end = 0;
  char *q = strchr(path, '?'); if (q) *q++ = 0;
  char k[48] = "";
  if (!q || !qparam(q, "key", k, sizeof k) || strcmp(k, key)) { reply(c, 403, "text/plain", "key missing or wrong: open the address printed in the log"); return; }
  char out[256];
  if (!strcmp(path, "/") ) { panel(c); return; }
  if (!strcmp(path, "/effect")) {
    char pl[12] = "local", us[40] = "viewer", id[24] = "", am[12] = "";
    qparam(q, "platform", pl, sizeof pl); qparam(q, "user", us, sizeof us); qparam(q, "id", id, sizeof id);
    qparam(q, "amount", am, sizeof am);
    const char *r = sh_request(pl, us, id, atoi(am));
    char js[200]; json_str(js, sizeof js, r);
    snprintf(out, sizeof out, "{\"ok\":%s,\"reply\":%s}", !strcmp(r, sq_reply_text(SQ_OK)) ? "true" : "false", js);
    reply(c, 200, "application/json", out); return;
  }
  if (!strcmp(path, "/pause") || !strcmp(path, "/resume")) {
    SDL_LockMutex(mu); sq.paused = path[1] == 'p'; SDL_UnlockMutex(mu);
    snprintf(out, sizeof out, "{\"ok\":true,\"reply\":\"%s\"}", path[1] == 'p' ? "Paused" : "Running");
    reply(c, 200, "application/json", out); return;
  }
  if (!strcmp(path, "/youtube")) {
    char a[16] = ""; qparam(q, "do", a, sizeof a);
    char vd[24]; if (qparam(q, "video", vd, sizeof vd)) yt_set_video(vd);
    if (!strcmp(a, "connect")) yt_connect(); else if (!strcmp(a, "disconnect")) yt_disconnect();
    char yj[500]; yt_status_json(yj, sizeof yj);
    reply(c, 200, "application/json", yj); return;
  }
  if (!strcmp(path, "/vote")) {
    SDL_LockMutex(mu); const char *vr = vote_start(); SDL_UnlockMutex(mu);
    snprintf(out, sizeof out, "{\"ok\":true,\"reply\":\"%s\"}", vr);
    reply(c, 200, "application/json", out); return;
  }
  if (!strcmp(path, "/events")) {
    char sn[16] = ""; qparam(q, "since", sn, sizeof sn); unsigned since = (unsigned)strtoul(sn, NULL, 10);
    char ev[2400]; int k = snprintf(ev, sizeof ev, "{\"seq\":%u,\"events\":[", ring_seq);
    SDL_LockMutex(mu);
    unsigned first = ring_seq > 8 ? ring_seq - 8 : 0; int any = 0;
    for (unsigned i = (since > first ? since : first); i < ring_seq; i++) {
      size_t en; const StEffect *ef = st_effects(&en); const char *tx = ""; 
      for (size_t j = 0; j < en; j++) if (!strcmp(ef[j].id, ring[i % 8].id)) tx = ef[j].text;
      if (ring[i % 8].text[0]) tx = ring[i % 8].text;
      char t2[120], n2[80]; json_str(t2, sizeof t2, tx); json_str(n2, sizeof n2, ring[i % 8].name);
      k += snprintf(ev + k, sizeof ev - (size_t)k, "%s{\"platform\":\"%s\",\"id\":\"%s\",\"name\":%s,\"text\":%s}", any++ ? "," : "", ring[i % 8].platform, ring[i % 8].id, n2, t2);
    }
    SDL_UnlockMutex(mu);
    snprintf(ev + k, sizeof ev - (size_t)k, "]}");
    reply(c, 200, "application/json", ev); return;
  }
  if (!strcmp(path, "/overlay")) {
    static char o[2000];
    snprintf(o, sizeof o,
      "<!doctype html><meta charset=utf-8><style>body{margin:0;background:transparent;font:700 28px sans-serif;color:#fff;text-shadow:0 2px 6px #000}"
      "div{margin:6px;padding:8px 16px;border-radius:12px;background:rgba(40,30,90,.78);width:fit-content;animation:in .4s}"
      "@keyframes in{from{transform:translateX(-60px);opacity:0}}</style><body id=b><script>const K='%s';let s=0;"
      "setInterval(async()=>{try{const j=await (await fetch('/events?since='+s+'&key='+K)).json();s=j.seq;"
      "for(const e of j.events){const d=document.createElement('div');d.textContent=(e.name?e.name+': ':'')+e.text+(e.platform=='vote'?'':' ('+e.platform+')');b.prepend(d);setTimeout(()=>d.remove(),8000)}}catch(x){}},1000)</script>", key);
    reply(c, 200, "text/html", o); return;
  }
  if (!strcmp(path, "/profile")) {
    char nm[12] = ""; qparam(q, "name", nm, sizeof nm);
    if (nm[0] && (!strcmp(nm, "calm") || !strcmp(nm, "balanced") || !strcmp(nm, "chaos"))) {
      SDL_LockMutex(mu); snprintf(profile, sizeof profile, "%s", nm); save_profile(); load_config(); SDL_UnlockMutex(mu);
    }
    snprintf(out, sizeof out, "{\"ok\":true,\"profile\":\"%s\",\"reply\":\"Profile: %s\"}", profile, profile);
    reply(c, 200, "application/json", out); return;
  }
  if (!strcmp(path, "/twitchevents")) {
    char a[16] = ""; qparam(q, "do", a, sizeof a);
    if (!strcmp(a, "connect")) tes_connect(); else if (!strcmp(a, "disconnect")) tes_disconnect();
    else if (!strcmp(a, "rewards")) {   /* one channel-point reward per enabled effect: good 300, neutral 500, bad 800 points */
      static char spec[4000]; size_t n, k = 0; const StEffect *e = st_effects(&n);
      SDL_LockMutex(mu);
      for (size_t i = 0; i < n && k + 200 < sizeof spec; i++) for (int j = 0; j < sq.nrules; j++) if (!strcmp(sq.rules[j].id, e[i].id) && sq.rules[j].enabled) {
        k += (size_t)snprintf(spec + k, sizeof spec - k, "%s|%s|%d\n", e[i].id, e[i].text, e[i].kind > 0 ? 300 : e[i].kind < 0 ? 800 : 500); break; }
      SDL_UnlockMutex(mu);
      tes_create_rewards(spec);
    }
    char tj[500]; tes_status_json(tj, sizeof tj);
    reply(c, 200, "application/json", tj); return;
  }
  if (!strcmp(path, "/twitch")) {
    char ch[40]; if (qparam(q, "channel", ch, sizeof ch)) tw_set_channel(ch);
    char tj[300]; tw_status_json(tj, sizeof tj);
    reply(c, 200, "application/json", tj); return;
  }
  if (!strcmp(path, "/status")) {
    SDL_LockMutex(mu);
    char m[200]; json_str(m, sizeof m, last_msg);
    snprintf(out, sizeof out, "{\"game\":%s,\"free\":%s,\"paused\":%s,\"queued\":%d,\"applied\":%u,\"refused\":%u,\"last\":%s}",
             attached ? "true" : "false", game_free ? "true" : "false", sq.paused ? "true" : "false", sq.qn, applied, refused, m);
    SDL_UnlockMutex(mu);
    reply(c, 200, "application/json", out); return;
  }
  reply(c, 404, "text/plain", "not found");
}

static int server(void *unused) {
  (void)unused;
  while (!stop_flag) {
    fd_set rs; FD_ZERO(&rs); FD_SET(lsock, &rs);
    struct timeval tv = {0, 200000};
    if (select((int)lsock + 1, &rs, NULL, NULL, &tv) <= 0) continue;
    sh_sock c = accept(lsock, NULL, NULL);
    if (c == SH_BAD) continue;
#ifdef _WIN32
    DWORD to = 2000; setsockopt(c, SOL_SOCKET, SO_RCVTIMEO, (const char *)&to, sizeof to);
#else
    struct timeval to = {2, 0}; setsockopt(c, SOL_SOCKET, SO_RCVTIMEO, &to, sizeof to);
#endif
    handle(c); sh_close(c);
  }
  return 0;
}

int sh_running(void) { return running; }

int sh_start(int p, const char *key_file, void (*log)(const char *)) {
  if (running) return 0;
  logf_ = log; port = p;
  if (!mu) mu = SDL_CreateMutex();
  sq_init(&sq);
  cfg_path[0] = 0;
  if (key_file) { snprintf(cfg_path, sizeof cfg_path, "%s", key_file); char *sl = strrchr(cfg_path, '/'); if (!sl) sl = strrchr(cfg_path, '\\');
    if (strlen(key_file) < 1250) snprintf(sl ? sl + 1 : cfg_path, 24, "stream-config.txt"); else cfg_path[0] = 0; }
  load_config();
  /* the key: kept in a file so the address stays the same between sessions */
  key[0] = 0;
  SDL_RWops *f = key_file ? SDL_RWFromFile(key_file, "rb") : NULL;
  if (f) { char b[40] = ""; size_t r = SDL_RWread(f, b, 1, 32); b[r] = 0; SDL_RWclose(f); b[strcspn(b, "\r\n")] = 0; if (strlen(b) >= 16) snprintf(key, sizeof key, "%s", b); }
  if (!key[0]) {
    uint8_t rnd[12]; if (ows_random(rnd, sizeof rnd)) { say("stream: no random key", NULL, NULL); return -1; }
    for (int i = 0; i < 12; i++) snprintf(key + 2 * i, 3, "%02x", rnd[i]);
    f = key_file ? SDL_RWFromFile(key_file, "wb") : NULL;
    if (f) { SDL_RWwrite(f, key, 1, strlen(key)); SDL_RWclose(f); }
  }
#ifdef _WIN32
  WSADATA w; if (WSAStartup(MAKEWORD(2, 2), &w)) return -1;
#endif
  lsock = socket(AF_INET, SOCK_STREAM, 0);
  if (lsock == SH_BAD) return -1;
  int one = 1; setsockopt(lsock, SOL_SOCKET, SO_REUSEADDR, (const char *)&one, sizeof one);
  struct sockaddr_in a; memset(&a, 0, sizeof a);
  a.sin_family = AF_INET; a.sin_port = htons((unsigned short)port); a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);   /* this machine only */
  if (bind(lsock, (struct sockaddr *)&a, sizeof a) || listen(lsock, 8)) { say("stream: cannot listen on the port", NULL, NULL); sh_close(lsock); lsock = SH_BAD; return -1; }
  stop_flag = 0; thr = SDL_CreateThread(server, "stream-http", NULL); running = 1;
  char line[160]; snprintf(line, sizeof line, "http://127.0.0.1:%d/?key=%s", port, key);
  say("stream: viewer effects panel at %s", line, NULL);
  if (key_file) {
    char tf[1300]; snprintf(tf, sizeof tf, "%.*s", (int)(strlen(key_file) > 1250 ? 1250 : strlen(key_file)), key_file);
    char *sl = strrchr(tf, '/'); if (!sl) sl = strrchr(tf, '\\');
    snprintf(sl ? sl + 1 : tf, sizeof tf - (size_t)(sl ? sl + 1 - tf : 0), "youtube-token.json");
    { char tc[1300]; snprintf(tc, sizeof tc, "%s", tf); char *s2 = strstr(tc, "youtube-token.json"); if (s2) { snprintf(s2, 24, "twitch-channel.txt"); tw_start(tc, sh_request, logf_); } }
    { char te2[1300]; snprintf(te2, sizeof te2, "%s", tf); char *s3 = strstr(te2, "youtube-token.json"); if (s3) { snprintf(s3, 24, "twitch-token.json"); tes_start(te2, STREAM_TWITCH_CLIENT_ID, sh_request, logf_); } }
    yt_start(tf, STREAM_GOOGLE_CLIENT_ID, STREAM_GOOGLE_CLIENT_SECRET, sh_request, logf_);
  }
  return 0;
}

void sh_stop(void) {
  if (!running) return;
  yt_stop(); tw_stop(); tes_stop();
  stop_flag = 1; if (thr) SDL_WaitThread(thr, NULL); thr = NULL;
  if (lsock != SH_BAD) sh_close(lsock);
  lsock = SH_BAD; running = 0;
}
