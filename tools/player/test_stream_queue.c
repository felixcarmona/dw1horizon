/* cc -Wall -Wextra -o /tmp/test_sq test_stream_queue.c stream_queue.c && /tmp/test_sq */
#include "stream_queue.h"
#include <stdio.h>
#include <string.h>
static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)
int main(void) {
  static SqState s; sq_init(&s);
  sq_set_rule(&s, "feast", 1, 60, 2, 0); sq_set_rule(&s, "tax", 0, 0, 0, 0); sq_set_rule(&s, "bits", 1, 0, 1, 300);
  CHECK(sq_request(&s, "twitch", "ana", "feast", 1000) == SQ_OK);
  CHECK(sq_request(&s, "kick", "bob", "feast", 2000) == SQ_COOLDOWN);   /* waiting in the queue counts: all platforms share it */
  CHECK(sq_request(&s, "twitch", "ana", "tax", 2000) == SQ_OFF);
  CHECK(sq_request(&s, "twitch", "ana", "nope", 2000) == SQ_UNKNOWN);
  CHECK(sq_request(&s, "twitch", "ana", "bits", 2000) == SQ_OK);
  CHECK(sq_request(&s, "twitch", "ana", "bits", 3000) == SQ_LIMIT);     /* one per viewer */
  CHECK(sq_request(&s, "youtube", "ana", "bits", 3000) == SQ_OK);       /* the same name on another platform: another viewer */
  const SqItem *it = sq_next(&s, 5000, 1); CHECK(it && !strcmp(it->id, "feast") && !strcmp(it->platform, "twitch"));
  CHECK(sq_next(&s, 6000, 1) == NULL);                                  /* the global gap (5 s) */
  it = sq_next(&s, 10001, 1); CHECK(it && !strcmp(it->id, "bits") && it->amount == 300);
  CHECK(sq_request(&s, "kick", "bob", "feast", 20000) == SQ_COOLDOWN);  /* 60 s from when it ran */
  CHECK(sq_request(&s, "kick", "bob", "feast", 66000) == SQ_OK);
  s.paused = 1; CHECK(sq_request(&s, "kick", "cy", "bits", 70000) == SQ_PAUSED); CHECK(sq_next(&s, 99999, 0) == NULL); s.paused = 0;
  sq_next(&s, 80000, 1);                                                /* the youtube bits */
  SqItem keep = *sq_next(&s, 99999, 1);                                 /* bob's feast could not run: refund */
  CHECK(!strcmp(keep.id, "feast") && !strcmp(keep.user, "bob"));
  sq_refund(&s, &keep);
  CHECK(sq_request(&s, "kick", "bob", "feast", 100000) == SQ_OK);       /* no cooldown started, the use is back */
  printf(fails ? "%d FAILED\n" : "all ok\n", fails);
  return fails != 0;
}
