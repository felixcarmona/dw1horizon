/* Online battles: Horizon Play's side of the link (docs/player.md, "Online"). A network thread keeps one WebSocket
 * connection to the server (online_ws.c), says hello with the install key, reconnects with backoff when it drops,
 * and passes frames through two queues; the main thread moves them between those queues and the game's mailbox
 * (online_queue.h) once per console frame. No SDL here: the test driver (test_online_net.c) links it alone. */
#ifndef ONLINE_NET_H
#define ONLINE_NET_H
#include <stddef.h>
#include <stdint.h>
#include "online_queue.h"

typedef struct OnNet OnNet;

typedef struct {
  const char *url;       /* ws://... or wss://... */
  const char *version;   /* the player's version (the server's version gate) */
  const char *ca_file;   /* NULL: the built-in roots */
  uint8_t key[16];       /* the install key (on_load_key) */
  /* For tests and the command line (the room screens use the commands below): NULL none; "new" creates a room and
   * starts the match when it is full; anything else is a room code to join. Done once per program run (after a
   * reconnect the server puts the player back in its match by the key). */
  const char *room;
  /* the fight (ON_ARENA_LEN bytes, an arena of online_arenas.h), or NULL for a test match with no game: with room "new"
   * it is sent in TStartMatch when the room is full; either way this player's partner (TFighter) is its fighter 0
   * when it makes the room, else its fighter 1 */
  const uint8_t *arena;
  void (*log)(const char *line);   /* NULL: none. Called from the network thread. */
} OnConfig;

#define ON_ARENA_LEN 86   /* the fight in TStartMatch: screen, the arena's half sizes, two 40-byte fighters */
#define ON_FIGHTER_LEN 40 /* one fighter (TFighter: a player's partner) */

/* What the room screens show (on_status). phase: */
enum { ON_NONE,        /* in no room */
       ON_ROOM,        /* in a room, no match yet */
       ON_STARTING,    /* this player asked for the start (TStartMatch sent), no answer yet */
       ON_MATCH,       /* TMatchStart came: the fight is armed in the game (walk into the arena's wild Digimon) */
       ON_ENDED };     /* TResult came (winner, reason); still in the room: another match can start */
typedef struct {
  int linked, rejected, connects;
  int fails;                    /* connection attempts that failed (nobody listening, no network) */
  char min_version[24];         /* with rejected: the oldest version the server accepts ("0.0.12") */
  char my_id[24];               /* the public id from TWelcome ("" before) */
  char code[8];                 /* the room ("" none) */
  int members, owner;           /* owner: this player is the room's first member (only it starts a match) */
  int map;                      /* the room's map: its screen + 1 (TRoomCreated, TRoomState), 0 none */
  char ids[2][24];              /* the members' ids, in fighter order */
  int phase, me;                /* me: this player's fighter (TMatchStart), -1 before one */
  int winner, reason;           /* the last TResult: winner 0/1 (255 a draw), reason (proto Reason*) */
  int results;                  /* TResults so far (a new one shows the result) */
  int error;                    /* the last TError's code (0 none) and its text */
  char error_text[64];
  int errors;                   /* TErrors so far */
  int has_arena;                /* the last TMatchStart carried a fight: these bytes (online_arenas.h names it) */
  uint8_t arena[ON_ARENA_LEN];
} OnStatus;
void on_status(OnNet *n, OnStatus *st);
/* What the person at the console should be told, from a status (Horizon Play draws it over the game: capitals, digits
 * and . - : only; up to two lines split by '\n'). Returns a kind (ON_N_*, 0 nothing to say); *key changes whenever the
 * same kind should be shown again (a new refusal, a new result). */
enum { ON_N_NONE, ON_N_VERSION,      /* the server refused this version: update (carries the minimum version) */
       ON_N_MISMATCH,                /* a match ended for reason 4: the game builds differ */
       ON_N_CLOSED,                  /* maintenance / kill switch */
       ON_N_FULL,                    /* the server's limits */
       ON_N_UNREACHABLE };           /* no connection could be made (two attempts so far) */
int on_notice(const OnStatus *st, char *text, size_t n, int *key);
/* The room commands (main thread): each queues one frame for the server while the link is up (1), else 0. */
int on_create_room(OnNet *n, int screen /* the room's map, -1 none */);
int on_join_room(OnNet *n, const char *code);
int on_leave_room(OnNet *n);
int on_start_match(OnNet *n, const uint8_t *arena /* ON_ARENA_LEN bytes, or NULL */);
int on_surrender(OnNet *n);
/* TFighter: this player's partner (ON_FIGHTER_LEN bytes, a fighter record); the server takes each fighter of a fight
 * from its player's last one */
int on_fighter(OnNet *n, const uint8_t *rec);

OnNet *on_start(const OnConfig *cfg);   /* starts the network thread (copies cfg) */
void on_stop(OnNet *n);                 /* closes the connection ("going away") and joins the thread */
int on_linked(OnNet *n);                /* hello answered and the connection up */
int on_rejected(OnNet *n);              /* the server refused this version: no more tries */
/* the room code this program created or joined ("" none yet), and its member count from the last room state */
void on_room(OnNet *n, char code[8], int *members);
int on_connects(OnNet *n);              /* connections made so far (1 + reconnects) */
const OqTransport *on_transport(OnNet *n);   /* for oq_pump */
void on_reconnect(OnNet *n);            /* drops the connection now; it is made again with backoff (tests, a retry button) */

/* Once per console frame on the main thread, with the core's system RAM: (re)writes the mailbox header when it is not
 * the host's, then pumps. Nothing happens with less than 8 MB. */
void on_frame(OnNet *n, uint8_t *ram, size_t ram_size);
/* Once per console frame after on_frame: the lobby block (online_queue.h) for the in-game room menu. Carries out a new
 * command of the game's (create, join with its code, start with `arena`, ON_ARENA_LEN bytes or NULL; leave) and writes
 * the room's state for it. Nothing happens with less than 8 MB or without a mailbox header. */
void on_lobby(OnNet *n, uint8_t *ram, size_t ram_size, const uint8_t *arena);
/* After a reset or a state load: the RAM's mailbox is stale; write a fresh header. */
void on_mailbox_reset(uint8_t *ram, size_t ram_size);

/* The install key: 16 random bytes in dir/online.key, made on first use. 0 done. Never logged. */
int on_load_key(const char *dir, uint8_t key[16]);
#endif
