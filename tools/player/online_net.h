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
  /* Until the game has its own room screens: NULL none; "new" creates a room and starts the match when it is full;
   * anything else is a room code to join. Done once per program run (after a reconnect the server puts the player
   * back in its match by the key). */
  const char *room;
  void (*log)(const char *line);   /* NULL: none. Called from the network thread. */
} OnConfig;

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
/* After a reset or a state load: the RAM's mailbox is stale; write a fresh header. */
void on_mailbox_reset(uint8_t *ram, size_t ram_size);

/* The install key: 16 random bytes in dir/online.key, made on first use. 0 done. Never logged. */
int on_load_key(const char *dir, uint8_t key[16]);
#endif
