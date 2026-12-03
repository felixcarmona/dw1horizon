/* Horizon Play's online link against the real server (Linux, macOS, Windows).
 *
 *   (cd server/online && go build -o /tmp/online-server ./cmd/online-server)
 *   gcc -O1 -Wall -pthread -fsanitize=address,undefined -o /tmp/onet tools/player/test_online_net.c \
 *       tools/player/online_net.c tools/player/online_ws.c tools/player/online_queue.c
 *   /tmp/onet /tmp/online-server 18431 [wss [DIR]]
 *
 * Windows (the same test; plan 2.8): the server built with GOOS=windows, the test with MinGW or MSVC and -lws2_32
 * -lbcrypt; run here under wine, in CI on windows-2022.
 *
 * It starts the server itself (a stand-in referee whose hash is the one below), then two players, each with its own
 * network thread and its own 8 MB "RAM" whose mailbox a small stand-in for the game reads and writes as the game does:
 * A creates a room, B joins its code, A starts the match when it is full; both run every tick from the server, send
 * their pad as a state and the hash of each tick. A sends one wrong hash on purpose (the server must say desync). B's
 * connection is dropped in the middle of the match: B comes back with the same key and gets the ticks it missed. After
 * the match the server is killed and started again: both reconnect by themselves with backoff, under the same ids.
 * With "wss" the server gets a self-signed certificate (made with openssl) and the players trust it through ca_file. */
#include "online_net.h"
#include "online_ws.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
/* the same test on Windows (CI, and wine here): the server is a process started and terminated with Win32 calls */
#include <windows.h>
#include <direct.h>
typedef HANDLE Proc;
static void msleep(int ms) { Sleep(ms); }
static void mk(const char *d) { _mkdir(d); }
static Proc spawn(char *const *argv) {
  char line[2048] = ""; STARTUPINFOA si; PROCESS_INFORMATION pi;
  for (int i = 0; argv[i]; i++) { strcat(line, i ? " \"" : "\""); strcat(line, argv[i]); strcat(line, "\""); }
  memset(&si, 0, sizeof si); si.cb = sizeof si;
  if (!CreateProcessA(NULL, line, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) return NULL;
  CloseHandle(pi.hThread);
  return pi.hProcess;
}
static void stop(Proc p, int hard) { (void)hard; TerminateProcess(p, 1); WaitForSingleObject(p, INFINITE); CloseHandle(p); }
static CRITICAL_SECTION log_mu;
static void lock_init(void) { InitializeCriticalSection(&log_mu); }
static void lock(void) { EnterCriticalSection(&log_mu); }
static void unlock(void) { LeaveCriticalSection(&log_mu); }
#else
#include <pthread.h>
#include <signal.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>
typedef pid_t Proc;
static void msleep(int ms) { usleep(ms * 1000); }
static void mk(const char *d) { mkdir(d, 0777); }
static Proc spawn(char *const *argv) {
  pid_t p = fork();
  if (!p) { execv(argv[0], argv); _exit(127); }
  return p > 0 ? p : 0;
}
static void stop(Proc p, int hard) { kill(p, hard ? SIGKILL : SIGTERM); waitpid(p, NULL, 0); }
static pthread_mutex_t log_mu = PTHREAD_MUTEX_INITIALIZER;
static void lock_init(void) {}
static void lock(void) { pthread_mutex_lock(&log_mu); }
static void unlock(void) { pthread_mutex_unlock(&log_mu); }
#endif

static Proc server;
static char dir[400], cert[480], key[480], saves[480];
static Proc server2;   /* the version-gate test's server */
static void kill_server(void) { if (server) { stop(server, 1); server = 0; } if (server2) { stop(server2, 1); server2 = 0; } }
#define CHECK(c) do { if (!(c)) { fprintf(stderr, "FAILED %s:%d: %s\n", __FILE__, __LINE__, #c); kill_server(); exit(1); } } while (0)

static char ids[16][32]; static int nids;
static void logline(const char *s) {
  lock();
  printf("  %s\n", s); fflush(stdout);
  const char *p = strstr(s, "connected as ");
  if (p && nids < 16) snprintf(ids[nids++], sizeof ids[0], "%s", p + 13);
  unlock();
}

/* the stand-in referee's hash (server/online/server/referees.go CountRef): FNV-1a of the last hash and the pads */
static uint32_t step_hash(uint32_t h, const uint32_t *pads, int n) {
  uint8_t b[4 + 4 * 4]; int k = 0;
  b[k++] = h >> 24; b[k++] = h >> 16; b[k++] = h >> 8; b[k++] = h;
  for (int i = 0; i < n; i++) { b[k++] = pads[i] >> 24; b[k++] = pads[i] >> 16; b[k++] = pads[i] >> 8; b[k++] = pads[i]; }
  uint32_t x = 2166136261u;
  for (int i = 0; i < k; i++) { x ^= b[i]; x *= 16777619u; }
  return x;
}
static uint32_t be32(const uint8_t *p) { return (uint32_t)p[0] << 24 | p[1] << 16 | p[2] << 8 | p[3]; }

/* a stand-in for the game's side of the mailbox */
typedef struct {
  const char *name; uint8_t *ram; OnlineMailbox *mb; OnNet *net;
  int starts, in_match, results, desyncs, me, winner, reason, bad_hash_at, dupes, lobby;
  uint32_t next, h, pad, seed, limit;
} Game;

static int push(Game *g, uint8_t type, const uint8_t *body, int n) {
  uint8_t f[64] = {1, type, 0, 0}; memcpy(f + 4, body, n);
  return oq_push(g->mb->out, &g->mb->out_head, g->mb->out_tail, f, 4 + n);
}

static void game_frame(Game *g) {
  g->mb->flags |= OQ_GAME_ONLINE;
  uint8_t f[OQ_MAX_FRAME];
  for (int r = 0; r < 3; r++) {   /* like the game: a few frames a console frame */
    int n = oq_pop(g->mb->in, g->mb->in_head, &g->mb->in_tail, f, sizeof f);
    if (n < 4) break;
    const uint8_t *b = f + 4;
    switch (f[1]) {
    case 70:   /* TMatchStart: me, fighters, tps, seed, time limit */
      CHECK(n == 4 + 11);
      if (g->in_match) { CHECK(be32(b + 3) == g->seed); break; }   /* sent again after a reconnect */
      g->starts++; g->in_match = 1; g->me = b[0]; g->seed = be32(b + 3); g->limit = be32(b + 7);
      CHECK(b[1] == 2 && b[2] == 20);
      g->next = 1; g->h = 2166136261u;
      break;
    case 71: {   /* TTick: tick, fighters, pads */
      CHECK(g->in_match && n == 4 + 4 + 1 + 8);
      uint32_t t = be32(b);
      if (t < g->next) { g->dupes++; break; }   /* replayed after a reconnect: already run */
      CHECK(t == g->next);
      uint32_t pads[2] = {be32(b + 5), be32(b + 9)};
      g->h = step_hash(g->h, pads, 2);
      g->next++;
      uint8_t hb[8] = {t >> 24, t >> 16, t >> 8, t};
      uint32_t h = t == (uint32_t)g->bad_hash_at ? g->h ^ 1 : g->h;
      hb[4] = h >> 24; hb[5] = h >> 16; hb[6] = h >> 8; hb[7] = h;
      CHECK(push(g, 7, hb, 8));
      if (t % 25 == 0) {   /* a new pad state now and then */
        g->pad = (g->pad * 1103515245u + 12345u) ^ (uint32_t)g->me;
        uint8_t pb[4] = {g->pad >> 24, g->pad >> 16, g->pad >> 8, g->pad};
        CHECK(push(g, 6, pb, 4));
      }
      break;
    }
    case 72: g->desyncs++; break;
    case 73: g->results++; g->in_match = 0; g->winner = b[0]; g->reason = b[1]; break;
    }
  }
}

static void start_server(const char *bin, const char *port, int tls) {
  char addr[64]; snprintf(addr, sizeof addr, "127.0.0.1:%s", port);
  char *argv[16] = {(char *)bin, "-addr", addr, "-test-referee-ticks", "200", "-tps", "20", NULL};
  if (tls) { argv[7] = "-cert"; argv[8] = cert; argv[9] = "-key"; argv[10] = key; argv[11] = NULL; }
  server = spawn(argv);
  CHECK(server);
  msleep(tls ? 600 : 400);
}

static void run_frames(Game *g, int ng, int ms) {
  for (int t = 0; t < ms; t += 16) {
    for (int i = 0; i < ng; i++) {
      on_frame(g[i].net, g[i].ram, 8 << 20);
      if (g[i].lobby) on_lobby(g[i].net, g[i].ram, 8 << 20, NULL);
      game_frame(&g[i]);
    }
    msleep(16);
  }
}

/* the in-game room menu's side of the lobby block: one command, then frames until it is carried out */
static void lobby_cmd(Game *g, int ng, Game *who, int cmd, const char *code) {
  OnlineLobby *lb = oq_lobby(who->mb);
  memset(lb->cmd_code, 0, sizeof lb->cmd_code);
  if (code) memcpy(lb->cmd_code, code, strlen(code) < 7 ? strlen(code) : 7);
  lb->cmd = (uint8_t)cmd; lb->cmd_seq++;
  for (int t = 0; t < 100 && lb->cmd_done != lb->cmd_seq; t++) run_frames(g, ng, 16);
  CHECK(lb->cmd_done == lb->cmd_seq);
}
#define LOBBY_UNTIL(cond) do { for (int t_ = 0; t_ < 2000 && !(cond); t_++) run_frames(l, 2, 16); CHECK(cond); } while (0)

int main(int argc, char **argv) {
  if (argc < 3) { fprintf(stderr, "usage: %s SERVER_BINARY PORT [wss [DIR]]\n", argv[0]); return 2; }
  int tls = argc > 3 && !strcmp(argv[3], "wss");
  /* its files (the install key, the certificate): DIR, else $TMPDIR / %TEMP%, else /tmp */
  const char *base = argc > 4 ? argv[4] : getenv("TMPDIR") ? getenv("TMPDIR") : getenv("TEMP") ? getenv("TEMP") : "/tmp";
  snprintf(dir, sizeof dir, "%s/onet-%s", base, argv[2]);
  snprintf(cert, sizeof cert, "%s/cert.pem", dir); snprintf(key, sizeof key, "%s/key.pem", dir);
  snprintf(saves, sizeof saves, "%s/saves", dir);
  mk(dir); mk(saves);
  lock_init();
  if (tls && !ows_has_tls()) { puts("online_net: this build has no TLS (HORIZON_ONLINE_TLS); wss skipped"); return 0; }
  char url[128]; snprintf(url, sizeof url, "%s://localhost:%s/ws", tls ? "wss" : "ws", argv[2]);
  if (tls) {
    char cmd[1400];
    snprintf(cmd, sizeof cmd, "openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 1 -subj /CN=localhost "
             "-addext subjectAltName=DNS:localhost -keyout \"%s\" -out \"%s\"", key, cert);
    CHECK(system(cmd) == 0);
  }

  /* the install key: made once, the same afterwards */
  char keyfile[520]; snprintf(keyfile, sizeof keyfile, "%s/online.key", saves); remove(keyfile);
  uint8_t k1[16], k2[16];
  CHECK(on_load_key(saves, k1) == 0 && on_load_key(saves, k2) == 0 && !memcmp(k1, k2, 16));

  /* a wrong certificate is refused (the server is not up yet: also the refused-connection path) */
  char err[200];
  CHECK(!ows_connect(url, NULL, 2000, err, sizeof err));
  printf("  no server: %s\n", err);

  start_server(argv[1], argv[2], tls);
  if (tls) {   /* the built-in roots do not trust a self-signed certificate */
    OwsConn *c = ows_connect(url, NULL, 3000, err, sizeof err);
    CHECK(!c); printf("  untrusted certificate: %s\n", err);
  }

  static Game g[2];
  g[0].name = "A"; g[1].name = "B"; g[0].bad_hash_at = 10; g[1].bad_hash_at = -1;
  for (int i = 0; i < 2; i++) {
    g[i].ram = calloc(8 << 20, 1); CHECK(g[i].ram);
    g[i].mb = oq_at(g[i].ram, 8 << 20);
  }
  OnConfig ca = {0}; ca.url = url; ca.version = "dev"; ca.log = logline; ca.room = "new";
  ca.ca_file = tls ? cert : NULL;
  memcpy(ca.key, k1, 16);
  g[0].net = on_start(&ca);
  CHECK(g[0].net);

  /* A has a room: B joins its code */
  char code[8] = ""; int members = 0;
  for (int t = 0; t < 300 && !code[0]; t++) { run_frames(g, 1, 16); on_room(g[0].net, code, &members); }
  CHECK(code[0] && on_linked(g[0].net));
  run_frames(g, 1, 16);
  CHECK(oq_header_ok(g[0].mb) && (g[0].mb->flags & OQ_HOST_LINK));
  printf("  room %s\n", code);
  OnConfig cb = ca; cb.room = code; ows_random(cb.key, 16);
  g[1].net = on_start(&cb);
  CHECK(g[1].net);

  /* the match runs: drop B's connection in the middle */
  int kicked = 0;
  for (int t = 0; t < 2000 && (g[0].results == 0 || g[1].results == 0); t++) {
    run_frames(g, 2, 16);
    if (!kicked && g[1].next > 60) { kicked = 1; on_reconnect(g[1].net); }
  }
  for (int i = 0; i < 2; i++)
    printf("  %s: fighter %d, ticks %u, results %d (winner %d, reason %d), desyncs %d, replayed ticks skipped %d, connects %d\n",
           g[i].name, g[i].me, g[i].next - 1, g[i].results, g[i].winner, g[i].reason, g[i].desyncs, g[i].dupes, on_connects(g[i].net));
  CHECK(kicked && g[0].starts == 1 && g[1].starts == 1 && g[0].me != g[1].me);
  CHECK(g[0].next - 1 == 200 && g[1].next - 1 == 200);   /* every tick, in order, B's included */
  CHECK(g[0].h == g[1].h);
  CHECK(g[0].results == 1 && g[1].results == 1 && g[0].reason == g[1].reason);
  CHECK(g[0].desyncs == 1 && g[1].desyncs == 0);   /* A's wrong hash at tick 10, nothing else */
  CHECK(on_connects(g[1].net) == 2 && g[1].dupes > 0);
  CHECK(g[0].limit == 3 * 60 * 20);   /* the default time limit (3 min at 20 ticks/s) */

  /* the server dies and comes back: both reconnect with backoff, under the same ids */
  kill_server();
  run_frames(g, 2, 1500);
  CHECK(!on_linked(g[0].net) && !on_linked(g[1].net));
  CHECK(!(g[0].mb->flags & OQ_HOST_LINK));   /* the game sees the link is down */
  start_server(argv[1], argv[2], tls);
  for (int t = 0; t < 600 && !(on_linked(g[0].net) && on_linked(g[1].net)); t++) run_frames(g, 2, 16);
  CHECK(on_linked(g[0].net) && on_linked(g[1].net) && on_connects(g[0].net) >= 2 && on_connects(g[1].net) >= 3);
  run_frames(g, 2, 16);
  CHECK(g[0].mb->flags & OQ_HOST_LINK);
  lock();
  int distinct = 0;
  for (int i = 0; i < nids; i++) { int seen = 0; for (int j = 0; j < i; j++) seen |= !strcmp(ids[i], ids[j]); distinct += !seen; }
  printf("  %d welcomes, %d distinct ids\n", nids, distinct);
  CHECK(nids >= 5 && distinct == 2);
  unlock();

  /* a state load brings back an old mailbox: the header is written again */
  g[0].mb->in_tail = 5000; on_frame(g[0].net, g[0].ram, 8 << 20); CHECK(oq_header_ok(g[0].mb));
  on_mailbox_reset(g[0].ram, 8 << 20); CHECK(oq_header_ok(g[0].mb) && g[0].mb->flags == 0);

  on_stop(g[0].net); on_stop(g[1].net);

  /* the in-game room menu: two players with no room on the command line make, join, start and leave a room only
   * through the lobby block */
  static Game l[2];
  l[0].name = "C"; l[1].name = "D";
  for (int i = 0; i < 2; i++) {
    l[i].ram = calloc(8 << 20, 1); CHECK(l[i].ram);
    l[i].mb = oq_at(l[i].ram, 8 << 20); l[i].lobby = 1; l[i].bad_hash_at = -1;
    OnConfig c = ca; c.room = NULL; ows_random(c.key, 16);
    l[i].net = on_start(&c); CHECK(l[i].net);
  }
  OnlineLobby *lc = oq_lobby(l[0].mb), *ld = oq_lobby(l[1].mb);
  LOBBY_UNTIL(lc->magic == OQ_LOBBY_MAGIC && lc->linked && ld->linked);
  CHECK(lc->phase == ON_NONE && !lc->code[0]);
  lobby_cmd(l, 2, &l[0], OQ_CMD_CREATE, "M\x0b");   /* a room on a map: screen 11 */
  LOBBY_UNTIL(lc->code[0] && lc->phase == ON_ROOM && lc->owner);
  CHECK(lc->map == 12);
  char lcode[8]; memcpy(lcode, lc->code, 8);
  printf("  lobby room %s\n", lcode);
  int e0 = ld->errors;
  lobby_cmd(l, 2, &l[1], OQ_CMD_JOIN, "ab-1");   /* not a code: refused by the host, nothing sent */
  LOBBY_UNTIL(ld->errors == e0 + 1 && ld->phase == ON_NONE);
  lobby_cmd(l, 2, &l[1], OQ_CMD_JOIN, lcode);
  LOBBY_UNTIL(lc->members == 2 && ld->members == 2 && ld->phase == ON_ROOM && !ld->owner && !strcmp(ld->code, lcode));
  CHECK(ld->map == 12);   /* the joiner is told the room's map */
  lobby_cmd(l, 2, &l[0], OQ_CMD_START, NULL);
  LOBBY_UNTIL(lc->results == 1 && ld->results == 1);
  printf("  lobby match: C fighter %d, D fighter %d, ticks %u/%u, winner %d, reason %d\n", lc->me, ld->me, l[0].next - 1,
         l[1].next - 1, lc->winner, lc->reason);
  CHECK(l[0].starts == 1 && l[1].starts == 1 && l[0].h == l[1].h && l[0].next - 1 == 200 && l[1].next - 1 == 200);
  CHECK(lc->phase == ON_ENDED && ld->phase == ON_ENDED && lc->winner == ld->winner && lc->me != ld->me);
  lobby_cmd(l, 2, &l[1], OQ_CMD_LEAVE, NULL);
  LOBBY_UNTIL(ld->phase == ON_NONE && !ld->code[0] && lc->members == 1);
  lobby_cmd(l, 2, &l[0], OQ_CMD_LEAVE, NULL);
  LOBBY_UNTIL(lc->phase == ON_NONE && !lc->code[0]);
  for (int i = 0; i < 2; i++) { on_stop(l[i].net); free(l[i].ram); }

  /* the notices (on_notice): a server that wants 0.0.12 refuses 0.0.11 and says so; kill switch; nobody listening */
  {
    int port2 = atoi(argv[2]) + 1; char p2[16], addr2[64], mfile[600];
    snprintf(p2, sizeof p2, "%d", port2); snprintf(addr2, sizeof addr2, "127.0.0.1:%s", p2);
    snprintf(mfile, sizeof mfile, "%s/closed", dir); remove(mfile);
    char *a2[20] = {argv[1], "-addr", addr2, "-test-referee-ticks", "200", "-tps", "20", "-min-version", "0.0.12",
                    "-maintenance-file", mfile, NULL};
    int na = 11;
    if (tls) { a2[na++] = "-cert"; a2[na++] = cert; a2[na++] = "-key"; a2[na++] = key; a2[na] = NULL; }
    char url2[128]; snprintf(url2, sizeof url2, "%s://localhost:%s/ws", tls ? "wss" : "ws", p2);
    /* nobody listening yet: after two failed attempts the notice says the server cannot be reached */
    OnConfig oc = {0}; oc.url = url2; oc.version = "0.0.11"; oc.log = logline; oc.ca_file = tls ? cert : NULL;
    CHECK(!on_load_key(saves, oc.key));
    OnNet *old = on_start(&oc);
    CHECK(old);
    OnStatus st; char text[160]; int key1 = 0;
    for (int t = 0; t < 200; t++) { on_status(old, &st); if (st.fails >= 2) break; msleep(50); }
    CHECK(st.fails >= 2 && !st.linked);
    CHECK(on_notice(&st, text, sizeof text, &key1) == ON_N_UNREACHABLE);
    printf("  notice (no server): %s\n", text);
    CHECK(strstr(text, "CANNOT REACH"));
    server2 = spawn(a2); CHECK(server2); msleep(tls ? 600 : 400);
    for (int t = 0; t < 400 && !on_rejected(old); t++) msleep(50);
    CHECK(on_rejected(old) && !on_linked(old));
    on_status(old, &st);
    CHECK(!strcmp(st.min_version, "0.0.12"));
    CHECK(on_notice(&st, text, sizeof text, &key1) == ON_N_VERSION);
    printf("  notice (too old): %s\n", text);
    CHECK(strstr(text, "0.0.12") && strstr(text, "LATEST VERSION"));
    CHECK(strchr(text, '\n') && strlen(text) < sizeof text);
    on_stop(old);
    /* a current client is accepted; closed for maintenance: creating a room says so */
    oc.version = "0.0.12";
    OnNet *cur = on_start(&oc);
    CHECK(cur);
    for (int t = 0; t < 200 && !on_linked(cur); t++) msleep(50);
    CHECK(on_linked(cur) && !on_rejected(cur));
    on_status(cur, &st);
    CHECK(on_notice(&st, text, sizeof text, NULL) == ON_N_NONE && !text[0]);
    FILE *mf = fopen(mfile, "w"); CHECK(mf); fclose(mf);
    CHECK(on_create_room(cur, -1));
    for (int t = 0; t < 100; t++) { on_status(cur, &st); if (st.error) break; msleep(50); }
    CHECK(st.error == 20);
    int ck = on_notice(&st, text, sizeof text, &key1);
    printf("  notice (kill switch): %s\n", text);
    CHECK(ck == ON_N_CLOSED && strstr(text, "MAINTENANCE"));
    remove(mfile);
    /* a match that ended for reason 4 (a different game build) */
    OnStatus fake = st; fake.error = 0; fake.results = 1; fake.reason = 4; fake.phase = ON_ENDED;
    CHECK(on_notice(&fake, text, sizeof text, &key1) == ON_N_MISMATCH && strstr(text, "UPDATE"));
    printf("  notice (build differs): %s\n", text);
    on_stop(cur);
    stop(server2, 0); server2 = 0;
  }

  stop(server, 0); server = 0;
  free(g[0].ram); free(g[1].ram);
  printf("online_net (%s): ok\n", tls ? "wss" : "ws");
  return 0;
}
