/* Stream effects in the player: one shared queue (stream_queue.c) filled by input threads, emptied by the frame loop
 * (stream.c applies the effects between frames). The first input is a small HTTP server on 127.0.0.1 only: the test
 * panel, and the way TikFinity, Streamer.bot, SAMMI or any tool can send an effect with a GET request. Off unless the
 * player is started with --stream PORT (or stream=PORT in options.txt). */
#ifndef STREAM_HOST_H
#define STREAM_HOST_H
#include <stddef.h>
#include <stdint.h>

/* starts the queue and the server; key_file: where the secret key is kept (made when missing; every request needs it,
 * so a web page in the streamer's browser cannot fire effects). 0 done. */
int sh_start(int port, const char *key_file, void (*log)(const char *));
void sh_stop(void);
/* the frame loop, after every core.run(): ram/size the machine's RAM; blocked: 1 when something else owns the RAM
 * (an online fight, a rolling snapshot, a menu) */
void sh_tick(uint8_t *ram, size_t size, int blocked);
/* forget the game's table (after a reset or a loaded state): it is looked for again */
void sh_reset(void);
/* an effect asked from inside the player (tests, scripts): the reply text */
const char *sh_request(const char *platform, const char *user, const char *id, int amount);
int sh_running(void);
#endif
