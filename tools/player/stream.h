/* Stream effects: viewers act on the game. The game only carries a table of addresses (MOD_ST in mod_lab.c: the
 * partner's care record and stats, the bits, the words that say the player is free); the effects themselves are
 * applied here, between frames, to the machine's RAM. No SDL, no network: the test driver links this file alone. */
#ifndef STREAM_H
#define STREAM_H
#include <stddef.h>
#include <stdint.h>

#define ST_MARKER 0x54535A48u   /* "HZST", word 0 of the game's table */
#define ST_VERSION 1u

/* what an effect did */
typedef enum { ST_DONE = 0, ST_NOT_NOW, ST_UNKNOWN, ST_REFUSED, ST_NO_GAME } StResult;

typedef struct {
  uint8_t *ram; size_t size;                /* the machine's RAM */
  uint32_t care, stats, bits, paused, tamer, state, menu, species;   /* offsets into ram (0: absent) */
  uint32_t table;                           /* where the table itself is (its marker), to check it is still there */
} StGame;

/* Looks for the game's table in the RAM (the marker, the version, the structure sizes). 1 found, 0 not. */
int st_attach(StGame *g, uint8_t *ram, size_t size);
/* 1 when the player is free: the script paused, no tamer or game state running, no menu (the quick save rule) */
/* 1 when the table is still where it was found (a reset or a loaded state may have changed the RAM) */
int st_alive(const StGame *g);
int st_free(const StGame *g);
/* Applies the effect with that id. arg: the effect's amount (0: its default). Writes a short line for the overlay. */
StResult st_apply(const StGame *g, const char *id, int arg, char *msg, size_t msgn);
/* the effect catalogue: id, whether it is good (+1), bad (-1) or neutral (0), and the default amount */
typedef struct { const char *id; int8_t kind; int16_t dflt; const char *text; } StEffect;
const StEffect *st_effects(size_t *count);
#endif
