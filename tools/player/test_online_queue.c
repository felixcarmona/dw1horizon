/* gcc -O1 -Wall -fsanitize=address,undefined -o /tmp/oq tools/player/test_online_queue.c tools/player/online_queue.c && /tmp/oq */
#include "online_queue.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* a fake transport: what is sent goes into q; the server's frames come from s (a FIFO of 1024) */
typedef struct {
  uint8_t q[64][OQ_MAX_FRAME]; uint32_t len[64]; int n, refuse;
  uint8_t s[1024][300]; uint32_t slen[1024]; int sn, sr;
} Fake;
static int f_send(void *u, const uint8_t *f, uint32_t len) { Fake *k = u; if (k->refuse) return 0; memcpy(k->q[k->n % 64], f, len); k->len[k->n % 64] = len; k->n++; return 1; }
static uint32_t f_peek(void *u, const uint8_t **f) { Fake *k = u; if (k->sr >= k->sn) return 0; *f = k->s[k->sr % 1024]; return k->slen[k->sr % 1024]; }
static void f_drop(void *u) { Fake *k = u; k->sr++; }
static void f_put(Fake *k, const uint8_t *f, uint32_t len) { memcpy(k->s[k->sn % 1024], f, len); k->slen[k->sn % 1024] = len; k->sn++; }

int main(void) {
  /* wrap-around and fullness, with frames of every length */
  static OnlineMailbox mb; memset(&mb, 0, sizeof mb);
  uint8_t in[OQ_MAX_FRAME], out[OQ_MAX_FRAME]; srand(7);
  int pushed = 0, popped = 0; static uint8_t exp[4096][OQ_MAX_FRAME]; uint32_t explen[4096];
  for (int round = 0; round < 20000; round++) {
    if (rand() % 3) {
      uint32_t len = 1 + rand() % OQ_MAX_FRAME; for (uint32_t i = 0; i < len; i++) in[i] = (uint8_t)rand();
      uint32_t room = oq_room(mb.out_head, mb.out_tail);
      int ok = oq_push(mb.out, &mb.out_head, mb.out_tail, in, len);
      assert(ok == (len + 2 <= room));
      if (ok) { memcpy(exp[pushed % 4096], in, len); explen[pushed % 4096] = len; pushed++; }
    } else {
      int n = oq_pop(mb.out, mb.out_head, &mb.out_tail, out, sizeof out);
      if (n == -1) assert(popped == pushed); else { assert(n == (int)explen[popped % 4096] && !memcmp(out, exp[popped % 4096], n)); popped++; }
    }
  }
  assert(pushed > 1000);
  /* a damaged ring (the game wrote nonsense) is emptied, never read out of range */
  mb.out_head = 5000; assert(oq_pop(mb.out, mb.out_head, &mb.out_tail, out, sizeof out) == -2 && mb.out_tail < OQ_RING);
  mb.out_head = mb.out_tail = 0; mb.out[0] = 200; mb.out[1] = 0; mb.out_head = 4; assert(oq_pop(mb.out, mb.out_head, &mb.out_tail, out, sizeof out) == -2 && mb.out_tail == mb.out_head);
  assert(!oq_push(mb.out, &mb.out_head, mb.out_tail, in, OQ_MAX_FRAME + 1) && !oq_push(mb.out, &mb.out_head, mb.out_tail, in, 0));

  /* the mailbox's place: 0x700000 of an 8 MB RAM; none in 2 MB */
  static uint8_t ram2[2 << 20]; assert(!oq_at(ram2, sizeof ram2));
  uint8_t *ram = calloc(8 << 20, 1); assert(ram);
  OnlineMailbox *m = oq_at(ram, 8 << 20); assert((uint8_t *)m == ram + 0x700000);
  assert(!oq_header_ok(m));
  m->out_head = 77; m->flags = 3; oq_init(m);
  assert(oq_header_ok(m) && m->magic == OQ_MAGIC && m->version == OQ_VERSION && m->flags == 0 && m->out_head == 0);
  m->in_tail = 4000; assert(!oq_header_ok(m)); oq_init(m);   /* a state load can bring back nonsense: rewritten */

  /* pump: game -> transport, transport -> game, a refused send loses nothing, no link means no traffic */
  static Fake k; memset(&k, 0, sizeof k); OqTransport t = { &k, f_send, f_peek, f_drop };
  uint8_t a[3] = {1,2,3}, b[2] = {9,8};
  assert(oq_push(m->out, &m->out_head, m->out_tail, a, 3) && oq_push(m->out, &m->out_head, m->out_tail, b, 2));
  f_put(&k, a, 3);
  oq_pump(m, &t, 0); assert(k.n == 0 && k.sr == 0 && !(m->flags & OQ_HOST_LINK));
  k.refuse = 1; oq_pump(m, &t, 1); assert(k.n == 0 && (m->flags & OQ_HOST_LINK));
  k.refuse = 0; oq_pump(m, &t, 1); assert(k.n == 2 && k.len[0] == 3 && k.q[1][0] == 9);
  assert(oq_pop(m->in, m->in_head, &m->in_tail, out, sizeof out) == 3 && out[2] == 3);
  assert(oq_pop(m->in, m->in_head, &m->in_tail, out, sizeof out) == -1);
  /* the game keeps its flag; the host's link flag follows the link */
  m->flags |= OQ_GAME_ONLINE; oq_pump(m, &t, 0); assert(m->flags == OQ_GAME_ONLINE);

  /* a game that does not read for a while (menu, load): 300 ticks (19 bytes each) wait on the host's side and reach
   * the game in order, none lost, though the ring holds about 50 */
  oq_pump(m, &t, 1);
  for (uint32_t i = 1; i <= 300; i++) {
    uint8_t f[19] = {1, 71, 0, 0, (uint8_t)(i >> 24), (uint8_t)(i >> 16), (uint8_t)(i >> 8), (uint8_t)i, 2};
    f_put(&k, f, sizeof f);
  }
  oq_pump(m, &t, 1);
  assert(k.sn - k.sr > 200);   /* most still waiting */
  uint32_t next = 1;
  for (int frame = 0; frame < 1000 && next <= 300; frame++) {
    for (int r = 0; r < 3; r++) {   /* the game reads up to 3 a frame */
      int n = oq_pop(m->in, m->in_head, &m->in_tail, out, sizeof out);
      if (n < 0) break;
      assert(n == 19 && out[1] == 71);
      uint32_t tick = (uint32_t)out[4] << 24 | out[5] << 16 | out[6] << 8 | out[7];
      assert(tick == next); next++;
    }
    oq_pump(m, &t, 1);
  }
  assert(next == 301);
  /* a frame too long for the ring is dropped whole, the next one still arrives */
  static uint8_t big[300]; f_put(&k, big, 300); f_put(&k, b, 2);
  oq_pump(m, &t, 1);
  assert(oq_pop(m->in, m->in_head, &m->in_tail, out, sizeof out) == 2 && out[0] == 9);
  free(ram);
  puts("online_queue: ok");
  return 0;
}
