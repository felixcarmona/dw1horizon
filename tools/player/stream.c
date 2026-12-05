#include "stream.h"
#include <string.h>
#include <stdio.h>
#include <stdlib.h>

/* PartnerPara (include/dw/params.h): a u32 condition, then int16 fields. Offsets checked against the build by the
 * game's table sizes (st_attach) and tools/test_stream_layout.py. */
enum { P_SICK = 18, P_POOP = 24, P_VIRUS = 30, P_TIRED = 34, P_DISC = 40, P_HAPPY = 42, P_ENERGY = 60, P_FOOD = 62,
       P_WEIGHT = 66, P_MISTAKES = 82, P_SIZE = 132 };
/* Stats: BaseStats off def speed brain (4 x i16), 8 bytes of moves, hp mp; CurrentStats hp mp */
enum { S_OFF = 0, S_DEF = 2, S_SPD = 4, S_BRN = 6, S_HP = 16, S_MP = 18, S_CHP = 20, S_CMP = 22, S_SIZE = 32 };
#define HPMP_CAP 30000
#define STAT_CAP 9999
#define BITS_CAP 999999

static uint32_t rd32(const uint8_t *r, uint32_t o) { return r[o] | r[o+1] << 8 | r[o+2] << 16 | (uint32_t)r[o+3] << 24; }
static void wr32(uint8_t *r, uint32_t o, uint32_t v) { r[o] = v; r[o+1] = v >> 8; r[o+2] = v >> 16; r[o+3] = v >> 24; }
static int16_t rd16(const uint8_t *r, uint32_t o) { return (int16_t)(r[o] | r[o+1] << 8); }
static void wr16(uint8_t *r, uint32_t o, int v) { r[o] = v; r[o+1] = v >> 8; }
static int clampi(int v, int lo, int hi) { return v < lo ? lo : v > hi ? hi : v; }

/* a game address (0x80xxxxxx) as an offset into the RAM, 0 when it is not inside it */
static uint32_t off(uint32_t addr, size_t size) {
  if ((addr & 0xFF000000u) != 0x80000000u) return 0;
  uint32_t o = addr & 0x00FFFFFFu;
  return o && o < size ? o : 0;
}

int st_attach(StGame *g, uint8_t *ram, size_t size) {
  memset(g, 0, sizeof *g);
  if (!ram || size < 0x200000) return 0;
  for (uint32_t o = 0x10000; o + 48 <= 0x200000 && o + 48 <= size; o += 4) {
    if (rd32(ram, o) != ST_MARKER || rd32(ram, o + 4) != ST_VERSION) continue;
    if (rd32(ram, o + 40) != P_SIZE || rd32(ram, o + 44) != S_SIZE) continue;   /* another layout: do nothing */
    uint32_t *f[8] = { &g->care, &g->stats, &g->bits, &g->paused, &g->tamer, &g->state, &g->menu, &g->species };
    int ok = 1;
    for (int i = 0; i < 8; i++) { *f[i] = off(rd32(ram, o + 8 + 4 * i), size); if (!*f[i]) ok = 0; }
    if (!ok) continue;
    g->ram = ram; g->size = size; g->table = o;
    return 1;
  }
  return 0;
}

int st_alive(const StGame *g) {
  return g->ram && rd32(g->ram, g->table) == ST_MARKER && rd32(g->ram, g->table + 4) == ST_VERSION;
}

int st_free(const StGame *g) {
  if (!g->ram) return 0;
  return rd32(g->ram, g->paused) == 1 && (int8_t)g->ram[g->tamer] == 0 && (int8_t)g->ram[g->state] == 0
         && rd32(g->ram, g->menu) == 0;
}

/* ---- the effects: each changes fields inside the game's own limits and never touches a story flag, the map, an NPC,
 * the recruits, an item or the save ---- */
typedef struct { const char *id; int (*run)(const StGame *, int, char *, size_t); } Impl;

static int addp(const StGame *g, int field, int d, int lo, int hi) {
  int v = clampi(rd16(g->ram, g->care + field) + d, lo, hi);
  wr16(g->ram, g->care + field, v); return v;
}
static int adds(const StGame *g, int field, int d, int lo, int hi) {
  int v = clampi(rd16(g->ram, g->stats + field) + d, lo, hi);
  wr16(g->ram, g->stats + field, v); return v;
}
#define M(...) snprintf(msg, n, __VA_ARGS__)

static int e_feast(const StGame *g, int a, char *msg, size_t n)   { addp(g, P_FOOD, a, 0, 1440); M("Feast!"); return 1; }
static int e_hunger(const StGame *g, int a, char *msg, size_t n)  { (void)a; wr16(g->ram, g->care + P_FOOD, 0); M("So hungry!"); return 1; }
static int e_pamper(const StGame *g, int a, char *msg, size_t n)  { addp(g, P_HAPPY, a, -100, 100); addp(g, P_DISC, a / 2, 0, 100); M("Pampered"); return 1; }
static int e_lazy(const StGame *g, int a, char *msg, size_t n)    { addp(g, P_HAPPY, -a, -100, 100); addp(g, P_DISC, -a / 2, 0, 100); M("Feeling lazy"); return 1; }
static int e_rest(const StGame *g, int a, char *msg, size_t n)    { addp(g, P_TIRED, -a, 0, 100); M("Rested"); return 1; }
static int e_tired(const StGame *g, int a, char *msg, size_t n)   { addp(g, P_TIRED, a, 0, 100); M("Tired out"); return 1; }
static int e_bless(const StGame *g, int a, char *msg, size_t n)   {
  (void)a; wr16(g->ram, g->stats + S_CHP, rd16(g->ram, g->stats + S_HP)); wr16(g->ram, g->stats + S_CMP, rd16(g->ram, g->stats + S_MP)); M("Full HP and MP"); return 1; }
static int e_hurt(const StGame *g, int a, char *msg, size_t n)    {
  int hp = rd16(g->ram, g->stats + S_CHP); hp = clampi(hp - hp * a / 100, 1, HPMP_CAP);   /* never to 0 */
  wr16(g->ram, g->stats + S_CHP, hp); M("Ouch"); return 1; }
static int e_bits(const StGame *g, int a, char *msg, size_t n)    {
  int v = (int)rd32(g->ram, g->bits); v = clampi(v + a, 0, BITS_CAP); wr32(g->ram, g->bits, (uint32_t)v); M("+%d bits", a); return 1; }
static int e_tax(const StGame *g, int a, char *msg, size_t n)     {
  int v = (int)rd32(g->ram, g->bits); int t = a < v / 4 ? a : v / 4;   /* at most a quarter of what they have */
  wr32(g->ram, g->bits, (uint32_t)(v - t)); M("Tax: -%d bits", t); return 1; }
static int e_train(const StGame *g, int a, char *msg, size_t n)   {
  static const int f[] = { S_OFF, S_DEF, S_SPD, S_BRN }; static const char *nm[] = { "Offense", "Defense", "Speed", "Brains" };
  int i = rand() % 4; adds(g, f[i], a, 1, STAT_CAP); M("%s +%d", nm[i], a); return 1; }
static int e_poop(const StGame *g, int a, char *msg, size_t n)    { (void)a; wr16(g->ram, g->care + P_POOP, 0); M("Nature calls"); return 1; }
static int e_chunky(const StGame *g, int a, char *msg, size_t n)  { addp(g, P_WEIGHT, a, 1, 99); M("Weight +%d", a); return 1; }
static int e_slim(const StGame *g, int a, char *msg, size_t n)    { addp(g, P_WEIGHT, -a, 1, 99); M("Weight -%d", a); return 1; }

static int e_vital(const StGame *g, int a, char *msg, size_t n)   { adds(g, S_HP, a, 1, HPMP_CAP); M("Max HP +%d", a); return 1; }
static int e_focus(const StGame *g, int a, char *msg, size_t n)   { adds(g, S_MP, a, 1, HPMP_CAP); M("Max MP +%d", a); return 1; }
static int e_sulk(const StGame *g, int a, char *msg, size_t n)    { addp(g, P_HAPPY, -a, -100, 100); M("Sulking"); return 1; }
static int e_scold(const StGame *g, int a, char *msg, size_t n)   { addp(g, P_DISC, a, 0, 100); addp(g, P_HAPPY, -a / 3, -100, 100); M("Scolded: more discipline"); return 1; }

static const StEffect CATALOG[] = {
  { "feast",   +1, 400, "Feast: the partner is fed" },
  { "pamper",  +1, 15,  "Pampering: mood and discipline up" },
  { "rest",    +1, 30,  "Rest: tiredness down" },
  { "bless",   +1, 0,   "Blessing: full HP and MP" },
  { "bits",    +1, 300, "Bits rain" },
  { "train",   +1, 1,   "Training: +1 to a random stat" },
  { "slim",    0,  2,   "Diet: weight down" },
  { "chunky",  0,  2,   "Snack: weight up" },
  { "hunger",  -1, 0,   "Hunger: the partner is starving" },
  { "lazy",    -1, 15,  "Laziness: mood and discipline down" },
  { "tired",   -1, 30,  "Exhaustion: tiredness up" },
  { "hurt",    -1, 25,  "Ouch: a quarter of the HP lost, never lethal" },
  { "tax",     -1, 300, "Tax: some bits lost, never more than a quarter" },
  { "poop",    -1, 0,   "Nature calls: the partner needs the toilet" },
  { "vitality",+1, 20,  "Vitality: max HP up" },
  { "focus",   +1, 20,  "Focus: max MP up" },
  { "sulk",    -1, 60,  "Sulking: the partner's mood drops" },
  { "scold",   0,  15,  "Scolding: discipline up, a little sad" },
};
static const Impl IMPL[] = {
  { "feast", e_feast }, { "pamper", e_pamper }, { "rest", e_rest }, { "bless", e_bless }, { "bits", e_bits },
  { "train", e_train }, { "slim", e_slim }, { "chunky", e_chunky }, { "hunger", e_hunger }, { "lazy", e_lazy },
  { "tired", e_tired }, { "hurt", e_hurt }, { "tax", e_tax }, { "poop", e_poop },
  { "vitality", e_vital }, { "focus", e_focus }, { "sulk", e_sulk }, { "scold", e_scold },
};

const StEffect *st_effects(size_t *count) { *count = sizeof CATALOG / sizeof CATALOG[0]; return CATALOG; }

StResult st_apply(const StGame *g, const char *id, int arg, char *msg, size_t msgn) {
  if (msgn) msg[0] = 0;
  if (!g || !g->ram) return ST_NO_GAME;
  for (size_t i = 0; i < sizeof IMPL / sizeof IMPL[0]; i++) {
    if (strcmp(IMPL[i].id, id)) continue;
    if (!st_free(g)) return ST_NOT_NOW;
    int a = arg > 0 ? arg : CATALOG[i].dflt;
    if (a > 10000) a = 10000;   /* a bad config cannot push an amount past sense */
    return IMPL[i].run(g, a, msg, msgn) ? ST_DONE : ST_REFUSED;
  }
  return ST_UNKNOWN;
}
