/* Horizon Play's quick saves (docs/player.md, "Quick saves"): slot files in the saves folder, each holding the whole
 * machine as the core serialises it (zstd), a thumbnail of the picture and the identity of the disc and core it was
 * made with. No SDL window and no core calls here: the program (horizon_play.c) gives and takes plain buffers, so
 * the format has its own self-test (--quicksave-selftest, tools/player/test_quicksave.py). */
#pragma once
#include <stddef.h>
#include <stdint.h>

#define QS_SLOTS 8
#define QS_THUMB_MAX_W 256       /* a thumbnail is at most this big, in the picture's shape (RGB, 3 bytes a pixel) */
#define QS_THUMB_MAX_H 192

enum { QS_OK = 0, QS_EMPTY, QS_BAD, QS_IO };   /* QS_EMPTY: no file; QS_BAD: damaged, truncated or not ours */

/* what a slot's header says (read without touching the state) */
typedef struct {
  int slot;
  int status;                  /* QS_OK, QS_EMPTY or QS_BAD */
  long long time;              /* when it was made, seconds since 1970 (UTC) */
  char disc[48];               /* SHA-1 of the disc it was made on (hex) */
  char core[64];               /* the emulator core build and the picture it was set up for */
  char version[32];            /* the program's release (HORIZON_VERSION) */
  uint32_t thumb_w, thumb_h;
  uint32_t state_size;         /* the core's snapshot, uncompressed */
  uint32_t compat_size;        /* the game's own save, for a slot from another version (0: none) */
} QsInfo;

/* the saves folder; slots live in its quicksaves/ folder (made on the first write) */
void qs_set_dir(const char *saves_dir);
const char *qs_slot_path(int slot, char *buf, size_t n);
int qs_info(int slot, QsInfo *out);
/* the thumbnail: thumb_w * thumb_h * 3 bytes into rgb (cap bytes of room) */
int qs_read_thumb(int slot, uint8_t *rgb, size_t cap);
/* writes a slot (made whole in a .new file, then put in place: a failed write leaves the old slot as it was).
 * state: the core's snapshot; compat may be NULL/0. */
int qs_write(int slot, long long time, const char *disc, const char *core, const char *version,
             const uint8_t *thumb_rgb, uint32_t thumb_w, uint32_t thumb_h,
             const void *state, size_t state_size, const void *compat, size_t compat_size);
/* the decompressed snapshot (malloc'ed: the caller frees it); QS_BAD when the file or its checksum is damaged */
int qs_read_state(int slot, void **state, size_t *size);
int qs_read_compat(int slot, void **blob, size_t *size);
int qs_delete(int slot);
/* the snapshot may be loaded as it is: the same disc and the same core (and picture setup) as now */
int qs_same_build(const QsInfo *i, const char *disc, const char *core);

/* the self-test: every operation on slots in DIR, printing one line each; 0 when all hold */
int qs_selftest(const char *dir);
