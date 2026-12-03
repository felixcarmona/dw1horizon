/* The language of the menu: see lang.h */
#include "lang.h"
#include <SDL.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define NL LANG_COUNT
#define L(k, a, b, c, d, e, f, g, h, i, j) {a, b, c, d, e, f, g, h, i, j},
#define S(k, s) {s, s, s, s, s, s, s, s, s, s},
static const char *const strings[T_COUNT - T__FIRST - 1][NL] = {
#include "lang_strings.def"
};
#undef L
#undef S

#ifndef HORIZON_VERSION
#define HORIZON_VERSION "DEV"   /* build.py and build_apk.py give the release version (tools/version.py) */
#endif
int lang_current = LANG_EN;
static int choice = -1, card_lang = -1, sys_lang = -2;

const char *lang_text(int lang, int key) {
  static char version[40];
  if (key <= T__FIRST || key >= T_COUNT) return "";
  if (key == T_VERSION) {
    snprintf(version, sizeof version, "V%s", HORIZON_VERSION);
    for (char *p = version; *p; p++) *p = (char)SDL_toupper((unsigned char)*p);
    return version;
  }
  if (lang < 0 || lang >= NL) lang = LANG_EN;
  const char *s = strings[key - T__FIRST - 1][lang];
  return s && s[0] ? s : strings[key - T__FIRST - 1][LANG_EN];
}
const char *tr(int key) { return lang_text(lang_current, key); }

static const char *const codes[NL] = {"en", "es", "pt-br", "fr", "de", "it", "ja", "ca", "zh-hans", "id"};
const char *lang_code(int lang) { return lang >= 0 && lang < NL ? codes[lang] : "en"; }
int lang_from_code(const char *code) {
  for (int i = 0; i < NL; i++) if (code && !strcmp(code, codes[i])) return i;
  return -1;
}

/* "es_ES.UTF-8", "pt-BR", "zh_Hans_CN", "ca@valencia" ... : the language before any of _ - . @ */
int lang_from_locale(const char *loc) {
  char l[16] = "";
  size_t n = 0;
  for (; loc && loc[n] && loc[n] != '_' && loc[n] != '-' && loc[n] != '.' && loc[n] != '@' && n < sizeof l - 1; n++)
    l[n] = (char)SDL_tolower((unsigned char)loc[n]);
  l[n] = 0;
  static const struct { const char *code; int lang; } tab[] = {
    {"en", LANG_EN}, {"es", LANG_ES}, {"pt", LANG_PT}, {"fr", LANG_FR}, {"de", LANG_DE}, {"it", LANG_IT},
    {"ja", LANG_JA}, {"ca", LANG_CA}, {"zh", LANG_ZH},
    {"id", LANG_ID}, {"in", LANG_ID}};   /* "in": the old code Java and Android still give Indonesian */
  for (size_t i = 0; i < sizeof tab / sizeof *tab; i++) if (!strcmp(l, tab[i].code)) return tab[i].lang;
  return -1;
}

static int system_language(void) {
  if (sys_lang != -2) return sys_lang;
  sys_lang = -1;
#if SDL_VERSION_ATLEAST(2, 0, 14)
  SDL_Locale *loc = SDL_GetPreferredLocales();
  if (loc) {
    for (SDL_Locale *p = loc; p->language && sys_lang < 0; p++) {
      char s[32]; snprintf(s, sizeof s, "%s", p->language);
      sys_lang = lang_from_locale(s);
    }
    SDL_free(loc);
  }
#endif
  if (sys_lang < 0) {
    const char *e = getenv("LC_ALL"); if (!e || !*e) e = getenv("LC_MESSAGES"); if (!e || !*e) e = getenv("LANG");
    if (e) sys_lang = lang_from_locale(e);
  }
  return sys_lang;
}

static void update(void) {
  lang_current = choice >= 0 ? choice : card_lang >= 0 ? card_lang : system_language() >= 0 ? system_language() : LANG_EN;
}
void lang_set_choice(int c) { choice = c >= 0 && c < NL ? c : -1; update(); }
int lang_choice(void) { return choice; }

/* The memory card image: 16 blocks of 8 KB, the first the directory. A save's first block starts with "SC" and, since
 * patch 0193, keeps a copy of the options at 0x50 ("O", a count, the save number u16, the options): the language is
 * the 8th option. The newest save (the highest number) says. */
int lang_from_card(const uint8_t *card, size_t n) {
  if (!card || n < 16 * 8192) return -1;
  int best = -1; unsigned best_no = 0; bool any = false;
  for (int b = 1; b < 16; b++) {
    const uint8_t *h = card + (size_t)b * 8192, *dir = card + (size_t)b * 128;
    if ((dir[0] & 0xF0) != 0x50 || (dir[0] & 0x0F) != 1 || h[0] != 'S' || h[1] != 'C' || h[0x50] != 'O') continue;
    int count = h[0x51] & 31;
    unsigned no = (unsigned)(h[0x52] | h[0x53] << 8);
    if (count < 8 || h[0x54 + 7] >= NL) continue;
    if (!any || no > best_no) { any = true; best_no = no; best = h[0x54 + 7]; }
  }
  return best;
}
void lang_note_card(const uint8_t *card, size_t n) { card_lang = lang_from_card(card, n); update(); }

uint32_t lang_utf8_next(const char **sp) {
  const unsigned char *s = (const unsigned char *)*sp;
  uint32_t c = s[0]; int n = 0;
  if (!c) return 0;
  if (c < 0x80) { *sp += 1; return c; }
  if ((c & 0xE0) == 0xC0) { c &= 0x1F; n = 1; }
  else if ((c & 0xF0) == 0xE0) { c &= 0x0F; n = 2; }
  else if ((c & 0xF8) == 0xF0) { c &= 0x07; n = 3; }
  else { *sp += 1; return 0xFFFD; }
  for (int i = 1; i <= n; i++) {
    if ((s[i] & 0xC0) != 0x80) { *sp += 1; return 0xFFFD; }   /* a cut-short sequence: one bad byte, then go on */
    c = c << 6 | (s[i] & 0x3F);
  }
  *sp += n + 1;
  return c;
}

uint32_t lang_upper(uint32_t c) {
  if (c >= 'a' && c <= 'z') return c - 32;
  if (c >= 0xE0 && c <= 0xFE && c != 0xF7) return c - 32;   /* à..þ (but not ÷) */
  return c;
}
