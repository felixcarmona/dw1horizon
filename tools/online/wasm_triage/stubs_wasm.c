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
extern uint32_t hw_pad;
uint32_t PadRead(int32_t id) { (void)id; return hw_pad; }
int32_t VSync(int32_t m) { (void)m; return 0; }
void KAR_flushTiles(void) {}

/* libgs's model set-up, as the PlayStation's does it: a model loaded in the module (an online fight's dress) gets its
 * TMD's offsets made addresses, and every bone its object (GsGetLws only moves the bones that have one, and the
 * techniques' hits read where those bones are) */
void GsMapModelingData(uint32_t *p)
{
	uint32_t *o;
	int32_t i, n;

	if (p[0] & 1) return;
	p[0] |= 1;
	n = (int32_t)p[1];
	o = p + 2;
	for (i = 0; i < n; i++, o += 7) {
		o[0] += (uint32_t)(size_t)(p + 2);
		o[2] += (uint32_t)(size_t)(p + 2);
		o[4] += (uint32_t)(size_t)(p + 2);
	}
}

/* each primitive's size by (mode & 0xfd) - 0x20, then with flag bit 2 set; 0: not a primitive libgs knows */
static const uint8_t LINK_SIZE[30][2] = {
	{0x10, 0x18}, {0x10, 0x10}, {0, 0}, {0, 0}, {0x18, 0x18}, {0x1c, 0x1c}, {0, 0}, {0, 0}, {0x14, 0x20}, {0x10, 0x10},
	{0, 0}, {0, 0}, {0x20, 0x20}, {0x20, 0x20}, {0, 0}, {0, 0}, {0x14, 0x1c}, {0x18, 0x18}, {0, 0}, {0, 0},
	{0x1c, 0x1c}, {0x24, 0x24}, {0, 0}, {0, 0}, {0x18, 0x24}, {0x1c, 0x1c}, {0, 0}, {0, 0}, {0x24, 0x24}, {0x2c, 0x2c},
};

/* the bone takes object n; each run of primitives of one mode and flag is counted in its first header's low half */
void GsLinkObject4(uint32_t tmd, uint32_t *obj, int32_t n)
{
	uint32_t *o = (uint32_t *)(size_t)(tmd + n * 28);
	uint8_t *prim = (uint8_t *)(size_t)o[4], *first = prim;
	uint32_t i, count = o[5], mode = 0, flag = 0, m, f, k;
	unsigned short run = 0;

	obj[2] = (uint32_t)(size_t)o;
	for (i = 0; i < count; i++, run++) {
		m = prim[3];
		f = prim[2];
		if (mode != 0 && (m != mode || f != flag)) {
			*(unsigned short *)first = run;
			run = 0;
			first = prim;
		}
		mode = m;
		flag = f;
		k = (m & 0xfd) - 0x20;
		if (k < 30) prim += LINK_SIZE[k][(f & 4) != 0];
	}
	*(unsigned short *)first = run;
}
void KAR_replayTickPrims(void) {}
int32_t zhLookupFile(int32_t a, int32_t b) { (void)a; (void)b; return 0; }

char *strcpy(char *d, const char *s) { char *r = d; while ((*d++ = *s++)) ; return r; }
char *strcat(char *d, const char *s) { char *r = d; while (*d) d++; while ((*d++ = *s++)) ; return r; }
int strcmp(const char *a, const char *b) { while (*a && *a == *b) { a++; b++; } return (uint8_t)*a - (uint8_t)*b; }
char *strrchr(const char *s, int c) { const char *r = 0; do { if (*s == (char)c) r = s; } while (*s++); return (char *)r; }

uint8_t POSITION[16];
int8_t MOD_FONT;

/* the disc: file reads (effect data, ...) go through the game's own queue; the CD primitives copy the sectors from the
   host's disc image, at once (the real drive takes some frames; a server preloads before the match anyway) */
__attribute__((import_module("env"), import_name("hw_cd_read"))) void hw_cd_read(uint32_t dest, uint32_t lba, uint32_t sectors);
static uint8_t cd_pos[4];
static uint32_t cd_dest, cd_n;
static uint32_t bcd(uint8_t v) { return (v >> 4) * 10 + (v & 15); }
int32_t CdControl(int32_t cmd, int32_t param, int32_t res)
{
	(void)res;
	if (cmd == 2 && param) { /* CdlSetloc */
		const uint8_t *p = (const uint8_t *)(size_t)param;
		cd_pos[0] = p[0]; cd_pos[1] = p[1]; cd_pos[2] = p[2];
	}
	return 1;
}
/* the heap (PsyQ's malloc3, in the game's library code): the models a fight is dressed in (online_dress.c, loadMMD's
   NPC models) take blocks from a pool of the module's own, with the game's block header (a word, then the block's size
   in 8-byte units, the header included: npc_anim_trim.c's shrinkBlock reads it). A fight's instance makes a few loads
   and is thrown away whole, so a block is never given back. */
static uint8_t g_heap[1 << 20] __attribute__((aligned(8)));
static uint32_t g_heap_used;
void *malloc3(uint32_t size)
{
	uint32_t units = (size + 7) / 8 + 1;
	uint32_t *h;

	if (size == 0 || units > (sizeof(g_heap) - g_heap_used) / 8) return 0;
	h = (uint32_t *)(g_heap + g_heap_used);
	g_heap_used += units * 8;
	h[0] = 0;
	h[1] = units;
	return h + 2;
}
void free3(void *p) { (void)p; }

/* the disc's places as the CD library gives them (CdlLOC: minute, second, sector in BCD, then a pad byte); the reads by
   path (the models of CHDAT\MMDn, ...) look their file up in the disc's ISO 9660 directories, as CdSearchFile does */
static uint8_t tobcd(uint32_t v) { return (uint8_t)(((v / 10) << 4) | (v % 10)); }
int32_t CdIntToPos(int32_t i, int32_t p)
{
	uint8_t *q = (uint8_t *)(size_t)p;
	uint32_t s = (uint32_t)i + 150;
	q[0] = tobcd(s / 4500); q[1] = tobcd(s / 75 % 60); q[2] = tobcd(s % 75); q[3] = 0;
	return p;
}
int32_t CdPosToInt(int32_t p)
{
	const uint8_t *q = (const uint8_t *)(size_t)p;
	return (int32_t)((bcd(q[0]) * 60 + bcd(q[1])) * 75 + bcd(q[2])) - 150;
}
static uint8_t cd_dir[2048] __attribute__((aligned(4)));
static uint32_t le32(const uint8_t *p) { return p[0] | (p[1] << 8) | (p[2] << 16) | ((uint32_t)p[3] << 24); }
static int32_t upc(int32_t c) { return c >= 'a' && c <= 'z' ? c - 32 : c; }
int32_t CdSearchFile(int32_t fp, int32_t namep)
{
	uint8_t *f = (uint8_t *)(size_t)fp; /* CdlFILE: pos, size, name[16] */
	const char *name = (const char *)(size_t)namep, *c, *e;
	uint32_t lba, size, s, o, n, i;
	int32_t found;

	hw_cd_read((uint32_t)(size_t)cd_dir, 16, 1);
	lba = le32(cd_dir + 156 + 2);
	size = le32(cd_dir + 156 + 10);
	for (c = name; *c == '\\'; c++);
	while (*c) {
		for (e = c; *e && *e != '\\'; e++);
		n = (uint32_t)(e - c);
		found = 0;
		for (s = 0; !found && s < (size + 2047) / 2048; s++) {
			hw_cd_read((uint32_t)(size_t)cd_dir, lba + s, 1);
			for (o = 0; o < 2048 && cd_dir[o] != 0 && !found; o += cd_dir[o]) {
				const uint8_t *r = cd_dir + o;
				if (r[32] != n) continue;
				for (i = 0; i < n && upc(r[33 + i]) == upc((uint8_t)c[i]); i++);
				if (i < n) continue;
				lba = le32(r + 2);
				size = le32(r + 10);
				found = 1;
			}
		}
		if (!found) return 0;
		c = *e ? e + 1 : e;
	}
	CdIntToPos((int32_t)lba, fp);
	f[4] = (uint8_t)size; f[5] = (uint8_t)(size >> 8); f[6] = (uint8_t)(size >> 16); f[7] = (uint8_t)(size >> 24);
	return fp;
}
int32_t CdRead(int32_t n, int32_t buf, int32_t mode)
{
	(void)mode;
	cd_n = (uint32_t)n;
	cd_dest = (uint32_t)buf;
	return 1;
}
int32_t CdReadSync(int32_t a, int32_t b)
{
	(void)a; (void)b;
	if (cd_n) {
		uint32_t lba = (bcd(cd_pos[0]) * 60 + bcd(cd_pos[1])) * 75 + bcd(cd_pos[2]) - 150;
		hw_cd_read(cd_dest, lba, cd_n);
		cd_n = 0;
	}
	return 0;
}

/* the R3000's division (mips_div.py routes every 32-bit division and remainder by a variable here): no trap; by zero
 * LO is -1 (dividend 0 or more) or 1 and HI the dividend, divu by zero LO 0xFFFFFFFF; INT_MIN / -1 is INT_MIN, HI 0 */
int32_t __mips_sdiv(int32_t a, int32_t b) { return b == 0 ? (a < 0 ? 1 : -1) : (b == -1 ? (int32_t)(0u - (uint32_t)a) : a / b); }
int32_t __mips_srem(int32_t a, int32_t b) { return b == 0 ? a : (b == -1 ? 0 : a % b); }
uint32_t __mips_udiv(uint32_t a, uint32_t b) { return b == 0 ? 0xFFFFFFFFu : a / b; }
uint32_t __mips_urem(uint32_t a, uint32_t b) { return b == 0 ? a : a % b; }
