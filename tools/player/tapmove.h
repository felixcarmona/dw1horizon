/* Touch-native mode ("tap mode", --tap): the whole game plays with clicks and taps, no pad drawn over it. The host turns
 * a left click or a finger into a point of the game's picture and writes it into a small block of the 8 MB machine's
 * extra RAM; the game's patch (tamer.c, "Tap mode") reads it and walks the Tamer there. The block sits at 0x807F0000
 * (offset 0x7F0000 into the core's RAM); with 2 MB that address mirrors low RAM, so the host never writes it and the
 * game checks the magic first. Header only: the host includes it once. */
#ifndef TAPMOVE_H
#define TAPMOVE_H
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <stdbool.h>
#include <stdio.h>
#include <math.h>
#include <stdlib.h>

#define TAP_MAGIC 0x43545A48u   /* "HZTC" */
#define TAP_OFFSET 0x7F0000u

typedef struct {
  uint32_t magic;
  uint32_t seq;          /* host: +1 at every press */
  int16_t x, y;          /* host: the point, in picture pixels from the centre (the game's worldPosToScreenPos2 frame) */
  uint32_t down;         /* host: the button/finger is held */
  uint32_t pic_w;        /* host: the picture's width in game pixels (320, or the wide picture's) */
  uint32_t game;         /* game, rewritten every frame (the host clears it after reading, so a silent game reads 0):
                          bit 0 alive, bit 1 a text box waits, bit 2 a list menu is open */
} TapBlock;

static bool tap_on;                 /* --tap, or the setting */
static TapBlock tap_state;          /* what the host knows */
static bool tap_dirty;
static uint32_t tap_ctx;            /* what the game said last frame */
static float tap_ax, tap_ay;        /* where the finger last made a step, in window pixels */
static bool tap_defer;              /* this touch's tap waits for the finger to lift: a menu's, where a drag scrolls instead */
static int16_t tap_sx, tap_sy;      /* where a held-back touch began, in picture points */
static bool tap_swiped;             /* the touch in progress moved: it is a swipe, not a tap */
static int tap_dir_id = -1, tap_dir_hold;   /* the direction a swipe presses, and frames left */
static int tap_held, tap_cancel;     /* frames the finger has stayed still; frames left of the Cancel a long press makes */
static float tap_ox, tap_oy, tap_cx, tap_cy; static int tap_dh = 240;   /* where the touch began and is now (window pixels), the picture's height in them */
/* the game is running with no text, menu, battle or free Tamer: a mini-game or a scene, played like a pad: drag = the direction held,
   tap = Confirm, a finger held still = Cancel, and the three buttons show */
static bool tap_pad_mode(void) { return (tap_ctx & 1) && !(tap_ctx & (2u | 4u | 8u | 16u | 64u)); }
/* the pad's directions are also a drag's in a battle (the fighters take them) */
static bool tap_drag_mode(void) { return tap_pad_mode() || ((tap_ctx & 32u) && !(tap_ctx & (2u | 4u | 16u))); }
static int tap_start;               /* frames left of a Start press: a tap where the game is not running yet (the intro, the title) */
static int tap_confirm;             /* frames left of a Confirm press the host adds (a tap on a text box or a menu) */
#define TAP_CTX_TEXT 2u
#define TAP_CTX_MENU 4u
#define TAP_CTX_UI 8u      /* a menu page or a battle: the pad's directions and Confirm are what a swipe and a tap are */
#define TAP_CTX_BATTLE 32u /* a battle: the three attack buttons show */
#define TAP_CTX_WALK 64u   /* the Tamer is free on the field */
#define TAP_CTX_TAPONLY 128u /* the title's menus: rows are picked by a tap, a swipe moves nothing */
#define TAP_CTX_JPBTN 256u /* JAPANESE CONTROLS: Circle confirms, not Cross */
#define TAP_CTX_OWNED 16u  /* the game reads the taps itself (a menu with rows to touch) */

/* the touch ended: a tap in a menu page or a battle is Confirm (the game's own rows read their taps themselves) */
static void tap_release(void) {
  if (tap_defer) {
    tap_defer = false;
    if (tap_state.down && !tap_swiped) { tap_state.x = tap_sx; tap_state.y = tap_sy; tap_state.seq++; tap_dirty = true; }
  }
  if (tap_state.down && !tap_swiped && tap_pad_mode()) tap_confirm = 10;
  if (tap_state.down && !tap_swiped && !(tap_ctx & 1)) { tap_start = 6; tap_confirm = 10; }   /* the intro, the title: a tap is Start and Confirm */
  if (tap_state.down && !tap_swiped && (tap_ctx & TAP_CTX_UI) && !(tap_ctx & (TAP_CTX_OWNED | TAP_CTX_TEXT))) tap_confirm = 10;
}

/* window point -> picture point (picture rect dx,dy,dw,dh in window pixels; pic_w game pixels wide, 240 high) */
static void tap_press(int wx, int wy, int dx, int dy, int dw, int dh, int pic_w, bool down, bool is_new) {
  if (dw <= 0 || dh <= 0) return;
  float fx = (float)(wx - dx) / dw, fy = (float)(wy - dy) / dh;
  if (fx < 0) fx = 0; if (fx > 1) fx = 1; if (fy < 0) fy = 0; if (fy > 1) fy = 1;
  tap_state.x = (int16_t)(fx * pic_w - pic_w / 2.0f);
  tap_state.y = (int16_t)(fy * 240 - 120);
  tap_state.pic_w = (uint32_t)pic_w;
  tap_state.down = down;
  tap_cx = wx; tap_cy = wy; tap_dh = dh;
  if (is_new) { tap_ox = wx; tap_oy = wy; }
  if (!is_new && tap_drag_mode() && (fabsf(wx - tap_ox) > dh * 0.06f || fabsf(wy - tap_oy) > dh * 0.06f)) tap_swiped = true;
  if (!is_new && tap_defer) {   /* a drag in a menu scrolls: Up or Down once for each step of the finger */
    if (fabsf(wx - tap_ox) > dh * 0.03f || fabsf(wy - tap_oy) > dh * 0.03f) tap_swiped = true;
    if (tap_swiped && fabsf(wy - tap_ay) >= dh * 0.07f) { tap_dir_id = wy < tap_ay ? 5 : 4; tap_dir_hold = 2; tap_ay = wy; }
  }
  if (is_new) {
    tap_ax = wx; tap_ay = wy; tap_swiped = false; tap_held = 0;
    tap_defer = (tap_ctx & (TAP_CTX_MENU | TAP_CTX_UI)) && !(tap_ctx & (TAP_CTX_BATTLE | TAP_CTX_WALK));
    if (tap_defer) { tap_sx = tap_state.x; tap_sy = tap_state.y; }   /* the tap happens when the finger lifts, if it did not drag */
    else tap_state.seq++;
    if (getenv("HZ_TAP_DEBUG")) fprintf(stderr, "tap: ctx=%u seq=%u\n", tap_ctx, tap_state.seq);
    if ((tap_ctx & TAP_CTX_TEXT) && !(tap_ctx & TAP_CTX_OWNED)) tap_confirm = 10;
  }
  tap_dirty = true;
}

/* the pad mode's direction bits: the finger's side of where it began, both axes when it went diagonally */
static uint32_t tap_pad_dirs(void) {
  if (!tap_on || !tap_state.down || !tap_drag_mode()) return 0;
  float mx = tap_cx - tap_ox, my = tap_cy - tap_oy, th = tap_dh * 0.06f; uint32_t b = 0;
  if (my < -th) b |= 1u << 4; else if (my > th) b |= 1u << 5;
  if (mx < -th) b |= 1u << 6; else if (mx > th) b |= 1u << 7;
  return b;
}

/* every frame, with the machine's RAM: write the block (a header fresh each time: a reset or a state load must not lose it) */
static void tap_publish(uint8_t *ram, size_t size) {
  static bool was_on;
  if (!ram || size < (size_t)TAP_OFFSET + sizeof(TapBlock)) return;
  if (!tap_on) { if (was_on) memset(ram + TAP_OFFSET, 0, sizeof(TapBlock)); was_on = false; return; }   /* tap mode switched off: the game stops drawing and reading it */
  was_on = true;
  TapBlock *b = (TapBlock *)(ram + TAP_OFFSET);
  {   /* the game runs its field loop every second or third frame, so what it said lives a few frames */
    static uint32_t last = 0xffff; static int ttl;
    uint32_t c = b->magic == TAP_MAGIC ? b->game : 0;
    { static int force = -1; if (force < 0) force = getenv("HZ_TAP_FORCE_CTX") ? atoi(getenv("HZ_TAP_FORCE_CTX")) : 0; c |= force; }   /* (tests) a context the game is not in */
    if (c) { tap_ctx = c; ttl = 5; } else if (ttl > 0 && --ttl == 0) tap_ctx = 0;
    if (tap_ctx != last && getenv("HZ_TAP_DEBUG")) fprintf(stderr, "tap: game context %u\n", tap_ctx), last = tap_ctx;
  }
  b->x = tap_state.x; b->y = tap_state.y; b->down = tap_state.down; b->pic_w = tap_state.pic_w;
  b->seq = tap_state.seq; b->game = 0; b->magic = TAP_MAGIC;
  tap_dirty = false;
}
#endif
