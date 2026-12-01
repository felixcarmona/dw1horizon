#include "online_queue.h"

static uint32_t used(uint32_t head, uint32_t tail) { return (head - tail) & (OQ_RING - 1); }

int oq_push(uint8_t *ring, volatile uint32_t *head, uint32_t tail, const uint8_t *data, uint32_t len) {
  uint32_t h = *head;
  if (len == 0 || len > OQ_MAX_FRAME || h >= OQ_RING || tail >= OQ_RING) return 0;
  if (used(h, tail) + 2 + len > OQ_RING - 1) return 0;
  ring[h] = (uint8_t)len; h = (h + 1) & (OQ_RING - 1);
  ring[h] = 0; h = (h + 1) & (OQ_RING - 1);
  for (uint32_t i = 0; i < len; i++) { ring[h] = data[i]; h = (h + 1) & (OQ_RING - 1); }
  *head = h; /* the reader sees the frame only when the head moves */
  return 1;
}

int oq_pop(const uint8_t *ring, uint32_t head, volatile uint32_t *tail, uint8_t *out, uint32_t cap) {
  uint32_t t = *tail;
  if (head >= OQ_RING || t >= OQ_RING) { *tail = head < OQ_RING ? head : 0; return -2; }
  if (head == t) return -1;
  uint32_t have = used(head, t);
  if (have < 3) { *tail = head; return -2; }
  uint32_t len = ring[t] | ((uint32_t)ring[(t + 1) & (OQ_RING - 1)] << 8);
  if (len == 0 || len > OQ_MAX_FRAME || len + 2 > have || len > cap) { *tail = head; return -2; }
  t = (t + 2) & (OQ_RING - 1);
  for (uint32_t i = 0; i < len; i++) { out[i] = ring[t]; t = (t + 1) & (OQ_RING - 1); }
  *tail = t;
  return (int)len;
}

OnlineMailbox *oq_find(uint8_t *ram, size_t n) {
  for (size_t o = 0; o + sizeof(OnlineMailbox) <= n; o += 4) {
    const uint32_t *w = (const uint32_t *)(ram + o);
    if (w[0] == OQ_MAGIC && w[1] == OQ_VERSION) return (OnlineMailbox *)(ram + o);
  }
  return NULL;
}

void oq_pump(OnlineMailbox *mb, const OqTransport *t, int linked) {
  uint8_t f[OQ_MAX_FRAME];
  uint32_t flags = mb->flags;
  mb->flags = linked ? (flags | OQ_HOST_LINK) : (flags & ~OQ_HOST_LINK);
  if (!linked) return;
  /* game -> server: take a frame out only once the transport has taken it, so a refusal loses nothing */
  for (;;) {
    uint32_t tail = mb->out_tail, saved = tail;
    int n = oq_pop(mb->out, mb->out_head, &tail, f, sizeof f);
    if (n == -1) break;
    if (n < 0) { mb->out_tail = tail; continue; }
    if (!t->send(t->user, f, (uint32_t)n)) { mb->out_tail = saved; break; }
    mb->out_tail = tail;
  }
  /* server -> game: stop when the ring has no room */
  for (;;) {
    int n = t->recv(t->user, f, sizeof f);
    if (n <= 0) break;
    if (!oq_push(mb->in, &mb->in_head, mb->in_tail, f, (uint32_t)n)) break; /* a frame that does not fit is dropped; the protocol's state frames are resent */
  }
}
