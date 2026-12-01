/* gcc -O1 -Wall -fsanitize=address,undefined -o /tmp/oq tools/player/test_online_queue.c tools/player/online_queue.c && /tmp/oq */
#include "online_queue.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { uint8_t q[64][OQ_MAX_FRAME]; uint32_t len[64]; int n, r, refuse; } Fake;
static int f_send(void *u, const uint8_t *f, uint32_t len) { Fake *k = u; if (k->refuse) return 0; memcpy(k->q[k->n % 64], f, len); k->len[k->n % 64] = len; k->n++; return 1; }
static int f_recv(void *u, uint8_t *f, uint32_t cap) { (void)cap; Fake *k = u; if (k->r >= k->n) return 0; int i = k->r++ % 64; memcpy(f, k->q[i], k->len[i]); return (int)k->len[i]; }

int main(void) {
  /* wrap-around and fullness, with frames of every length */
  static OnlineMailbox mb; memset(&mb, 0, sizeof mb);
  uint8_t in[OQ_MAX_FRAME], out[OQ_MAX_FRAME]; srand(7);
  int pushed = 0, popped = 0; uint8_t exp[4096][OQ_MAX_FRAME]; uint32_t explen[4096];
  for (int round = 0; round < 20000; round++) {
    if (rand() % 3) {
      uint32_t len = 1 + rand() % OQ_MAX_FRAME; for (uint32_t i = 0; i < len; i++) in[i] = (uint8_t)rand();
      if (oq_push(mb.out, &mb.out_head, mb.out_tail, in, len)) { memcpy(exp[pushed % 4096], in, len); explen[pushed % 4096] = len; pushed++; }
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
  /* find */
  static uint8_t ram[8192]; assert(!oq_find(ram, sizeof ram));
  OnlineMailbox *m = (OnlineMailbox *)(ram + 2048); m->magic = OQ_MAGIC; m->version = OQ_VERSION;
  assert(oq_find(ram, sizeof ram) == m);
  /* pump: game -> transport, transport -> game, a refused send loses nothing, no link means no traffic */
  Fake k; memset(&k, 0, sizeof k); OqTransport t = { &k, f_send, f_recv };
  uint8_t a[3] = {1,2,3}, b[2] = {9,8};
  assert(oq_push(m->out, &m->out_head, m->out_tail, a, 3) && oq_push(m->out, &m->out_head, m->out_tail, b, 2));
  oq_pump(m, &t, 0); assert(k.n == 0 && !(m->flags & OQ_HOST_LINK));
  k.refuse = 1; oq_pump(m, &t, 1); assert(k.n == 0 && (m->flags & OQ_HOST_LINK));
  k.refuse = 0; oq_pump(m, &t, 1); assert(k.n == 2 && k.len[0] == 3 && k.q[1][0] == 9);
  /* what the fake got comes back as input for the game, in order */
  oq_pump(m, &t, 1);
  assert(oq_pop(m->in, m->in_head, &m->in_tail, out, sizeof out) == 3 && out[2] == 3);
  assert(oq_pop(m->in, m->in_head, &m->in_tail, out, sizeof out) == 2 && out[0] == 9);
  assert(oq_pop(m->in, m->in_head, &m->in_tail, out, sizeof out) == -1);
  puts("online_queue: ok");
  return 0;
}
