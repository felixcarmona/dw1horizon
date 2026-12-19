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
  int32_t pan_x, pan_y;  /* host: every drag's move added up, in picture pixels (the finger's move, reversed). Only its change
                          since the game last looked means anything: the game owns the view, the host never moves it back */
  int16_t foot_x, foot_y;/* game: where the Tamer's feet are in the picture, from its centre */
  uint32_t scroll;         /* host: a count of the menu swipe's steps (down counts up) */
  int32_t seen_x, seen_y;  /* game: how far the view is from its place on the Tamer now (0, 0: at home) */
  uint32_t held;           /* host: a finger is down on the field (the game does not take the view home under it) */
  uint32_t zoom;           /* host: how much larger the game draws the field, in 1/256 */
  int16_t zoom_x, zoom_y;  /* host: the point of the picture, from its centre, that the larger view is centred on */
} TapBlock;

static bool tap_on;                 /* --tap, or the setting */
/* the field's view: a drag pans the camera (the game does it, from pan_x/pan_y), a pinch or the wheel zooms (the host crops the picture) */
#define TAP_ZOOM_MAX 1.9f   /* (the GPU draws no shape over 511 lines: the game's tallest, 256, stays under it) */
static float tap_zoom = 1.0f;       /* what the player asked for, 1 .. TAP_ZOOM_MAX */
static float tap_zoom_cur = 1.0f;   /* what is shown: eased, and 1 off the field */
static float tap_zcx = 0.5f, tap_zcy = 0.5f;   /* the crop's centre, as fractions of the picture */
static float tap_z0x, tap_z0y;      /* the crop's top left, as fractions of the picture */
static float tap_panf_x, tap_panf_y, tap_lx, tap_ly;   /* every drag added up (picture pixels), where the finger was last */
static bool tap_free_cam;           /* the player panned and the view is not back on the Tamer: the zoom does not hold the Tamer in view */
static bool tap_pinch;              /* a second finger is down: this touch is a zoom */
static TapBlock tap_state;          /* what the host knows */
static bool tap_dirty;
static uint32_t tap_wrote_seq;      /* what the block was last given: anything else found there came with a loaded state */
static int32_t tap_wrote_x, tap_wrote_y;
static uint32_t tap_drag_ms, tap_frame_n;   /* the frame the view was last dragged at, and the frame now */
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
static int tap_r2;                  /* frames left of an R2 press: a tap on a battle's speed button */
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
    if (tap_state.down && !tap_swiped && !tap_pinch) { tap_state.x = tap_sx; tap_state.y = tap_sy; tap_state.seq++; tap_dirty = true; if (tap_ctx & TAP_CTX_WALK) tap_free_cam = false; }
  }
  if (tap_state.down && !tap_swiped && tap_pad_mode()) tap_confirm = 10;
  if (tap_state.down && !tap_swiped && !(tap_ctx & 1)) { tap_start = 6; tap_confirm = 10; }   /* the intro, the title: a tap is Start and Confirm */
  if (tap_state.down && !tap_swiped && (tap_ctx & TAP_CTX_UI) && !(tap_ctx & (TAP_CTX_OWNED | TAP_CTX_TEXT))) tap_confirm = 10;
}

static int tap_lines = 224;   /* the game lines the picture's height shows: the console's edge lines are cut off (of 240) */

/* window point -> picture point (picture rect dx,dy,dw,dh in window pixels; pic_w game pixels wide, 240 high) */
static void tap_press(int wx, int wy, int dx, int dy, int dw, int dh, int pic_w, bool down, bool is_new) {
  if (dw <= 0 || dh <= 0) return;
  float fx = (float)(wx - dx) / dw, fy = (float)(wy - dy) / dh;
  if (fx < 0) fx = 0; if (fx > 1) fx = 1; if (fy < 0) fy = 0; if (fy > 1) fy = 1;
  if (tap_zoom_cur > 1.001f) { fx = tap_z0x + fx / tap_zoom_cur; fy = tap_z0y + fy / tap_zoom_cur; }   /* a zoomed picture shows only a part of it */
  tap_state.x = (int16_t)(fx * pic_w - pic_w / 2.0f);
  tap_state.y = (int16_t)(fy * tap_lines - tap_lines / 2);
  tap_state.pic_w = (uint32_t)pic_w;
  tap_state.down = down;
  tap_cx = wx; tap_cy = wy; tap_dh = dh;
  if (is_new) { tap_ox = wx; tap_oy = wy; }
  if (!is_new && tap_drag_mode() && (fabsf(wx - tap_ox) > dh * 0.06f || fabsf(wy - tap_oy) > dh * 0.06f)) tap_swiped = true;
  if (!is_new && tap_defer) {   /* a drag in a menu scrolls: Up or Down once for each step of the finger */
    float slop = (tap_ctx & TAP_CTX_WALK) ? dh * 0.06f : dh * 0.03f;   /* a finger on the field wobbles: a tap on a map exit must not turn into a camera drag */
    if (hypotf(wx - tap_ox, wy - tap_oy) > slop) tap_swiped = true;
    if (tap_swiped && !(tap_ctx & TAP_CTX_WALK) && fabsf(wy - tap_ay) >= dh * 0.07f) { bool dn = wy < tap_ay; tap_dir_id = dn ? 5 : 4; tap_dir_hold = 2; tap_ay = wy; tap_state.scroll += dn ? 1u : (uint32_t)-1; }
  }
  if (!is_new && (tap_ctx & TAP_CTX_WALK) && tap_swiped && !tap_pinch) {   /* on the field a drag pans the camera: the world follows the finger */
    float z = tap_zoom_cur > 1.0f ? tap_zoom_cur : 1.0f;
    tap_panf_x -= (wx - tap_lx) / dw * pic_w / z;
    tap_panf_y -= (wy - tap_ly) / dh * tap_lines / z;
    tap_state.pan_x = (int32_t)lroundf(tap_panf_x); tap_state.pan_y = (int32_t)lroundf(tap_panf_y);
    tap_free_cam = true; tap_drag_ms = tap_frame_n;
  }
  tap_lx = wx; tap_ly = wy;
  if (is_new) {
    tap_ax = wx; tap_ay = wy; tap_swiped = false; tap_held = 0; tap_pinch = false;
    tap_defer = ((tap_ctx & (TAP_CTX_MENU | TAP_CTX_UI)) && !(tap_ctx & (TAP_CTX_BATTLE | TAP_CTX_WALK))) || (tap_ctx & TAP_CTX_WALK);   /* on the field the walk starts when the finger lifts: a drag pans */
    /* a battle's speed button (the game draws it 126 right of the console's left edge, 96 under the middle, for a pad's
       R2; mod_qol.c): a finger on it presses R2, and is no tap of the fight's */
    int bx = tap_state.x - (pic_w / 2 - 160 + 126), by = tap_state.y;
    if ((tap_ctx & TAP_CTX_BATTLE) && !(tap_ctx & TAP_CTX_TEXT) && bx >= -10 && bx <= 34 && by >= 78 && by <= 111) {
      tap_r2 = 6; tap_swiped = true; tap_defer = false; tap_dirty = true;
      return;
    }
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

/* a pinch or the wheel: the zoom asked for, within its limits */
static void tap_zoom_by(float f) {
  tap_zoom *= f;
  if (tap_zoom < 1.0f) tap_zoom = 1.0f;
  if (tap_zoom > TAP_ZOOM_MAX) tap_zoom = TAP_ZOOM_MAX;
}

/* every frame, with the machine's RAM: write the block (a header fresh each time: a reset or a state load must not lose it) */
static void tap_publish(uint8_t *ram, size_t size) {
  static bool was_on;
  if (!ram || size < (size_t)TAP_OFFSET + sizeof(TapBlock)) return;
  if (!tap_on) { if (was_on) memset(ram + TAP_OFFSET, 0, sizeof(TapBlock)); was_on = false; return; }   /* tap mode switched off: the game stops drawing and reading it */
  was_on = true;
  TapBlock *b = (TapBlock *)(ram + TAP_OFFSET);
  tap_frame_n++;
  if (b->magic == TAP_MAGIC && (b->seq != tap_wrote_seq || b->pan_x != tap_wrote_x || b->pan_y != tap_wrote_y)) {   /* a state was loaded (resume, quick load): its counts go on, or the game takes them for a new tap and a drag */
    tap_state.seq = b->seq + (tap_state.seq - tap_wrote_seq);
    tap_state.pan_x = b->pan_x; tap_state.pan_y = b->pan_y; tap_panf_x = (float)b->pan_x; tap_panf_y = (float)b->pan_y;
  }
  {   /* the game runs its field loop every second or third frame, so what it said lives a few frames */
    static uint32_t last = 0xffff; static int ttl;
    uint32_t c = b->magic == TAP_MAGIC ? b->game : 0;
    { static int force = -1; if (force < 0) force = getenv("HZ_TAP_FORCE_CTX") ? atoi(getenv("HZ_TAP_FORCE_CTX")) : 0; c |= force; }   /* (tests) a context the game is not in */
    if (c) { tap_ctx = c; ttl = (c & TAP_CTX_OWNED) ? 40 : 5; }   /* a page that owns its taps keeps the context through a slow load: a gap must not turn a tap into Start + Confirm */ else if (ttl > 0 && --ttl == 0) tap_ctx = 0;
    if (tap_ctx != last && getenv("HZ_TAP_DEBUG")) fprintf(stderr, "tap: game context %u\n", tap_ctx), last = tap_ctx;
  }
  if (getenv("HZ_TAP_DEBUG") && b->magic == TAP_MAGIC) { static unsigned n; if ((n++ % 10) == 0) fprintf(stderr, "foot %d %d pan %d %d ctx %u\n", b->foot_x, b->foot_y, b->pan_x, b->pan_y, tap_ctx); }
  /* the game takes the view home (a walk, or left alone a while) and says where it is: at home again, the zoom holds the Tamer */
  if (tap_free_cam && !(tap_state.down && tap_swiped) && tap_frame_n - tap_drag_ms > 12 && b->magic == TAP_MAGIC && !b->seen_x && !b->seen_y) tap_free_cam = false;
  {   /* the zoom: only on the field (a text box, a menu or a battle shows the whole picture), eased; the crop keeps the Tamer in view unless the player panned away */
    static float env = -1; if (env < 0) env = getenv("HZ_TAP_ZOOM") ? (float)atof(getenv("HZ_TAP_ZOOM")) : 0;
    if (env >= 1.0f) tap_zoom = env;
    float target = (tap_ctx & TAP_CTX_WALK) ? tap_zoom : 1.0f;
    tap_zoom_cur += (target - tap_zoom_cur) * 0.25f;
    if (fabsf(target - tap_zoom_cur) < 0.01f) tap_zoom_cur = target;
    float z = tap_zoom_cur, hw = 0.5f / z, cx = 0.5f, cy = 0.5f, tx = 0.5f, ty = 0.5f;
    bool tamer = z > 1.001f && b->magic == TAP_MAGIC && tap_state.pic_w;
    if (tamer) {
      tx = (b->foot_x + tap_state.pic_w / 2.0f) / tap_state.pic_w; ty = (b->foot_y + tap_lines / 2.0f) / tap_lines;
      float m = hw * 0.35f;
      if (!tap_free_cam) {
        if (tx < cx - hw + m) cx = tx + hw - m; else if (tx > cx + hw - m) cx = tx - hw + m;
        if (ty < cy - hw + m) cy = ty + hw - m; else if (ty > cy + hw - m) cy = ty - hw + m;
      }
    }
    tap_zcx += (cx - tap_zcx) * 0.3f; tap_zcy += (cy - tap_zcy) * 0.3f;
    if (tap_zcx < hw) tap_zcx = hw; if (tap_zcx > 1 - hw) tap_zcx = 1 - hw;
    if (tap_zcy < hw) tap_zcy = hw; if (tap_zcy > 1 - hw) tap_zcy = 1 - hw;
    tap_z0x = tap_zcx - hw; tap_z0y = tap_zcy - hw;
  }
  {   /* the game draws the zoom itself: it is told how much, and about which point */
    float pw = tap_state.pic_w ? tap_state.pic_w : 320.0f;
    b->zoom = (uint32_t)(tap_zoom_cur * 256 + 0.5f);
    b->zoom_x = (int16_t)lrintf((tap_z0x + 0.5f / tap_zoom_cur - 0.5f) * pw);
    b->zoom_y = (int16_t)lrintf((tap_z0y + 0.5f / tap_zoom_cur - 0.5f) * tap_lines);
  }
  b->scroll = tap_state.scroll; b->pan_x = tap_state.pan_x; b->pan_y = tap_state.pan_y;
  b->held = tap_state.down && (tap_ctx & TAP_CTX_WALK);
  b->x = tap_state.x; b->y = tap_state.y; b->down = (tap_ctx & TAP_CTX_WALK) ? 0 : tap_state.down; b->pic_w = tap_state.pic_w;
    b->seq = tap_state.seq; b->game = 0; b->magic = TAP_MAGIC;
  tap_wrote_seq = b->seq; tap_wrote_x = b->pan_x; tap_wrote_y = b->pan_y;
  tap_dirty = false;
}
#endif
