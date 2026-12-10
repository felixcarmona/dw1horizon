/* Turns a file the player picked into the memory card the game reads (docs/player.md). No SDL, no I/O. */
#ifndef CARD_IMPORT_H
#define CARD_IMPORT_H
#include <stddef.h>
#include <stdint.h>

#define CI_CARD_BYTES (128 * 1024)
#define CI_FILE_MAX (8 * 1024 * 1024)   /* a bigger file is not read whole */

enum {
  CI_CARD,         /* a whole card: it replaces the one in use */
  CI_SAVE,         /* one save: added to the card in use (or in place of the one with its name) */
  CI_EMPTY,        /* nothing could be read */
  CI_UNKNOWN,      /* not a memory card nor a save */
  CI_STATE,        /* an emulator's save state */
  CI_FULL          /* one save, and the card has no room for it */
};

/* `card` is the card in use (CI_CARD_BYTES); it changes only with CI_CARD and CI_SAVE. The format is told by the
 * content, never by the file's name. */
int card_import_file(const uint8_t *in, size_t n, uint8_t *card);
#endif
