/* Online battles: the network thread and the mailbox pump (online_net.h). */
#include "online_net.h"
#include "online_ws.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
typedef HANDLE on_thread;
typedef CRITICAL_SECTION on_mutex;
#define mx_init(m) InitializeCriticalSection(m)
#define mx_lock(m) EnterCriticalSection(m)
#define mx_unlock(m) LeaveCriticalSection(m)
#define mx_free(m) DeleteCriticalSection(m)
static void on_sleep(int ms) { Sleep((DWORD)ms); }
#else
#include <pthread.h>
#include <unistd.h>
typedef pthread_t on_thread;
typedef pthread_mutex_t on_mutex;
#define mx_init(m) pthread_mutex_init(m, NULL)
#define mx_lock(m) pthread_mutex_lock(m)
#define mx_unlock(m) pthread_mutex_unlock(m)
#define mx_free(m) pthread_mutex_destroy(m)
static void on_sleep(int ms) { usleep((useconds_t)ms * 1000); }
#endif

/* protocol (server/online/proto/proto.go) */
enum { P_VERSION = 1, T_HELLO = 1, T_CREATE = 2, T_JOIN = 3, T_LEAVE = 4, T_START = 5, T_SURRENDER = 8, T_FIGHTER = 11,
       T_WELCOME = 64, T_REJECT = 65, T_CREATED = 66, T_ROOMSTATE = 67, T_ERROR = 68, T_LEFT = 69,
       T_MATCHSTART = 70, T_RESULT = 73 };

#define Q_SLOTS 2048          /* frames waiting: about 100 s of ticks at 20 a second */
#define Q_FRAME 256           /* the game's frames are at most 255 bytes (OQ_MAX_FRAME) */

typedef struct { uint8_t d[Q_SLOTS][Q_FRAME]; uint16_t n[Q_SLOTS]; uint32_t r, w; } Queue;   /* r == w: empty */

struct OnNet {
  OnConfig cfg;
  char url[512], version[64], ca[512], room_arg[16];
  on_thread th;
  on_mutex mu;
  volatile int stop, kick;
  int linked, rejected, connects, fails, members, creator, room_done, started;
  char min_version[24];   /* the server's oldest accepted version, from its refusal (under the mutex) */
  int lobby_refused;   /* lobby commands that found no link (they count as errors for the game) */
  char code[8];
  OnStatus st;      /* the room screens' view (under the mutex; linked, rejected, connects, code and members above) */
  uint8_t arena[ON_ARENA_LEN];
  int has_arena;
  Queue in, out;    /* in: server -> game (written by the thread); out: game -> server (written by the main thread) */
  OqTransport tr;
  uint8_t peeked[Q_FRAME];
};

static void logf_(OnNet *n, const char *fmt, ...) {
  if (!n->cfg.log) return;
  char line[400]; va_list ap; va_start(ap, fmt); vsnprintf(line, sizeof line, fmt, ap); va_end(ap);
  n->cfg.log(line);
}

/* queues: one producer, one consumer, indices under the mutex */
static int q_put(OnNet *n, Queue *q, const uint8_t *f, uint32_t len) {
  if (len == 0 || len > Q_FRAME) return 0;
  mx_lock(&n->mu);
  int ok = q->w - q->r < Q_SLOTS;
  if (ok) { uint32_t i = q->w % Q_SLOTS; memcpy(q->d[i], f, len); q->n[i] = (uint16_t)len; q->w++; }
  mx_unlock(&n->mu);
  return ok;
}
static uint32_t q_peek(OnNet *n, Queue *q, uint8_t *f) {
  mx_lock(&n->mu);
  uint32_t len = 0;
  if (q->r != q->w) { uint32_t i = q->r % Q_SLOTS; len = q->n[i]; memcpy(f, q->d[i], len); }
  mx_unlock(&n->mu);
  return len;
}
static void q_drop(OnNet *n, Queue *q) { mx_lock(&n->mu); if (q->r != q->w) q->r++; mx_unlock(&n->mu); }
static void q_clear(OnNet *n, Queue *q) { mx_lock(&n->mu); q->r = q->w; mx_unlock(&n->mu); }

/* transport for oq_pump (main thread) */
static int tr_send(void *u, const uint8_t *f, uint32_t len) { OnNet *n = u; return n->linked && q_put(n, &n->out, f, len); }
static uint32_t tr_peek(void *u, const uint8_t **f) { OnNet *n = u; *f = n->peeked; return q_peek(n, &n->in, n->peeked); }
static void tr_drop(void *u) { OnNet *n = u; q_drop(n, &n->in); }

/* a frame: version, type, request id (u16 big-endian), then the body */
static size_t frame(uint8_t *b, uint8_t type, uint16_t req) { b[0] = P_VERSION; b[1] = type; b[2] = (uint8_t)(req >> 8); b[3] = (uint8_t)req; return 4; }
static size_t put_bytes(uint8_t *b, size_t o, const void *p, size_t n) { b[o] = (uint8_t)(n >> 8); b[o + 1] = (uint8_t)n; memcpy(b + o + 2, p, n); return o + 2 + n; }
/* a string field at *o of a body of n bytes, into out (cap); -1 if it does not fit */
static int get_str(const uint8_t *b, size_t n, size_t *o, char *out, size_t cap) {
  if (*o + 2 > n) return -1;
  size_t l = (size_t)b[*o] << 8 | b[*o + 1];
  if (*o + 2 + l > n) return -1;
  size_t c = l < cap - 1 ? l : cap - 1; memcpy(out, b + *o + 2, c); out[c] = 0;
  *o += 2 + l; return 0;
}

static int send_simple(OwsConn *c, uint8_t type, uint16_t req, const char *str) {
  uint8_t b[300]; size_t o = frame(b, type, req);
  if (str) o = put_bytes(b, o, str, strlen(str));
  return ows_send(c, b, o);
}

/* what the thread itself reads from the server's frames (they all go on to the game too) */
static void look(OnNet *n, OwsConn *c, const uint8_t *f, int len) {
  if (len < 4 || f[0] != P_VERSION) return;
  const uint8_t *b = f + 4; size_t bn = (size_t)len - 4, o = 0;
  char s[64];
  switch (f[1]) {
  case T_WELCOME:
    get_str(b, bn, &o, s, sizeof s);
    mx_lock(&n->mu);
    n->linked = 1; snprintf(n->st.my_id, sizeof n->st.my_id, "%.23s", s);
    if (n->st.phase != ON_MATCH) {   /* a new connection is in no room, unless the server puts it back in its match */
      n->code[0] = 0; n->members = 0; n->st.phase = ON_NONE; n->st.owner = 0; n->st.map = 0; memset(n->st.ids, 0, sizeof n->st.ids);
    }
    mx_unlock(&n->mu);
    logf_(n, "online: connected as %s", s);   /* the public id, not the key */
    if (!n->room_done && n->room_arg[0]) {
      n->room_done = 1;
      if (n->has_arena) {   /* this player's partner: the fight's fighter 0 for the room's creator, else fighter 1 */
        uint8_t fb[4 + ON_FIGHTER_LEN]; size_t fo = frame(fb, T_FIGHTER, 1);
        memcpy(fb + fo, n->arena + 6 + ON_FIGHTER_LEN * (strcmp(n->room_arg, "new") ? 1 : 0), ON_FIGHTER_LEN);
        ows_send(c, fb, fo + ON_FIGHTER_LEN);
      }
      if (!strcmp(n->room_arg, "new")) { n->creator = 1; send_simple(c, T_CREATE, 2, NULL); }
      else send_simple(c, T_JOIN, 3, n->room_arg);
    }
    break;
  case T_REJECT:
    o = 1; get_str(b, bn, &o, s, sizeof s);
    logf_(n, "online: the server refused this version (oldest accepted: %s); online is off until an update", s);
    mx_lock(&n->mu); n->rejected = 1; snprintf(n->min_version, sizeof n->min_version, "%.23s", s); mx_unlock(&n->mu);
    n->stop = 1;
    break;
  case T_CREATED:
    if (!get_str(b, bn, &o, s, sizeof s)) {
      int map = o + 2 <= bn ? (b[o] << 8 | b[o + 1]) + 1 : 0;   /* the room's map (a screen), when it has one */
      mx_lock(&n->mu); snprintf(n->code, sizeof n->code, "%.7s", s); n->st.phase = ON_ROOM; n->st.map = map; mx_unlock(&n->mu);
      logf_(n, "online: room %s created (map %d)", s, map - 1);
    }
    break;
  case T_ROOMSTATE:
    if (!get_str(b, bn, &o, s, sizeof s) && o < bn) {
      int m = b[o++];
      char id[2][24] = {"", ""};
      int bad = 0;
      for (int i = 0; i < m && !bad; i++) { char skip[24]; bad = get_str(b, bn, &o, i < 2 ? id[i] : skip, sizeof skip); }
      int map = !bad && o + 2 <= bn ? (b[o] << 8 | b[o + 1]) + 1 : 0;   /* after the members: the room's map */
      mx_lock(&n->mu);
      snprintf(n->code, sizeof n->code, "%.7s", s); n->members = m; n->st.map = map;
      memcpy(n->st.ids, id, sizeof id);
      n->st.owner = n->st.my_id[0] && !strcmp(id[0], n->st.my_id);
      if (n->st.phase == ON_NONE) n->st.phase = ON_ROOM;
      mx_unlock(&n->mu);
      logf_(n, "online: room %s has %d", s, m);
      if (n->creator && m >= 2 && !n->started) {
        n->started = 1;
        uint8_t fb[4 + ON_ARENA_LEN]; size_t fo = frame(fb, T_START, 4);
        if (n->has_arena) { memcpy(fb + fo, n->arena, ON_ARENA_LEN); fo += ON_ARENA_LEN; }
        ows_send(c, fb, fo);
      }
    }
    break;
  case T_ERROR:
    if (bn >= 1) {
      o = 1; get_str(b, bn, &o, s, sizeof s); logf_(n, "online: server error %d: %s", b[0], s);
      mx_lock(&n->mu);
      n->st.error = b[0]; snprintf(n->st.error_text, sizeof n->st.error_text, "%s", s); n->st.errors++;
      if (n->st.phase == ON_STARTING) n->st.phase = ON_ROOM;   /* the start was refused */
      mx_unlock(&n->mu);
    }
    break;
  case T_LEFT:
    mx_lock(&n->mu); n->code[0] = 0; n->members = 0; n->st.phase = ON_NONE; n->st.owner = 0; n->st.map = 0; memset(n->st.ids, 0, sizeof n->st.ids); mx_unlock(&n->mu);
    break;
  case T_MATCHSTART:
    logf_(n, "online: match start");
    if (bn >= 1) {
      mx_lock(&n->mu); n->st.me = b[0]; n->st.phase = ON_MATCH;
      n->st.has_arena = bn >= 11 + ON_ARENA_LEN;   /* (me, fighters, tps, seed, limit, then the fight) */
      if (n->st.has_arena) memcpy(n->st.arena, b + 11, ON_ARENA_LEN);
      mx_unlock(&n->mu);
    }
    break;
  case T_RESULT:
    if (bn >= 2) {
      logf_(n, "online: result, winner %d, reason %d", b[0], b[1]);
      mx_lock(&n->mu); n->st.winner = b[0]; n->st.reason = b[1]; n->st.results++; n->st.phase = ON_ENDED; mx_unlock(&n->mu);
    }
    break;
  }
}

/* sleeps ms, waking early when the thread is stopped */
static void nap(OnNet *n, int ms) { for (int i = 0; i < ms && !n->stop; i += 50) on_sleep(50); }

#ifdef _WIN32
static DWORD WINAPI worker(LPVOID arg)
#else
static void *worker(void *arg)
#endif
{
  OnNet *n = arg;
  int backoff = 1000;
  static const int PING_MS = 15000, DEAD_MS = 45000;
  while (!n->stop) {
    char err[200];
    OwsConn *c = ows_connect(n->url, n->ca[0] ? n->ca : NULL, 10000, err, sizeof err);
    if (!c) {
      uint8_t j; ows_random(&j, 1);
      int wait = backoff / 2 + (int)(j * (uint32_t)backoff / 512);   /* 50-100 % of the step: clients do not come back in step */
      mx_lock(&n->mu); n->fails++; mx_unlock(&n->mu);
      logf_(n, "online: %s; again in %d s", err, (wait + 999) / 1000);
      nap(n, wait);
      if (backoff < 30000) backoff *= 2;
      continue;
    }
    mx_lock(&n->mu); n->connects++; mx_unlock(&n->mu);
    uint8_t b[300]; size_t o = frame(b, T_HELLO, 1);
    o = put_bytes(b, o, n->version, strlen(n->version));
    o = put_bytes(b, o, n->cfg.key, 16);
    int alive = ows_send(c, b, o) == 0;
    uint64_t last_rx = ows_now_ms(), last_ping = last_rx;
    while (alive && !n->stop) {
      if (n->kick) { n->kick = 0; logf_(n, "online: dropping the connection (asked)"); break; }
      uint8_t f[Q_FRAME + 8];
      uint32_t len;
      while ((len = q_peek(n, &n->out, f)) > 0) {   /* the game's frames */
        if (ows_send(c, f, len)) { alive = 0; break; }
        q_drop(n, &n->out);
      }
      if (!alive) break;
      uint8_t r[OWS_MAX_MESSAGE < 4096 ? OWS_MAX_MESSAGE : 4096];
      int k = ows_recv(c, r, sizeof r, 10);
      uint64_t now = ows_now_ms();
      if (k < 0) { logf_(n, "online: the connection ended"); break; }
      if (k > 0) {
        last_rx = now;
        look(n, c, r, k);
        if (k <= Q_FRAME && !q_put(n, &n->in, r, (uint32_t)k)) logf_(n, "online: the game is not reading; a frame was dropped");
        if (n->linked) backoff = 1000;
      }
      if (now - last_ping >= (uint64_t)PING_MS) { last_ping = now; if (ows_ping(c)) break; }
      if (ows_heard_ms(c) > last_rx) last_rx = ows_heard_ms(c);   /* pongs: waiting for the other player is quiet */
      if (now - last_rx >= (uint64_t)DEAD_MS) { logf_(n, "online: no answer from the server for %d s", DEAD_MS / 1000); break; }
    }
    mx_lock(&n->mu); n->linked = 0; mx_unlock(&n->mu);
    q_clear(n, &n->out);   /* frames for a connection that is gone (the game sends its state again: orders are states) */
    ows_close(c, n->stop ? 1001 : 1000);
    if (!n->stop) {
      uint8_t j; ows_random(&j, 1);
      nap(n, backoff / 2 + (int)(j * (uint32_t)backoff / 512));
      if (backoff < 30000) backoff *= 2;
    }
  }
#ifdef _WIN32
  return 0;
#else
  return NULL;
#endif
}

OnNet *on_start(const OnConfig *cfg) {
  if (!cfg || !cfg->url || !cfg->url[0]) return NULL;
  OnNet *n = calloc(1, sizeof *n);
  if (!n) return NULL;
  n->cfg = *cfg;
  snprintf(n->url, sizeof n->url, "%s", cfg->url);
  snprintf(n->version, sizeof n->version, "%s", cfg->version ? cfg->version : "dev");
  snprintf(n->ca, sizeof n->ca, "%s", cfg->ca_file ? cfg->ca_file : "");
  snprintf(n->room_arg, sizeof n->room_arg, "%s", cfg->room ? cfg->room : "");
  n->cfg.url = n->url; n->cfg.version = n->version; n->cfg.ca_file = n->ca; n->cfg.room = n->room_arg;
  if (cfg->arena) { memcpy(n->arena, cfg->arena, ON_ARENA_LEN); n->has_arena = 1; }
  n->cfg.arena = NULL;
  n->st.me = -1;
  n->tr.user = n; n->tr.send = tr_send; n->tr.peek = tr_peek; n->tr.drop = tr_drop;
  mx_init(&n->mu);
#ifdef _WIN32
  n->th = CreateThread(NULL, 0, worker, n, 0, NULL);
  if (!n->th) { mx_free(&n->mu); free(n); return NULL; }
#else
  if (pthread_create(&n->th, NULL, worker, n)) { mx_free(&n->mu); free(n); return NULL; }
#endif
  return n;
}

void on_stop(OnNet *n) {
  if (!n) return;
  n->stop = 1;
#ifdef _WIN32
  WaitForSingleObject(n->th, INFINITE); CloseHandle(n->th);
#else
  pthread_join(n->th, NULL);
#endif
  mx_free(&n->mu);
  free(n);
}

static int get_int(OnNet *n, int *p) { mx_lock(&n->mu); int v = *p; mx_unlock(&n->mu); return v; }
int on_linked(OnNet *n) { return n && get_int(n, &n->linked); }
int on_rejected(OnNet *n) { return n && get_int(n, &n->rejected); }
int on_connects(OnNet *n) { return n ? get_int(n, &n->connects) : 0; }
void on_room(OnNet *n, char code[8], int *members) {
  mx_lock(&n->mu); memcpy(code, n->code, 8); *members = n->members; mx_unlock(&n->mu);
}
const OqTransport *on_transport(OnNet *n) { return &n->tr; }
void on_reconnect(OnNet *n) { if (n) n->kick = 1; }

void on_status(OnNet *n, OnStatus *st) {
  memset(st, 0, sizeof *st); st->me = -1;
  if (!n) return;
  mx_lock(&n->mu);
  *st = n->st;
  st->linked = n->linked; st->rejected = n->rejected; st->connects = n->connects; st->members = n->members;
  st->fails = n->fails; memcpy(st->min_version, n->min_version, sizeof st->min_version);
  memcpy(st->code, n->code, sizeof st->code);
  mx_unlock(&n->mu);
}

/* a room command: one frame into the queue to the server (the network thread sends it in order with the game's) */
static int command(OnNet *n, uint8_t type, const void *body, size_t len, int as_str) {
  if (!on_linked(n)) return 0;
  uint8_t b[Q_FRAME]; size_t o = frame(b, type, (uint16_t)(10 + type));
  if (as_str) o = put_bytes(b, o, body, len);
  else if (len) { memcpy(b + o, body, len); o += len; }
  return q_put(n, &n->out, b, (uint32_t)o);
}
int on_create_room(OnNet *n, int screen) {
  uint8_t b[2] = { (uint8_t)(screen >> 8), (uint8_t)screen };
  int ok = command(n, T_CREATE, screen >= 0 ? b : NULL, screen >= 0 ? 2 : 0, 0);
  if (ok) { mx_lock(&n->mu); n->st.error = 0; n->st.me = -1; mx_unlock(&n->mu); }
  return ok;
}
int on_join_room(OnNet *n, const char *code) {
  if (!code || !code[0] || strlen(code) > 7) return 0;
  int ok = command(n, T_JOIN, code, strlen(code), 1);
  if (ok) { mx_lock(&n->mu); n->st.error = 0; n->st.me = -1; mx_unlock(&n->mu); }
  return ok;
}
int on_leave_room(OnNet *n) { return command(n, T_LEAVE, NULL, 0, 0); }
int on_start_match(OnNet *n, const uint8_t *arena) {
  int ok = command(n, T_START, arena, arena ? ON_ARENA_LEN : 0, 0);
  if (ok) { mx_lock(&n->mu); n->st.error = 0; n->st.phase = ON_STARTING; mx_unlock(&n->mu); }
  return ok;
}
int on_surrender(OnNet *n) { return command(n, T_SURRENDER, NULL, 0, 0); }
int on_fighter(OnNet *n, const uint8_t *rec) { return command(n, T_FIGHTER, rec, ON_FIGHTER_LEN, 0); }

void on_mailbox_reset(uint8_t *ram, size_t ram_size) {
  OnlineMailbox *mb = oq_at(ram, ram_size);
  if (mb) oq_init(mb);
}

void on_frame(OnNet *n, uint8_t *ram, size_t ram_size) {
  OnlineMailbox *mb = oq_at(ram, ram_size);
  if (!n || !mb) return;
  if (!oq_header_ok(mb)) oq_init(mb);   /* first frame, after the BIOS cleared RAM, or the game's RAM test */
  oq_pump(mb, &n->tr, on_linked(n));
}

void on_lobby(OnNet *n, uint8_t *ram, size_t ram_size, const uint8_t *arena) {
  OnlineMailbox *mb = oq_at(ram, ram_size);
  if (!n || !mb || !oq_header_ok(mb)) return;
  OnlineLobby *lb = oq_lobby(mb);
  if (lb->cmd_seq != lb->cmd_done) {
    int ok = 0;
    char code[8] = { 0 };
    /* the player's partner as it is now goes with every command but a leave (the server makes the fight of it) */
    if (lb->cmd != OQ_CMD_LEAVE && lb->fighter_set == 1) on_fighter(n, lb->fighter);
    switch (lb->cmd) {
    case OQ_CMD_CREATE:   /* cmd_code: 'M', then the map's screen (u16, little-endian); else a room with no map */
      ok = on_create_room(n, lb->cmd_code[0] == 'M' ? (uint8_t)lb->cmd_code[1] | (uint8_t)lb->cmd_code[2] << 8 : -1);
      break;
    case OQ_CMD_JOIN:
      for (int i = 0; i < 7 && lb->cmd_code[i]; i++) {
        char c = lb->cmd_code[i];
        if (!((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9'))) { code[0] = 0; break; }
        code[i] = c;
      }
      ok = code[0] && on_join_room(n, code);
      break;
    case OQ_CMD_START: ok = on_start_match(n, arena); break;
    case OQ_CMD_LEAVE: ok = on_leave_room(n); break;
    }
    if (!ok) n->lobby_refused++;
    lb->cmd_done = lb->cmd_seq;
  }
  OnStatus st;
  on_status(n, &st);
  lb->linked = (uint8_t)st.linked;
  lb->phase = (uint8_t)st.phase;
  lb->members = (uint8_t)st.members;
  lb->owner = (uint8_t)st.owner;
  lb->map = (uint8_t)(st.map > 0 && st.map < 256 ? st.map : 0);
  lb->me = st.me < 0 ? 255 : (uint8_t)st.me;
  lb->winner = (uint8_t)st.winner;
  lb->reason = (uint8_t)st.reason;
  lb->results = (uint8_t)st.results;
  lb->error = (uint8_t)st.error;
  lb->errors = (uint8_t)(st.errors + n->lobby_refused);
  memcpy(lb->code, st.code, sizeof lb->code);
  lb->code[7] = 0;
  lb->magic = OQ_LOBBY_MAGIC;
}

int on_load_key(const char *dir, uint8_t key[16]) {
  char p[1200]; snprintf(p, sizeof p, "%s/online.key", dir);
  FILE *f = fopen(p, "rb");
  if (f) {
    size_t got = fread(key, 1, 16, f); fclose(f);
    if (got == 16) return 0;
  }
  if (ows_random(key, 16)) return -1;
  f = fopen(p, "wb");
  if (!f) return -1;
  size_t put = fwrite(key, 1, 16, f);
  return fclose(f) == 0 && put == 16 ? 0 : -1;
}

/* the player's notice (on_notice): what the server's answers mean for the person at the console */
static void upper_into(char *out, size_t n, const char *s) {   /* the host font has capitals, digits and . - : only */
  size_t o = 0;
  for (; *s && o + 1 < n; s++) {
    char c = *s >= 'a' && *s <= 'z' ? (char)(*s - 32) : *s;
    if ((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '.' || c == '-') out[o++] = c;
  }
  out[o] = 0;
}

int on_notice(const OnStatus *st, char *text, size_t n, int *key) {
  int kind = ON_N_NONE, k = 0;
  if (n) text[0] = 0;
  if (!st || !n) return ON_N_NONE;
  if (st->rejected) {
    char v[24]; upper_into(v, sizeof v, st->min_version);
    kind = ON_N_VERSION;
    if (v[0]) snprintf(text, n, "TO PLAY ONLINE YOU NEED THE LATEST VERSION:\nUPDATE TO %s", v);
    else snprintf(text, n, "TO PLAY ONLINE YOU NEED THE LATEST VERSION:\nPLEASE UPDATE");
  } else if (st->results && st->reason == 4 && st->phase == ON_ENDED) {   /* ReasonVersion: the game builds differ */
    kind = ON_N_MISMATCH; k = st->results;
    snprintf(text, n, "YOUR GAME VERSION DIFFERS FROM THE SERVER:\nUPDATE TO PLAY ONLINE");
  } else if (st->error == 20) {   /* ErrClosed */
    kind = ON_N_CLOSED; k = st->errors;
    snprintf(text, n, "ONLINE IS CLOSED FOR MAINTENANCE:\nTRY AGAIN LATER");
  } else if (st->error == 21) {   /* ErrTooMany */
    kind = ON_N_FULL; k = st->errors;
    snprintf(text, n, "THE ONLINE SERVER IS FULL:\nTRY AGAIN LATER");
  } else if (!st->linked && st->connects == 0 && st->fails >= 2) {
    kind = ON_N_UNREACHABLE;
    snprintf(text, n, "CANNOT REACH THE ONLINE SERVER:\nCHECK YOUR CONNECTION");
  }
  if (key) *key = kind * 100000 + k;
  return kind;
}
