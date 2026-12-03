/* Horizon Play's languages (docs/player.md, "Languages"): the ten of the game, the texts of the menu and the overlays in
 * each (lang_strings.def), and how the language is chosen: the LANGUAGE card in SETTINGS, else the language the game
 * is set to (read from the memory card), else the system's, else English. */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* the game's runtime language numbers (MOD_LANG_*) */
enum { LANG_EN, LANG_ES, LANG_PT, LANG_FR, LANG_DE, LANG_IT, LANG_JA, LANG_CA, LANG_ZH, LANG_ID, LANG_COUNT };

/* the texts' keys: T_ for the menu and the overlays (in capitals), MB_ for the system's message boxes */
enum { T__FIRST = 63,
#define L(k, ...) k,
#define S(k, s) k,
#include "lang_strings.def"
#undef L
#undef S
       T_COUNT };

/* a text in the language in use (English if it has none); T_VERSION is "V" and the version of this program */
const char *tr(int key);
const char *lang_text(int lang, int key);   /* in a given language (tests, the language names) */
extern int lang_current;                    /* LANG_* in use */
/* the settings.txt choice: -1 AUTO, else a LANG_ */
void lang_set_choice(int choice);
int lang_choice(void);
/* the game's language in the memory card image (the newest save's options: docs/reference/save-format.md); -1 if none */
int lang_from_card(const uint8_t *card, size_t n);
void lang_note_card(const uint8_t *card, size_t n);
const char *lang_code(int lang);            /* "en", "es", "pt-br", ... */
int lang_from_code(const char *code);       /* -1 if not one */
int lang_from_locale(const char *locale);   /* "es_ES.UTF-8", "pt-BR", "zh-Hans-CN" ...: -1 if not one of the ten */

/* a Japanese or Chinese character: its 12 x 12 shape (lang_glyphs.c) */
typedef struct { uint32_t cp; uint8_t cls; uint16_t rows[12]; } LangGlyph;   /* cls: 1 Japanese, 2 Chinese, 3 both */
extern const LangGlyph lang_cjk[];
extern const int lang_cjk_count;
/* UTF-8: the next code point of *s (advancing it); invalid bytes give U+FFFD one at a time */
uint32_t lang_utf8_next(const char **s);
/* the capital of a lower-case letter (ASCII and the Latin-1 letters the menu uses); other characters unchanged */
uint32_t lang_upper(uint32_t cp);
