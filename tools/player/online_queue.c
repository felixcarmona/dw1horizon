#include "online_queue.h"

static uint32_t used(uint32_t head, uint32_t tail) { return (head - tail) & (OQ_RING - 1); }

uint32_t oq_room(uint32_t head, uint32_t tail) {
  if (head >= OQ_RING || tail >= OQ_RING) return 0;
  return OQ_RING - 1 - used(head, tail);
}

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

OnlineMailbox *oq_at(uint8_t *ram, size_t n) {
  if (!ram || n < OQ_OFFSET + OQ_LOBBY_OFFSET + sizeof(OnlineLobby)) return NULL;
  return (OnlineMailbox *)(ram + OQ_OFFSET);
}

/* compile-time checks in a form every compiler takes (MSVC's C mode has no _Static_assert): a negative array size fails */
typedef char oq_lobby_after_rings[sizeof(OnlineMailbox) <= OQ_LOBBY_OFFSET ? 1 : -1];
typedef char oq_lobby_same_layout_as_the_game[sizeof(OnlineLobby) == 100 ? 1 : -1]; /* include/dw/online.h */
OnlineLobby *oq_lobby(OnlineMailbox *mb) { return (OnlineLobby *)((uint8_t *)mb + OQ_LOBBY_OFFSET); }

void oq_init(OnlineMailbox *mb) {
  OnlineLobby *lb = oq_lobby(mb);
  uint8_t *b = (uint8_t *)lb;
  mb->magic = 0; /* first, so a half-written header never reads as valid */
  for (size_t i = 0; i < sizeof *lb; i++) b[i] = 0;   /* no libc: the same file builds into the game */
  mb->version = OQ_VERSION;
  mb->flags = 0;
  mb->out_head = mb->out_tail = mb->in_head = mb->in_tail = 0;
  mb->magic = OQ_MAGIC;
}

int oq_header_ok(const OnlineMailbox *mb) {
  return mb->magic == OQ_MAGIC && mb->version == OQ_VERSION && mb->out_head < OQ_RING && mb->out_tail < OQ_RING &&
         mb->in_head < OQ_RING && mb->in_tail < OQ_RING;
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
  /* server -> game: a frame leaves the transport only once it is in the ring; one too long for the ring is dropped
   * whole (the protocol's frames to the game are far below 255 bytes, so this is a damaged or foreign frame) */
  for (;;) {
    const uint8_t *fr;
    uint32_t n = t->peek(t->user, &fr);
    if (n == 0) break;
    if (n > OQ_MAX_FRAME) { t->drop(t->user); continue; }
    if (!oq_push(mb->in, &mb->in_head, mb->in_tail, fr, n)) break;
    t->drop(t->user);
  }
}
