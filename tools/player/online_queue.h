/* Online battles: the two message queues between the game and Horizon Play.
 *
 * The game keeps one OnlineMailbox in its RAM, found by its magic word like the quick-save mailbox. Two byte rings
 * carry whole frames (the server protocol's frames, see server/online/proto): "out" goes from the game to the host
 * (the host sends it to the server), "in" comes from the server to the game. Each ring has one writer and one reader:
 * the producer moves `head`, the consumer moves `tail`, both are byte offsets into the ring, a frame is a u16 length
 * (little-endian) and its bytes, and a ring is empty when head == tail (so it never holds more than size-1 bytes).
 * Both sides are plain 32-bit words, so the same file builds into the game (no libc) and into the host.
 * The host never trusts a word the game wrote: indices past the ring are treated as an empty ring. */
#ifndef ONLINE_QUEUE_H
#define ONLINE_QUEUE_H
#include <stdint.h>
#include <stddef.h>

#define OQ_MAGIC 0x4E4F5A48u /* "HZON" */
#define OQ_VERSION 1u
#define OQ_RING 1024u
#define OQ_MAX_FRAME 255u    /* the protocol's frames are small: a state change, a pad word, a hash */

/* flags */
#define OQ_GAME_ONLINE 1u    /* written by the game: the online mode is on, the host should connect */
#define OQ_HOST_LINK 2u      /* written by the host: the server connection is up */

typedef struct {
  uint32_t magic, version, flags;
  uint32_t out_head, out_tail;   /* game -> host: the game moves head, the host moves tail */
  uint32_t in_head, in_tail;     /* host -> game: the host moves head, the game moves tail */
  uint8_t out[OQ_RING];
  uint8_t in[OQ_RING];
} OnlineMailbox;

/* Pushes one frame; 0 if it does not fit (or is too long), 1 if done. */
int oq_push(uint8_t *ring, volatile uint32_t *head, uint32_t tail, const uint8_t *data, uint32_t len);
/* Pops one frame into out (cap bytes); returns its length, -1 if the ring is empty, -2 if it is damaged or the frame does
 * not fit (the ring is then emptied: the tail is set to head). */
int oq_pop(const uint8_t *ring, uint32_t head, volatile uint32_t *tail, uint8_t *out, uint32_t cap);

/* Host side: the mailbox in a RAM image, or NULL. */
OnlineMailbox *oq_find(uint8_t *ram, size_t n);

/* The host's pump. The transport is two callbacks (the WebSocket, or a fake in tests): send returns 0 if the frame was
 * not taken (try again next frame), recv returns a frame's length, 0 if none. One call moves what is waiting. */
typedef struct {
  void *user;
  int (*send)(void *user, const uint8_t *frame, uint32_t len);
  int (*recv)(void *user, uint8_t *frame, uint32_t cap);
} OqTransport;
void oq_pump(OnlineMailbox *mb, const OqTransport *t, int linked);
#endif
