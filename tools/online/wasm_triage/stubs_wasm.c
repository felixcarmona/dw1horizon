/* Stand-ins for the console/SDK and non-combat symbols the battle code still references when linked to wasm32.
 * None of them takes part in the combat tick (spike 0.1 pass 5). Drawing is accepted and discarded, the disc and
 * sound calls report "nothing", the packet cursor points at a scratch area so prim-building code stays harmless. */
typedef int int32_t; typedef unsigned int uint32_t; typedef unsigned char uint8_t; typedef short int16_t; typedef signed char int8_t;
typedef unsigned long size_t;
extern uint32_t PSDCNT; /* libgte_c.c: frame counter that GsSwapDispBuff advances */

static uint8_t g_packets[1 << 16] __attribute__((aligned(16)));
static uint8_t *g_work = g_packets;
static int32_t g_active;

void AddPrim(void *ot, void *p) { (void)ot; (void)p; }
int32_t CdControl(int32_t a, int32_t b, int32_t c) { (void)a; (void)b; (void)c; return 0; }
int32_t CdIntToPos(int32_t i, int32_t p) { (void)i; return p; }
int32_t CdPosToInt(int32_t p) { (void)p; return 0; }
int32_t CdRead(int32_t a, int32_t b, int32_t c) { (void)a; (void)b; (void)c; return 0; }
int32_t CdReadSync(int32_t a, int32_t b) { (void)a; (void)b; return 0; }
int32_t CdSearchFile(int32_t a, int32_t b) { (void)a; (void)b; return 0; }
int32_t DrawSync(int32_t m) { (void)m; return 0; }
int32_t GetClut(int32_t x, int32_t y) { return (y << 6) | ((x >> 4) & 0x3f); }
void GsClearOt(int32_t a, int32_t b, int32_t c) { (void)a; (void)b; (void)c; }
void GsDrawOt(int32_t a) { (void)a; }
int32_t GsGetActiveBuff(void) { return g_active; }
int32_t GsGetWorkBase(void) { return (int32_t)(size_t)g_work; }
void GsSetOrign(int32_t x, int32_t y) { (void)x; (void)y; }
void GsSetWorkBase(int32_t p) { g_work = (uint8_t *)(size_t)p; }
void GsSortClear(int32_t r, int32_t g, int32_t b, int32_t ot) { (void)r; (void)g; (void)b; (void)ot; }
void GsSwapDispBuff(void) { g_active ^= 1; g_work = g_packets; PSDCNT++; if (PSDCNT == 0) PSDCNT = 1; }
void SetPolyFT4(void *p) { uint8_t *q = p; q[3] = 9; q[7] = 0x2c; }
void SetSemiTrans(void *p, int32_t abe) { uint8_t *q = p; if (abe) q[7] |= 2; else q[7] &= ~2; }
int32_t SpuGetKeyStatus(int32_t v) { (void)v; return 0; }
int32_t SsUtKeyOnV(int32_t a, int32_t b, int32_t c, int32_t d, int32_t e, int32_t f, int32_t g, int32_t h) { (void)a;(void)b;(void)c;(void)d;(void)e;(void)f;(void)g;(void)h; return 0; }
uint8_t SPECIES_RECRUITED_BITS[256];
uint32_t PadRead(int32_t id) { (void)id; return 0; }
int32_t VSync(int32_t m) { (void)m; return 0; }
void KAR_flushTiles(void) {}
void KAR_replayTickPrims(void) {}
int32_t modCpuProbe(void) { return 0; }
void modReplayMainMenu(void) {}
int32_t zhLookupFile(int32_t a, int32_t b) { (void)a; (void)b; return 0; }
int32_t digimonPara(int32_t id) { (void)id; return 0; }

char *strcpy(char *d, const char *s) { char *r = d; while ((*d++ = *s++)) ; return r; }
char *strcat(char *d, const char *s) { char *r = d; while (*d) d++; while ((*d++ = *s++)) ; return r; }
int strcmp(const char *a, const char *b) { while (*a && *a == *b) { a++; b++; } return (uint8_t)*a - (uint8_t)*b; }
char *strrchr(const char *s, int c) { const char *r = 0; do { if (*s == (char)c) r = s; } while (*s++); return (char *)r; }

uint8_t POSITION[16];
int8_t MOD_FONT;
