/* Offline test of stream.c: a fake console RAM with the game's table, no game, no network.
 * cc -Wall -Wextra -o /tmp/test_stream test_stream.c stream.c && /tmp/test_stream */
#include "stream.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)
static void w32(uint8_t *r, uint32_t o, uint32_t v) { memcpy(r + o, &v, 4); }
static uint32_t r32(uint8_t *r, uint32_t o) { uint32_t v; memcpy(&v, r + o, 4); return v; }
static int r16(uint8_t *r, uint32_t o) { int16_t v; memcpy(&v, r + o, 2); return v; }
static void w16(uint8_t *r, uint32_t o, int v) { int16_t x = v; memcpy(r + o, &x, 2); }
enum { TBL = 0x40000, CARE = 0x50000, STATS = 0x51000, BITS = 0x52000, PAUSED = 0x52010, TAMER = 0x52020, STATE = 0x52021, MENU = 0x52030, SPEC = 0x52040 };
static uint8_t *make(uint32_t care_size) {
  uint8_t *r = calloc(1, 0x800000);
  uint32_t t[12] = { 0x54535A48, 1, 0x80000000u | CARE, 0x80000000u | STATS, 0x80000000u | BITS, 0x80000000u | PAUSED,
                     0x80000000u | TAMER, 0x80000000u | STATE, 0x80000000u | MENU, 0x80000000u | SPEC, care_size, 32 };
  memcpy(r + TBL, t, sizeof t);
  w32(r, PAUSED, 1);   /* free: paused 1, tamer 0, state 0, menu 0 */
  return r;
}
int main(void) {
  StGame g; char msg[64];
  uint8_t *r = make(132);
  CHECK(st_attach(&g, r, 0x800000));
  CHECK(st_free(&g));
  w32(r, BITS, 1000);
  CHECK(st_apply(&g, "bits", 0, msg, sizeof msg) == ST_DONE && r32(r, BITS) == 1300);
  CHECK(st_apply(&g, "tax", 5000, msg, sizeof msg) == ST_DONE && r32(r, BITS) == 975);   /* at most a quarter */
  w32(r, BITS, 999990); st_apply(&g, "bits", 300, msg, sizeof msg); CHECK(r32(r, BITS) == 999999);   /* the cap */
  w16(r, CARE + 62, 1300); st_apply(&g, "feast", 0, msg, sizeof msg); CHECK(r16(r, CARE + 62) == 1440);
  st_apply(&g, "hunger", 0, msg, sizeof msg); CHECK(r16(r, CARE + 62) == 0);
  w16(r, CARE + 42, 95); st_apply(&g, "pamper", 0, msg, sizeof msg); CHECK(r16(r, CARE + 42) == 100);
  w16(r, CARE + 34, 10); st_apply(&g, "rest", 0, msg, sizeof msg); CHECK(r16(r, CARE + 34) == 0);   /* never below 0 */
  w16(r, STATS + 16, 500); w16(r, STATS + 18, 80); w16(r, STATS + 20, 10);
  st_apply(&g, "bless", 0, msg, sizeof msg); CHECK(r16(r, STATS + 20) == 500 && r16(r, STATS + 22) == 80);
  w16(r, STATS + 20, 2); st_apply(&g, "hurt", 0, msg, sizeof msg); CHECK(r16(r, STATS + 20) == 2 || r16(r, STATS + 20) >= 1);
  w16(r, STATS + 20, 1); st_apply(&g, "hurt", 100, msg, sizeof msg); CHECK(r16(r, STATS + 20) == 1);   /* never lethal */
  w16(r, STATS + 0, 9999); w16(r, STATS + 2, 9999); w16(r, STATS + 4, 9999); w16(r, STATS + 6, 9999);
  st_apply(&g, "train", 5, msg, sizeof msg); CHECK(r16(r, STATS) == 9999 && r16(r, STATS + 2) == 9999);   /* the cap */
  /* not now: a menu, a tamer state, a game state, the script running */
  w32(r, MENU, 1); CHECK(st_apply(&g, "bless", 0, msg, sizeof msg) == ST_NOT_NOW); w32(r, MENU, 0);
  r[TAMER] = 1; CHECK(st_apply(&g, "bless", 0, msg, sizeof msg) == ST_NOT_NOW); r[TAMER] = 0;
  r[STATE] = 2; CHECK(!st_free(&g)); r[STATE] = 0;
  w32(r, PAUSED, 0); CHECK(st_apply(&g, "bless", 0, msg, sizeof msg) == ST_NOT_NOW); w32(r, PAUSED, 1);
  CHECK(st_apply(&g, "teleport", 0, msg, sizeof msg) == ST_UNKNOWN);   /* no such effect: nothing can move the player */
  size_t n; const StEffect *e = st_effects(&n);
  for (size_t i = 0; i < n; i++) { CHECK(strstr(e[i].id, "tele") == NULL); CHECK(strstr(e[i].id, "flag") == NULL); }
  free(r);
  /* another layout of the care record: no attach, no writes */
  r = make(136); CHECK(!st_attach(&g, r, 0x800000)); CHECK(st_apply(&g, "bits", 0, msg, sizeof msg) == ST_NO_GAME); free(r);
  /* a table with a pointer outside the RAM */
  r = make(132); w32(r, TBL + 16, 0x80F00000u); CHECK(!st_attach(&g, r, 0x800000)); free(r);
  /* no table */
  r = calloc(1, 0x800000); CHECK(!st_attach(&g, r, 0x800000)); free(r);
  printf(fails ? "%d FAILED\n" : "all ok\n", fails);
  return fails != 0;
}
