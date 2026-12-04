/* Online battles: the two message queues between the game and Horizon Play.
 *
 * The mailbox sits at a fixed address, 0x80700000, in the extra RAM of an 8 MB machine (the game's include/dw/online.h
 * has the same layout). The HOST writes its header (magic, version, zero heads and tails) when online is on: only the
 * host knows it gave the machine 8 MB, and the game checks the magic before touching the rings (with 2 MB the address
 * mirrors low RAM and the game leaves it alone). Two byte rings carry whole frames (the server protocol's frames, see
 * server/online/proto): "out" goes from the game to the host (the host sends it to the server), "in" comes from the
 * server to the game. Each ring has one writer and one reader: the producer moves `head`, the consumer moves `tail`,
 * both are byte offsets into the ring, a frame is a u16 length (little-endian) and its bytes, and a ring is empty when
 * head == tail (so it never holds more than size-1 bytes). Both sides are plain 32-bit words, so the same file builds
 * into the game (no libc) and into the host. The host never trusts a word the game wrote: indices past the ring are
 * treated as an empty ring. */
#ifndef ONLINE_QUEUE_H
#define ONLINE_QUEUE_H
#include <stdint.h>
#include <stddef.h>

#define OQ_MAGIC 0x4E4F5A48u /* "HZON" */
#define OQ_VERSION 1u
#define OQ_RING 1024u
#define OQ_MAX_FRAME 255u    /* the protocol's frames are small: a state change, a pad word, a hash */
#define OQ_ADDR 0x80700000u  /* the mailbox's address in the console's RAM */
#define OQ_OFFSET 0x700000u  /* the same, as an offset into the core's system RAM (8 MB) */

/* flags */
#define OQ_GAME_ONLINE 1u    /* written by the game: an online fight is running */
#define OQ_HOST_LINK 2u      /* written by the host: the server connection is up (hello answered) */

typedef struct {
  uint32_t magic, version, flags;
  uint32_t out_head, out_tail;   /* game -> host: the game moves head, the host moves tail */
  uint32_t in_head, in_tail;     /* host -> game: the host moves head, the game moves tail */
  uint8_t out[OQ_RING];
  uint8_t in[OQ_RING];
} OnlineMailbox;

/* The lobby block, OQ_LOBBY_OFFSET bytes after the mailbox (the game's include/dw/online.h has the same layout): the
 * in-game room menu (the Arena lobby's online NPC) gives the host its room commands through it and reads the room's
 * state from it, so only a fight passes through the rings. The host writes magic and the status fields every frame
 * (on_lobby); the game writes cmd and cmd_code, then a new cmd_seq; the host carries a command out once and sets
 * cmd_done to its cmd_seq. The g_ fields are the game's scratch: the host never writes them (oq_init clears them). */
#define OQ_LOBBY_OFFSET 0xC00u
#define OQ_LOBBY_MAGIC 0x424C5A48u   /* "HZLB" */
enum { OQ_CMD_NONE, OQ_CMD_CREATE, OQ_CMD_JOIN, OQ_CMD_START, OQ_CMD_LEAVE };
typedef struct {
  uint32_t magic;
  uint8_t linked, phase, members, owner;   /* phase: online_net.h's ON_* */
  uint8_t me, winner, reason, results;     /* me: this player's fighter (255 none); winner 0/1 (255 a draw) */
  uint8_t error, errors, cmd_done, map;    /* the last TError's code and the errors so far (a refused command counts);
                                              map: the room's map, its screen + 1 (0 none) */
  char code[8];                            /* the room ("" none) */
  uint8_t cmd_seq, cmd;                    /* the game's */
  uint16_t partner;                        /* the game's: its partner's species, written with each command */
  char cmd_code[8];                        /* JOIN: the code; CREATE: 'M' and the map's screen (u16 LE), or nothing */
  uint8_t g_cursor, g_errors, g_seen, g_result;
  uint16_t g_timer, g_from;
  uint8_t g_code[8];
  uint16_t view;                           /* the game's: its map menu's cursor, a screen + 1 (0: shut); a preview is drawn */
  uint8_t fighter_set, pad3[3];            /* the game's: 1 when fighter holds its partner */
  uint8_t fighter[40];                     /* the game's, with each command: its partner as a fighter record (TFighter) */
} OnlineLobby;
/* the lobby block of a mailbox */
OnlineLobby *oq_lobby(OnlineMailbox *mb);
/* Pushes one frame; 0 if it does not fit (or is too long), 1 if done. */
int oq_push(uint8_t *ring, volatile uint32_t *head, uint32_t tail, const uint8_t *data, uint32_t len);
/* Pops one frame into out (cap bytes); returns its length, -1 if the ring is empty, -2 if it is damaged or the frame does
 * not fit (the ring is then emptied: the tail is set to head). */
int oq_pop(const uint8_t *ring, uint32_t head, volatile uint32_t *tail, uint8_t *out, uint32_t cap);
/* Free bytes for frames in a ring (a frame of n bytes fits when n + 2 <= this). */
uint32_t oq_room(uint32_t head, uint32_t tail);

/* Host side. The mailbox in a system RAM of n bytes, or NULL when the RAM is smaller than 8 MB (no online then). */
OnlineMailbox *oq_at(uint8_t *ram, size_t n);
/* Writes the header: magic, version, flags 0, every head and tail 0 (both rings empty). */
void oq_init(OnlineMailbox *mb);
/* The header is the host's (magic and version right, indices inside the rings). */
int oq_header_ok(const OnlineMailbox *mb);

/* The host's pump. The transport is three callbacks (the network, or a fake in tests): send returns 0 if the frame was
 * not taken (tried again next call), peek gives the oldest frame from the server without taking it (its length, 0 if
 * none), drop takes it. A server frame is moved into the ring only when it fits, so nothing is lost while the game
 * does not read (a menu, a load): it waits on the host's side. One call moves what is waiting. */
typedef struct {
  void *user;
  int (*send)(void *user, const uint8_t *frame, uint32_t len);
  uint32_t (*peek)(void *user, const uint8_t **frame);
  void (*drop)(void *user);
} OqTransport;
void oq_pump(OnlineMailbox *mb, const OqTransport *t, int linked);
#endif
