/*
 * libgte_c.c - a C replacement for the PlayStation SDK's libgte (and the few libgs helpers the
 * battle code uses), for a server compiled to WebAssembly (wasm32 / x86-64 little-endian).
 *
 * Part 1 is a software model of the GTE coprocessor written from the hardware semantics (the
 * psx-spx description); part 2 is the libgte API ported from the original MIPS assembly, line by
 * line, calling that model wherever the assembly executes a COP2 instruction.
 *
 * Plain C99, stdint + string only. Little-endian memory is assumed (the structures are read through
 * 32-bit words exactly as the assembly does).
 *
 * The lookup tables come from gen/libgte_tables.h, which gen_libgte_tables.py extracts from the
 * decompiled asm (not committed: it derives from the game executable).
 */
#include <stdint.h>
#include <string.h>

#include "gen/libgte_tables.h"

/* ------------------------------------------------------------------------------------------ */
/* Part 1: the GTE register file                                                              */
/* ------------------------------------------------------------------------------------------ */

/* Registers 0-31 are the data registers (cop2r0-31), 32-63 the control registers (cop2r32-63).
   Stored in the form a read returns, except where noted. */
static int32_t wgte_reg[64];

#define GR_VXY0 0
#define GR_VZ0 1
#define GR_RGBC 6
#define GR_OTZ 7
#define GR_IR0 8
#define GR_IR1 9
#define GR_IR2 10
#define GR_IR3 11
#define GR_SXY0 12
#define GR_SXY1 13
#define GR_SXY2 14
#define GR_SXYP 15
#define GR_SZ0 16
#define GR_SZ1 17
#define GR_SZ2 18
#define GR_SZ3 19
#define GR_MAC0 24
#define GR_MAC1 25
#define GR_IRGB 28
#define GR_ORGB 29
#define GR_LZCS 30
#define GR_LZCR 31
#define CR_RT 32  /* 32..36 */
#define CR_TR 37  /* 37..39 */
#define CR_LLM 40 /* 40..44 */
#define CR_BK 45  /* 45..47 */
#define CR_LCM 48 /* 48..52 */
#define CR_FC 53  /* 53..55 */
#define CR_OFX 56
#define CR_OFY 57
#define CR_H 58
#define CR_DQA 59
#define CR_DQB 60
#define CR_ZSF3 61
#define CR_ZSF4 62
#define CR_FLAG 63

#define F_MAC1_POS (1u << 30)
#define F_MAC2_POS (1u << 29)
#define F_MAC3_POS (1u << 28)
#define F_MAC1_NEG (1u << 27)
#define F_MAC2_NEG (1u << 26)
#define F_MAC3_NEG (1u << 25)
#define F_IR1_SAT (1u << 24)
#define F_IR2_SAT (1u << 23)
#define F_IR3_SAT (1u << 22)
#define F_SZ3_OTZ_SAT (1u << 18)
#define F_DIV_OVF (1u << 17)
#define F_MAC0_POS (1u << 16)
#define F_MAC0_NEG (1u << 15)
#define F_SX2_SAT (1u << 14)
#define F_SY2_SAT (1u << 13)
#define F_IR0_SAT (1u << 12)
#define F_ERROR_MASK 0x7F87E000u

static uint32_t wgte_flag; /* FLAG while a command runs */

void wgte_reset(void)
{
    memset(wgte_reg, 0, sizeof(wgte_reg));
}

/* mtc2: write data register r (0-31) */
void wgte_mtc2(int r, int32_t v)
{
    switch (r) {
    case 1: case 3: case 5:
    case 8: case 9: case 10: case 11:
        wgte_reg[r] = (int16_t)v;
        break;
    case 7:
    case 16: case 17: case 18: case 19:
        wgte_reg[r] = (uint16_t)v;
        break;
    case GR_SXYP:
        wgte_reg[GR_SXY0] = wgte_reg[GR_SXY1];
        wgte_reg[GR_SXY1] = wgte_reg[GR_SXY2];
        wgte_reg[GR_SXY2] = v;
        break;
    case GR_IRGB:
        wgte_reg[GR_IRGB] = v & 0x7FFF;
        wgte_reg[GR_IR1] = (v & 0x1F) * 0x80;
        wgte_reg[GR_IR2] = ((v >> 5) & 0x1F) * 0x80;
        wgte_reg[GR_IR3] = ((v >> 10) & 0x1F) * 0x80;
        break;
    case GR_ORGB:
    case GR_LZCR:
        break; /* read-only */
    case GR_LZCS: {
        uint32_t u = (uint32_t)v, top = u >> 31, n = 0;
        wgte_reg[GR_LZCS] = v;
        while (n < 32 && ((u >> (31 - n)) & 1) == top)
            n++;
        wgte_reg[GR_LZCR] = (int32_t)n;
        break;
    }
    default:
        wgte_reg[r] = v;
        break;
    }
}

static int32_t sat5(int32_t v)
{
    return v < 0 ? 0 : (v > 0x1F ? 0x1F : v);
}

/* mfc2: read data register r (0-31) */
int32_t wgte_mfc2(int r)
{
    switch (r) {
    case GR_SXYP:
        return wgte_reg[GR_SXY2];
    case GR_IRGB:
    case GR_ORGB:
        return sat5(wgte_reg[GR_IR1] >> 7) | (sat5(wgte_reg[GR_IR2] >> 7) << 5) | (sat5(wgte_reg[GR_IR3] >> 7) << 10);
    default:
        return wgte_reg[r];
    }
}

/* ctc2: write control register r (0-31) */
void wgte_ctc2(int r, int32_t v)
{
    int i = 32 + r;
    switch (i) {
    case 36: case 44: case 52: /* RT33 / LLM33 / LCM33 */
    case CR_H: case CR_DQA: case CR_ZSF3: case CR_ZSF4:
        wgte_reg[i] = (int16_t)v; /* H reads back sign-extended on hardware */
        break;
    case CR_FLAG:
        v &= 0x7FFFF000;
        if (v & F_ERROR_MASK)
            v |= (int32_t)0x80000000u;
        wgte_reg[i] = v;
        break;
    default:
        wgte_reg[i] = v;
        break;
    }
}

/* cfc2: read control register r (0-31) */
int32_t wgte_cfc2(int r)
{
    return wgte_reg[32 + r];
}

/* ---- helpers for the command implementations ---- */

static int32_t half_lo(int32_t w) { return (int16_t)(uint32_t)w; }
static int32_t half_hi(int32_t w) { return (int16_t)((uint32_t)w >> 16); }

/* element (i,j) of the 3x3 matrix whose first control register is base (RT, LLM or LCM) */
static int32_t mat_at(int base, int i, int j)
{
    int idx = i * 3 + j;
    int32_t w = wgte_reg[base + idx / 2];
    if (idx == 8)
        return (int16_t)w;
    return (idx & 1) ? half_hi(w) : half_lo(w);
}

/* 44-bit accumulator check: sets the positive/negative overflow flag, keeps the 44-bit wrap */
static int64_t a44(int64_t v, uint32_t pos, uint32_t neg)
{
    if (v > (int64_t)0x7FFFFFFFFFFLL) {
        wgte_flag |= pos;
        v = (int64_t)(((uint64_t)v + 0x80000000000ULL) & 0xFFFFFFFFFFFULL) - (int64_t)0x80000000000LL;
    } else if (v < -(int64_t)0x80000000000LL) {
        wgte_flag |= neg;
        v = (int64_t)(((uint64_t)v + 0x80000000000ULL) & 0xFFFFFFFFFFFULL) - (int64_t)0x80000000000LL;
    }
    return v;
}

static int32_t sat_ir(int64_t v, uint32_t flag, int lm)
{
    int32_t lo = lm ? 0 : -0x8000;
    if (v > 0x7FFF) {
        wgte_flag |= flag;
        return 0x7FFF;
    }
    if (v < lo) {
        wgte_flag |= flag;
        return lo;
    }
    return (int32_t)v;
}

static void flag_finish(void)
{
    if (wgte_flag & F_ERROR_MASK)
        wgte_flag |= 0x80000000u;
    wgte_reg[CR_FLAG] = (int32_t)wgte_flag;
}

static uint32_t mac_pos(int n) { return n == 0 ? F_MAC1_POS : n == 1 ? F_MAC2_POS : F_MAC3_POS; }
static uint32_t mac_neg(int n) { return n == 0 ? F_MAC1_NEG : n == 1 ? F_MAC2_NEG : F_MAC3_NEG; }
static uint32_t ir_flag(int n) { return n == 0 ? F_IR1_SAT : n == 1 ? F_IR2_SAT : F_IR3_SAT; }

/* MAC0 = value with the 32-bit overflow flags (bits 16 and 15) */
static int32_t set_mac0(int64_t v)
{
    if (v > 0x7FFFFFFFLL)
        wgte_flag |= F_MAC0_POS;
    else if (v < -0x80000000LL)
        wgte_flag |= F_MAC0_NEG;
    wgte_reg[GR_MAC0] = (int32_t)v;
    return (int32_t)v;
}

/* the 0x101-entry table behind the divider (psx-spx: max(0, (0x40000/(i+0x100)+1)/2 - 0x101)) */
static int32_t unr_entry(int i)
{
    int32_t v = (0x40000 / (i + 0x100) + 1) / 2 - 0x101;
    return v < 0 ? 0 : v;
}

/* H / SZ3 as the GTE divider computes it (quotient in 1.16, clamped to 0x1FFFF) */
static uint32_t gte_divide(uint32_t h, uint32_t sz3)
{
    uint32_t z, n, d, u;
    if (h >= sz3 * 2u) {
        wgte_flag |= F_DIV_OVF;
        return 0x1FFFFu;
    }
    z = 0;
    while (z < 16 && !((sz3 << z) & 0x8000u))
        z++;
    n = h << z;
    d = sz3 << z;
    u = (uint32_t)unr_entry((int)((d - 0x7FC0u) >> 7)) + 0x101u;
    d = (uint32_t)(((int32_t)0x2000080 - (int32_t)(d * u)) >> 8);
    d = (uint32_t)((0x80 + (int32_t)(d * u)) >> 8);
    {
        uint64_t q = ((uint64_t)n * d + 0x8000u) >> 16;
        return q > 0x1FFFFu ? 0x1FFFFu : (uint32_t)q;
    }
}

/* one perspective transformation of vertex vi (0-2), as RTPS / each step of RTPT */
static void rtp_one(int vi, int sf, int lm)
{
    int32_t vx = half_lo(wgte_reg[GR_VXY0 + vi * 2]);
    int32_t vy = half_hi(wgte_reg[GR_VXY0 + vi * 2]);
    int32_t vz = half_lo(wgte_reg[GR_VZ0 + vi * 2]);
    int64_t mac[3];
    int i, shift = sf ? 12 : 0;
    int64_t z_raw;
    uint32_t q, h;
    int64_t m0;
    int32_t sx, sy, sz, ir0v;

    for (i = 0; i < 3; i++) {
        int64_t s = (int64_t)wgte_reg[CR_TR + i] * 0x1000;
        s = a44(s, mac_pos(i), mac_neg(i));
        s = a44(s + (int64_t)mat_at(CR_RT, i, 0) * vx, mac_pos(i), mac_neg(i));
        s = a44(s + (int64_t)mat_at(CR_RT, i, 1) * vy, mac_pos(i), mac_neg(i));
        s = a44(s + (int64_t)mat_at(CR_RT, i, 2) * vz, mac_pos(i), mac_neg(i));
        mac[i] = s;
    }
    z_raw = mac[2];
    for (i = 0; i < 3; i++) {
        int32_t m = (int32_t)(mac[i] >> shift);
        wgte_reg[GR_MAC1 + i] = m;
        if (i < 2) {
            wgte_reg[GR_IR1 + i] = sat_ir(m, ir_flag(i), lm);
        } else {
            /* IR3: the saturation flag is judged on MAC3 >> 12 whatever sf is */
            int64_t flag_val = z_raw >> 12;
            int32_t lo = lm ? 0 : -0x8000;
            if (flag_val > 0x7FFF || flag_val < lo)
                wgte_flag |= F_IR3_SAT;
            wgte_reg[GR_IR3] = m > 0x7FFF ? 0x7FFF : (m < lo ? lo : m);
        }
    }
    /* SZ FIFO */
    sz = (int32_t)(z_raw >> 12);
    wgte_reg[GR_SZ0] = wgte_reg[GR_SZ1];
    wgte_reg[GR_SZ1] = wgte_reg[GR_SZ2];
    wgte_reg[GR_SZ2] = wgte_reg[GR_SZ3];
    if (z_raw >> 12 > 0xFFFF) {
        wgte_flag |= F_SZ3_OTZ_SAT;
        sz = 0xFFFF;
    } else if (z_raw >> 12 < 0) {
        wgte_flag |= F_SZ3_OTZ_SAT;
        sz = 0;
    }
    wgte_reg[GR_SZ3] = sz;

    h = (uint16_t)wgte_reg[CR_H];
    q = gte_divide(h, (uint32_t)sz);

    m0 = (int64_t)q * wgte_reg[GR_IR1] + wgte_reg[CR_OFX];
    sx = set_mac0(m0) >> 16;
    m0 = (int64_t)q * wgte_reg[GR_IR2] + wgte_reg[CR_OFY];
    sy = set_mac0(m0) >> 16;
    if (sx > 0x3FF) { wgte_flag |= F_SX2_SAT; sx = 0x3FF; }
    else if (sx < -0x400) { wgte_flag |= F_SX2_SAT; sx = -0x400; }
    if (sy > 0x3FF) { wgte_flag |= F_SY2_SAT; sy = 0x3FF; }
    else if (sy < -0x400) { wgte_flag |= F_SY2_SAT; sy = -0x400; }
    wgte_reg[GR_SXY0] = wgte_reg[GR_SXY1];
    wgte_reg[GR_SXY1] = wgte_reg[GR_SXY2];
    wgte_reg[GR_SXY2] = (int32_t)(((uint32_t)sx & 0xFFFFu) | ((uint32_t)sy << 16));

    m0 = (int64_t)q * wgte_reg[CR_DQA] + wgte_reg[CR_DQB];
    ir0v = set_mac0(m0) >> 12;
    if (ir0v > 0x1000) { wgte_flag |= F_IR0_SAT; ir0v = 0x1000; }
    else if (ir0v < 0) { wgte_flag |= F_IR0_SAT; ir0v = 0; }
    wgte_reg[GR_IR0] = ir0v;
}

/* MVMVA */
static void gte_mvmva(uint32_t cmd)
{
    int sf = (cmd >> 19) & 1, lm = (cmd >> 10) & 1;
    int mx = (cmd >> 17) & 3, v = (cmd >> 15) & 3, cv = (cmd >> 13) & 3;
    int32_t m[3][3], vec[3], tr[3];
    int i, j, shift = sf ? 12 : 0;

    if (mx == 3) { /* the reserved "garbage" matrix */
        int32_t r = (int32_t)(wgte_reg[GR_RGBC] & 0xFF);
        m[0][0] = -(r << 4); m[0][1] = r << 4; m[0][2] = wgte_reg[GR_IR0];
        m[1][0] = m[1][1] = m[1][2] = mat_at(CR_RT, 0, 2);
        m[2][0] = m[2][1] = m[2][2] = mat_at(CR_RT, 1, 1);
    } else {
        int base = mx == 0 ? CR_RT : (mx == 1 ? CR_LLM : CR_LCM);
        for (i = 0; i < 3; i++)
            for (j = 0; j < 3; j++)
                m[i][j] = mat_at(base, i, j);
    }
    if (v == 3) {
        vec[0] = wgte_reg[GR_IR1]; vec[1] = wgte_reg[GR_IR2]; vec[2] = wgte_reg[GR_IR3];
    } else {
        vec[0] = half_lo(wgte_reg[GR_VXY0 + v * 2]);
        vec[1] = half_hi(wgte_reg[GR_VXY0 + v * 2]);
        vec[2] = half_lo(wgte_reg[GR_VZ0 + v * 2]);
    }
    for (i = 0; i < 3; i++)
        tr[i] = cv == 3 ? 0 : wgte_reg[(cv == 0 ? CR_TR : (cv == 1 ? CR_BK : CR_FC)) + i];

    for (i = 0; i < 3; i++) {
        int64_t s = a44((int64_t)tr[i] * 0x1000, mac_pos(i), mac_neg(i));
        if (cv == 2) {
            /* far-colour bug: the first two products only decide the flags; the result is the
               last product alone */
            int64_t flags_only = a44(s + (int64_t)m[i][0] * vec[0], mac_pos(i), mac_neg(i));
            flags_only = a44(flags_only + (int64_t)m[i][1] * vec[1], mac_pos(i), mac_neg(i));
            (void)sat_ir(flags_only >> shift, ir_flag(i), 0);
            s = (int64_t)m[i][2] * vec[2];
            s = a44(s, mac_pos(i), mac_neg(i));
        } else {
            s = a44(s + (int64_t)m[i][0] * vec[0], mac_pos(i), mac_neg(i));
            s = a44(s + (int64_t)m[i][1] * vec[1], mac_pos(i), mac_neg(i));
            s = a44(s + (int64_t)m[i][2] * vec[2], mac_pos(i), mac_neg(i));
        }
        wgte_reg[GR_MAC1 + i] = (int32_t)(s >> shift);
        wgte_reg[GR_IR1 + i] = sat_ir((int32_t)(s >> shift), ir_flag(i), lm);
    }
}

static void gte_nclip(void)
{
    int64_t sx0 = half_lo(wgte_reg[GR_SXY0]), sy0 = half_hi(wgte_reg[GR_SXY0]);
    int64_t sx1 = half_lo(wgte_reg[GR_SXY1]), sy1 = half_hi(wgte_reg[GR_SXY1]);
    int64_t sx2 = half_lo(wgte_reg[GR_SXY2]), sy2 = half_hi(wgte_reg[GR_SXY2]);
    set_mac0(sx0 * sy1 + sx1 * sy2 + sx2 * sy0 - sx0 * sy2 - sx1 * sy0 - sx2 * sy1);
}

static void gte_avsz(int four)
{
    int64_t sum = (int64_t)wgte_reg[GR_SZ1] + wgte_reg[GR_SZ2] + wgte_reg[GR_SZ3];
    int64_t zsf = four ? wgte_reg[CR_ZSF4] : wgte_reg[CR_ZSF3];
    int64_t r;
    if (four)
        sum += wgte_reg[GR_SZ0];
    r = (int64_t)set_mac0(zsf * sum) >> 12;
    if (r > 0xFFFF) { wgte_flag |= F_SZ3_OTZ_SAT; r = 0xFFFF; }
    else if (r < 0) { wgte_flag |= F_SZ3_OTZ_SAT; r = 0; }
    wgte_reg[GR_OTZ] = (int32_t)r;
}

static void gte_sqr(uint32_t cmd)
{
    int sf = (cmd >> 19) & 1, lm = (cmd >> 10) & 1, i;
    for (i = 0; i < 3; i++) {
        int64_t ir = wgte_reg[GR_IR1 + i];
        int32_t mv = (int32_t)((ir * ir) >> (sf ? 12 : 0));
        wgte_reg[GR_MAC1 + i] = mv;
        wgte_reg[GR_IR1 + i] = sat_ir(mv, ir_flag(i), lm);
    }
}

static void gte_op(uint32_t cmd)
{
    int sf = (cmd >> 19) & 1, lm = (cmd >> 10) & 1, i, sh = sf ? 12 : 0;
    int64_t d1 = mat_at(CR_RT, 0, 0), d2 = mat_at(CR_RT, 1, 1), d3 = mat_at(CR_RT, 2, 2);
    int64_t ir1 = wgte_reg[GR_IR1], ir2 = wgte_reg[GR_IR2], ir3 = wgte_reg[GR_IR3];
    int64_t v[3];
    v[0] = ir3 * d2 - ir2 * d3;
    v[1] = ir1 * d3 - ir3 * d1;
    v[2] = ir2 * d1 - ir1 * d2;
    for (i = 0; i < 3; i++) {
        int64_t s = a44(v[i], mac_pos(i), mac_neg(i)) >> sh;
        wgte_reg[GR_MAC1 + i] = (int32_t)s;
        wgte_reg[GR_IR1 + i] = sat_ir((int32_t)s, ir_flag(i), lm);
    }
}

/* number of commands the model does not implement that were issued (should stay 0) */
uint32_t wgte_unsupported;

/* run a GTE command word (the low 25 bits of the cop2 instruction) */
void wgte_cmd(uint32_t cmd)
{
    int sf = (cmd >> 19) & 1, lm = (cmd >> 10) & 1;
    wgte_flag = 0;
    switch (cmd & 0x3F) {
    case 0x01: rtp_one(0, sf, lm); break;
    case 0x06: gte_nclip(); break;
    case 0x0C: gte_op(cmd); break;
    case 0x12: gte_mvmva(cmd); break;
    case 0x28: gte_sqr(cmd); break;
    case 0x2D: gte_avsz(0); break;
    case 0x2E: gte_avsz(1); break;
    case 0x30: rtp_one(0, sf, lm); rtp_one(1, sf, lm); rtp_one(2, sf, lm); break;
    default: wgte_unsupported++; break;
    }
    flag_finish();
}

/* ------------------------------------------------------------------------------------------ */
/* Part 2: memory helpers and the libgte API                                                  */
/* ------------------------------------------------------------------------------------------ */

typedef struct { int16_t vx, vy, vz, pad; } LG_SVECTOR;
typedef struct { int32_t vx, vy, vz, pad; } LG_VECTOR;
typedef struct { int16_t m[3][3]; int32_t t[3]; } LG_MATRIX;

static int32_t ld_w(const void *p, int off) { int32_t v; memcpy(&v, (const uint8_t *)p + off, 4); return v; }
static int32_t ld_h(const void *p, int off) { int16_t v; memcpy(&v, (const uint8_t *)p + off, 2); return v; }
static int32_t ld_hu(const void *p, int off) { uint16_t v; memcpy(&v, (const uint8_t *)p + off, 2); return v; }
static void st_w(void *p, int off, int32_t v) { memcpy((uint8_t *)p + off, &v, 4); }
static void st_h(void *p, int off, int32_t v) { int16_t s = (int16_t)v; memcpy((uint8_t *)p + off, &s, 2); }

/* 32-bit multiply keeping the low word (multu/mult followed by mflo) */
#define MUL(a, b) ((int32_t)((uint32_t)(a) * (uint32_t)(b)))
#define SRA(x, n) ((int32_t)(x) >> (n))

/* ---- the inline-assembly stand-ins used by the compiled game code (see inline_n.h) ---- */

void wgte_ldv0(const void *v)
{
    wgte_mtc2(0, ld_w(v, 0));
    wgte_mtc2(1, ld_w(v, 4));
}

void wgte_ldv3(const void *a, const void *b, const void *c)
{
    wgte_mtc2(0, ld_w(a, 0)); wgte_mtc2(1, ld_w(a, 4));
    wgte_mtc2(2, ld_w(b, 0)); wgte_mtc2(3, ld_w(b, 4));
    wgte_mtc2(4, ld_w(c, 0)); wgte_mtc2(5, ld_w(c, 4));
}

void wgte_rtps(void) { wgte_cmd(0x0180001); }
void wgte_rtpt(void) { wgte_cmd(0x0280030); }

void wgte_stsxy(void *out) { st_w(out, 0, wgte_mfc2(14)); }

void wgte_stsxy3(void *a, void *b, void *c)
{
    st_w(a, 0, wgte_mfc2(12));
    st_w(b, 0, wgte_mfc2(13));
    st_w(c, 0, wgte_mfc2(14));
}

/* gte_stszotz: mfc2 SZ3, sra 2, sw */
void wgte_stszotz(void *out) { st_w(out, 0, SRA(wgte_mfc2(19), 2)); }

void wgte_SetRotMatrix(const void *m)
{
    wgte_ctc2(0, ld_w(m, 0)); wgte_ctc2(1, ld_w(m, 4));
    wgte_ctc2(2, ld_w(m, 8)); wgte_ctc2(3, ld_w(m, 12));
    wgte_ctc2(4, ld_w(m, 16));
}

void wgte_SetTransMatrix(const void *m)
{
    wgte_ctc2(5, ld_w(m, 20)); wgte_ctc2(6, ld_w(m, 24)); wgte_ctc2(7, ld_w(m, 28));
}


/* ---- sine / cosine / arctangent (rsin_tbl: sine of 0..0x400 quarter-turn steps; 4096 = full turn) ---- */

static int sin_1(int a) /* a in 0..0xFFF */
{
    if (a < 0x801) {
        if (a < 0x401)
            return rsin_tbl[a];
        return rsin_tbl[0x800 - a];
    }
    if (a < 0xC01)
        return -rsin_tbl[a - 0x800];
    return -rsin_tbl[0x1000 - a];
}

int rsin(int a)
{
    if (a >= 0)
        return sin_1(a & 0xFFF);
    return -sin_1((int)(0u - (uint32_t)a) & 0xFFF);
}

int rcos(int a)
{
    if (a < 0)
        a = (int)(0u - (uint32_t)a);
    a &= 0xFFF;
    if (a < 0x801) {
        if (a < 0x401)
            return rsin_tbl[0x400 - a];
        return -rsin_tbl[a - 0x400];
    }
    if (a < 0xC01)
        return -rsin_tbl[0xC00 - a];
    return rsin_tbl[a - 0xC00];
}

/* ratan2(y, x): angle in 4096 = full turn. The division is the assembly's signed 32-bit one. */
long ratan2(long y, long x)
{
    int32_t a0 = (int32_t)y, a1 = (int32_t)x, a2 = 0, a3 = 0, q, v1;
    if (a1 < 0) {
        a2 = 1;
        a1 = (int32_t)(0u - (uint32_t)a1);
    }
    if (a0 < 0) {
        a3 = 1;
        a0 = (int32_t)(0u - (uint32_t)a0);
    }
    if (a1 == 0 && a0 == 0)
        return 0;
    if (a0 < a1) {
        if (a0 & 0x7FE00000)
            q = a0 / (a1 >> 10);
        else
            q = (int32_t)((uint32_t)a0 << 10) / a1;
        v1 = ratan_tbl[q];
    } else {
        if (a1 & 0x7FE00000)
            q = a1 / (a0 >> 10);
        else
            q = (int32_t)((uint32_t)a1 << 10) / a0;
        v1 = 0x400 - ratan_tbl[q];
    }
    if (a2)
        v1 = 0x800 - v1;
    return a3 ? -v1 : v1;
}

/* ---- rotation matrices from angles (4096 = full turn) ---- */

/* rcossin_tbl[i]: low half = sin, high half = cos, of angle i */
#define TBL(i) ((int32_t)rcossin_tbl[(i) & 0xFFF])

/* Each function below follows the register use of the assembly (t0-t9 keep their names) so that a
   line-by-line comparison is possible. All values are 32-bit, as on the R3000. */

LG_MATRIX *RotMatrix(LG_SVECTOR *r, LG_MATRIX *m)
{
    int32_t t0, t1, t2, t3, t4, t5, t6, t7, t8, t9, lo;
    uint8_t *a1 = (uint8_t *)m;

    t7 = r->vx;
    if (t7 >= 0) {
        t9 = TBL(t7);
        t3 = (int16_t)t9;
        t0 = SRA(t9, 16);
    } else {
        t7 = (int32_t)(0u - (uint32_t)t7);
        t9 = TBL(t7);
        t8 = (int16_t)t9;
        t3 = -t8;
        t0 = SRA(t9, 16);
    }
    t7 = r->vy;
    if (t7 >= 0) {
        t9 = TBL(t7);
        t6 = (int16_t)t9;
        t4 = -t6;
        t1 = SRA(t9, 16);
    } else {
        t7 = (int32_t)(0u - (uint32_t)t7);
        t9 = TBL(t7);
        t4 = (int16_t)t9;
        t6 = -t4;
        t1 = SRA(t9, 16);
    }
    lo = MUL(t1, t3);
    t7 = r->vz;
    st_h(a1, 0x4, t6);
    t8 = lo;
    t9 = -t8;
    t6 = SRA(t9, 12);
    lo = MUL(t1, t0);
    st_h(a1, 0xA, t6);
    if (t7 >= 0) {
        t7 = lo;
        t6 = SRA(t7, 12);
        st_h(a1, 0x10, t6);
        t9 = TBL(t7 = r->vz);
        t5 = (int16_t)t9;
        t2 = SRA(t9, 16);
    } else {
        t8 = lo;
        t6 = SRA(t8, 12);
        st_h(a1, 0x10, t6);
        t7 = (int32_t)(0u - (uint32_t)t7);
        t9 = TBL(t7);
        t8 = (int16_t)t9;
        t5 = -t8;
        t2 = SRA(t9, 16);
    }
    lo = MUL(t2, t1);
    t7 = lo; t6 = SRA(t7, 12);
    st_h(a1, 0x0, t6);
    lo = MUL(t5, t1);
    t7 = lo; t6 = -t7; t7 = SRA(t6, 12);
    lo = MUL(t2, t4);
    st_h(a1, 0x2, t7);
    t7 = lo; t8 = SRA(t7, 12);
    lo = MUL(t8, t3);
    t7 = lo; t6 = SRA(t7, 12);
    lo = MUL(t5, t0);
    t7 = lo; t9 = SRA(t7, 12);
    t7 = t9 - t6;
    lo = MUL(t8, t0);
    st_h(a1, 0x6, t7);
    t6 = lo; t7 = SRA(t6, 12);
    lo = MUL(t5, t3);
    t6 = lo; t9 = SRA(t6, 12);
    t6 = t9 + t7;
    lo = MUL(t5, t4);
    st_h(a1, 0xC, t6);
    t7 = lo; t8 = SRA(t7, 12);
    lo = MUL(t8, t3);
    t7 = lo; t6 = SRA(t7, 12);
    lo = MUL(t2, t0);
    t7 = lo; t9 = SRA(t7, 12);
    t7 = t9 + t6;
    lo = MUL(t8, t0);
    st_h(a1, 0x8, t7);
    t6 = lo; t7 = SRA(t6, 12);
    lo = MUL(t2, t3);
    t6 = lo; t9 = SRA(t6, 12);
    t6 = t9 - t7;
    st_h(a1, 0xE, t6);
    return m;
}

LG_MATRIX *RotMatrixYXZ(LG_SVECTOR *r, LG_MATRIX *m)
{
    int32_t t0, t1, t2, t3, t4, t5, t6, t7, t8, t9, lo;
    uint8_t *a1 = (uint8_t *)m;

    t7 = r->vx;
    if (t7 >= 0) {
        t9 = TBL(t7);
        t8 = (int16_t)t9;
        t3 = t8;
        t6 = -t3;
        t0 = SRA(t9, 16);
    } else {
        t7 = (int32_t)(0u - (uint32_t)t7);
        t9 = TBL(t7);
        t6 = (int16_t)t9;
        t3 = -t6;
        t0 = SRA(t9, 16);
    }
    t7 = r->vy;
    if (t7 >= 0) {
        t9 = TBL(t7);
        t8 = (int16_t)t9;
        t4 = t8;
        t1 = SRA(t9, 16);
    } else {
        t7 = (int32_t)(0u - (uint32_t)t7);
        t9 = TBL(t7);
        t8 = (int16_t)t9;
        t4 = -t8;
        t1 = SRA(t9, 16);
    }
    lo = MUL(t4, t0);
    t7 = r->vz;
    st_h(a1, 0xA, t6);
    t8 = lo; t6 = SRA(t8, 12);
    lo = MUL(t1, t0);
    st_h(a1, 0x4, t6);
    if (t7 >= 0) {
        t7 = lo; t6 = SRA(t7, 12);
        st_h(a1, 0x10, t6);
        t9 = TBL(t7 = r->vz);
        t8 = (int16_t)t9;
        t5 = t8;
        t2 = SRA(t9, 16);
    } else {
        t8 = lo; t6 = SRA(t8, 12);
        st_h(a1, 0x10, t6);
        t7 = (int32_t)(0u - (uint32_t)t7);
        t9 = TBL(t7);
        t8 = (int16_t)t9;
        t5 = -t8;
        t2 = SRA(t9, 16);
    }
    lo = MUL(t5, t0);
    t7 = lo; t6 = SRA(t7, 12);
    st_h(a1, 0x6, t6);
    lo = MUL(t2, t0);
    t7 = lo; t6 = SRA(t7, 12);
    lo = MUL(t4, t3);
    st_h(a1, 0x8, t6);
    t7 = lo; t8 = SRA(t7, 12);
    lo = MUL(t8, t5);
    t7 = lo; t6 = SRA(t7, 12);
    lo = MUL(t1, t2);
    t7 = lo; t9 = SRA(t7, 12);
    t7 = t9 + t6;
    lo = MUL(t1, t5);
    st_h(a1, 0x0, t7);
    t6 = lo; t9 = SRA(t6, 12); t7 = -t9;
    lo = MUL(t8, t2);
    t6 = lo; t9 = SRA(t6, 12);
    t6 = t7 + t9;
    lo = MUL(t1, t3);
    st_h(a1, 0x2, t6);
    t7 = lo; t8 = SRA(t7, 12);
    lo = MUL(t8, t2);
    t7 = lo; t6 = SRA(t7, 12);
    lo = MUL(t4, t5);
    t7 = lo; t9 = SRA(t7, 12);
    t7 = t9 + t6;
    lo = MUL(t4, t2);
    st_h(a1, 0xE, t7);
    t6 = lo; t9 = SRA(t6, 12); t7 = -t9;
    lo = MUL(t8, t5);
    t6 = lo; t9 = SRA(t6, 12);
    t6 = t7 + t9;
    st_h(a1, 0xC, t6);
    return m;
}

LG_MATRIX *RotMatrixZYX(LG_SVECTOR *r, LG_MATRIX *m)
{
    int32_t t0, t1, t2, t3, t4, t5, t6, t7, t8, t9, lo;
    uint8_t *a1 = (uint8_t *)m;

    t7 = r->vx;
    t6 = 0; /* the assembly leaves t6 untouched in the positive-x path (see the y part, which sets it) */
    if (t7 >= 0) {
        t9 = TBL(t7);
        t8 = (int16_t)t9;
        t3 = t8;
        t0 = SRA(t9, 16);
    } else {
        t7 = (int32_t)(0u - (uint32_t)t7);
        t9 = TBL(t7);
        t6 = (int16_t)t9;
        t3 = -t6;
        t0 = SRA(t9, 16);
    }
    t7 = r->vy;
    if (t7 >= 0) {
        t9 = TBL(t7);
        t6 = (int16_t)t9;
        t4 = t6;
        t6 = -t4;
        t1 = SRA(t9, 16);
    } else {
        t7 = (int32_t)(0u - (uint32_t)t7);
        t9 = TBL(t7);
        t6 = (int16_t)t9;
        t4 = -t6;
        t1 = SRA(t9, 16);
    }
    lo = MUL(t3, t1);
    t7 = r->vz;
    st_h(a1, 0xC, t6);
    t8 = lo; t6 = SRA(t8, 12);
    lo = MUL(t0, t1);
    st_h(a1, 0xE, t6);
    if (t7 >= 0) {
        t7 = lo; t6 = SRA(t7, 12);
        st_h(a1, 0x10, t6);
        t9 = TBL(t7 = r->vz);
        t8 = (int16_t)t9;
        t5 = t8;
        t2 = SRA(t9, 16);
    } else {
        t8 = lo; t6 = SRA(t8, 12);
        st_h(a1, 0x10, t6);
        t7 = (int32_t)(0u - (uint32_t)t7);
        t9 = TBL(t7);
        t8 = (int16_t)t9;
        t5 = -t8;
        t2 = SRA(t9, 16);
    }
    lo = MUL(t1, t2);
    t7 = lo; t6 = SRA(t7, 12);
    st_h(a1, 0x0, t6);
    lo = MUL(t5, t1);
    t7 = lo; t6 = SRA(t7, 12);
    lo = MUL(t3, t4);
    st_h(a1, 0x6, t6);
    t7 = lo; t8 = SRA(t7, 12);
    lo = MUL(t8, t2);
    t7 = lo; t6 = SRA(t7, 12);
    lo = MUL(t5, t0);
    t7 = lo; t9 = SRA(t7, 12);
    t7 = t6 - t9;
    lo = MUL(t0, t2);
    st_h(a1, 0x2, t7);
    t6 = lo; t7 = SRA(t6, 12);
    lo = MUL(t8, t5);
    t6 = lo; t9 = SRA(t6, 12);
    t6 = t9 + t7;
    lo = MUL(t4, t0);
    st_h(a1, 0x8, t6);
    t7 = lo; t8 = SRA(t7, 12);
    lo = MUL(t8, t2);
    t7 = lo; t6 = SRA(t7, 12);
    lo = MUL(t3, t5);
    t7 = lo; t9 = SRA(t7, 12);
    t7 = t6 + t9;
    lo = MUL(t3, t2);
    st_h(a1, 0x4, t7);
    t6 = lo; t7 = SRA(t6, 12);
    lo = MUL(t8, t5);
    t6 = lo; t9 = SRA(t6, 12);
    t6 = t9 - t7;
    st_h(a1, 0xA, t6);
    return m;
}

/* ---- matrix and vector helpers ---- */

LG_MATRIX *TransMatrix(LG_MATRIX *m, LG_VECTOR *v)
{
    int32_t t0 = ld_w(v, 0), t1 = ld_w(v, 4), t2 = ld_w(v, 8);
    st_w(m, 0x14, t0);
    st_w(m, 0x18, t1);
    st_w(m, 0x1C, t2);
    return m;
}

LG_MATRIX *TransposeMatrix(LG_MATRIX *in, LG_MATRIX *out)
{
    int32_t t1, t2, t3;
    t1 = ld_w(in, 0);
    t2 = ld_w(in, 4);
    st_w(out, 4, t1);
    st_w(out, 0, t2);
    st_h(out, 0, t1);
    t3 = ld_w(in, 8);
    t1 = ld_w(in, 0xC);
    st_w(out, 0xC, t3);
    st_w(out, 8, t1);
    st_h(out, 0xC, t2);
    st_h(out, 8, t3);
    t2 = ld_h(in, 0x10);
    st_h(out, 4, t1);
    st_h(out, 0x10, t2);
    return out;
}

LG_MATRIX *ScaleMatrix(LG_MATRIX *m, LG_VECTOR *v)
{
    int32_t t0, t1, t2, t3 = ld_w(v, 0), t4 = ld_w(v, 4), t5 = ld_w(v, 8);

#define SCALE_WORD(off, ml, mh)                                                   \
    t0 = ld_w(m, off);                                                            \
    t1 = (int16_t)(t0 & 0xFFFF);                                                  \
    t1 = SRA(MUL(t1, ml), 12) & 0xFFFF;                                           \
    t2 = SRA(t0, 16);                                                             \
    t2 = (int32_t)((uint32_t)SRA(MUL(t2, mh), 12) << 16);                         \
    st_w(m, off, t1 | t2)
    SCALE_WORD(0x0, t3, t4);
    SCALE_WORD(0x4, t5, t3);
    SCALE_WORD(0x8, t4, t5);
    SCALE_WORD(0xC, t3, t4);
#undef SCALE_WORD
    t0 = ld_w(m, 0x10);
    t1 = (int16_t)(t0 & 0xFFFF);
    t1 = SRA(MUL(t1, t5), 12);
    st_w(m, 0x10, t1);
    return m;
}

/* ---- the GTE-driven matrix products ---- */

#define MVMVA(sf, mx, v, cv, lm) \
    (((uint32_t)(sf) << 19) | ((uint32_t)(mx) << 17) | ((uint32_t)(v) << 15) | ((uint32_t)(cv) << 13) | ((uint32_t)(lm) << 10) | 0x12u)

static void load_rot(const void *m)
{
    wgte_ctc2(0, ld_w(m, 0)); wgte_ctc2(1, ld_w(m, 4));
    wgte_ctc2(2, ld_w(m, 8)); wgte_ctc2(3, ld_w(m, 12));
    wgte_ctc2(4, ld_w(m, 16));
}

void SetRotMatrix(const void *m) { load_rot(m); }
void SetTransMatrix(const void *m) { wgte_SetTransMatrix(m); }
void SetGeomScreen(long h) { wgte_ctc2(26, (int32_t)h); }
void SetGeomOffset(long x, long y)
{
    wgte_ctc2(24, (int32_t)((uint32_t)x << 16));
    wgte_ctc2(25, (int32_t)((uint32_t)y << 16));
}
long ReadGeomScreen(void) { return wgte_cfc2(26); }

/* the three columns of m2 as GTE vectors; col(j) -> (VXY word, VZ word) */
static void mul_column(const LG_MATRIX *m2, int j, int32_t *t0, int32_t *t2)
{
    if (j == 0) {
        *t0 = ld_hu(m2, 0) | (ld_w(m2, 4) & (int32_t)0xFFFF0000);
        *t2 = ld_w(m2, 0xC);
    } else if (j == 1) {
        *t0 = ld_hu(m2, 2) | (int32_t)((uint32_t)ld_w(m2, 8) << 16);
        *t2 = ld_h(m2, 0xE);
    } else {
        *t0 = ld_hu(m2, 4) | (ld_w(m2, 8) & (int32_t)0xFFFF0000);
        *t2 = ld_w(m2, 0x10);
    }
}

/* shared by MulMatrix0 and CompMatrix: rotation part of m1 * m2 written to out */
static void mul_rot(const LG_MATRIX *m1, const LG_MATRIX *m2, LG_MATRIX *out)
{
    int32_t t0, t2, ir[3][3];
    int j;
    load_rot(m1);
    for (j = 0; j < 3; j++) {
        mul_column(m2, j, &t0, &t2);
        wgte_mtc2(0, t0);
        wgte_mtc2(1, t2);
        wgte_cmd(MVMVA(1, 0, 0, 3, 0));
        ir[0][j] = wgte_mfc2(9);
        ir[1][j] = wgte_mfc2(10);
        ir[2][j] = wgte_mfc2(11);
    }
    st_w(out, 0x0, (int32_t)(((uint32_t)ir[0][1] << 16) | ((uint32_t)ir[0][0] & 0xFFFF)));
    st_w(out, 0xC, (int32_t)(((uint32_t)ir[2][1] << 16) | ((uint32_t)ir[2][0] & 0xFFFF)));
    st_w(out, 0x4, (int32_t)(((uint32_t)ir[1][0] << 16) | ((uint32_t)ir[0][2] & 0xFFFF)));
    st_w(out, 0x8, (int32_t)(((uint32_t)ir[1][2] << 16) | ((uint32_t)ir[1][1] & 0xFFFF)));
    st_w(out, 0x10, ir[2][2]); /* swc2 IR3: a full word, so the pad half takes the sign */
}

LG_MATRIX *MulMatrix0(LG_MATRIX *m1, LG_MATRIX *m2, LG_MATRIX *out)
{
    mul_rot(m1, m2, out);
    return out;
}

LG_MATRIX *CompMatrix(LG_MATRIX *m1, LG_MATRIX *m2, LG_MATRIX *out)
{
    int32_t t0, t1, t2, t3, t4, t5;
    /* m2's translation is read through 16-bit halves (lhu / lw<<16 / low half of lw) */
    t0 = ld_hu(m2, 0x14) | (int32_t)((uint32_t)ld_w(m2, 0x18) << 16);
    t2 = ld_w(m2, 0x1C);
    t3 = ld_w(m1, 0x14);
    t4 = ld_w(m1, 0x18);
    t5 = ld_w(m1, 0x1C);
    mul_rot(m1, m2, out);
    /* RT is still m1 */
    wgte_mtc2(0, t0);
    wgte_mtc2(1, t2);
    wgte_cmd(MVMVA(1, 0, 0, 3, 0));
    t0 = wgte_mfc2(25);
    t1 = wgte_mfc2(26);
    t2 = wgte_mfc2(27);
    st_w(out, 0x14, (int32_t)((uint32_t)t0 + (uint32_t)t3));
    st_w(out, 0x18, (int32_t)((uint32_t)t1 + (uint32_t)t4));
    st_w(out, 0x1C, (int32_t)((uint32_t)t2 + (uint32_t)t5));
    return out;
}

LG_VECTOR *ApplyMatrixLV(LG_MATRIX *m, LG_VECTOR *v, LG_VECTOR *out)
{
    int32_t t[3], hi[3], lo[3], i, x;
    load_rot(m);
    for (i = 0; i < 3; i++) {
        x = ld_w(v, i * 4);
        if (x >= 0) {
            hi[i] = SRA(x, 15);
            lo[i] = x & 0x7FFF;
        } else {
            x = (int32_t)(0u - (uint32_t)x);
            hi[i] = (int32_t)(0u - (uint32_t)SRA(x, 15));
            lo[i] = (int32_t)(0u - (uint32_t)(x & 0x7FFF));
        }
    }
    wgte_mtc2(9, hi[0]); wgte_mtc2(10, hi[1]); wgte_mtc2(11, hi[2]);
    wgte_cmd(MVMVA(0, 0, 3, 3, 0));
    t[0] = wgte_mfc2(25); t[1] = wgte_mfc2(26); t[2] = wgte_mfc2(27);
    wgte_mtc2(9, lo[0]); wgte_mtc2(10, lo[1]); wgte_mtc2(11, lo[2]);
    wgte_cmd(MVMVA(1, 0, 3, 3, 0));
    for (i = 0; i < 3; i++) {
        int32_t h8 = (int32_t)((uint32_t)t[i] << 3); /* sign handled by two's complement */
        st_w(out, i * 4, (int32_t)((uint32_t)wgte_mfc2(25 + i) + (uint32_t)h8));
    }
    return out;
}

LG_SVECTOR *ApplyMatrixSV(LG_MATRIX *m, LG_SVECTOR *v, LG_SVECTOR *out)
{
    load_rot(m);
    wgte_ldv0(v);
    wgte_cmd(MVMVA(1, 0, 0, 3, 0));
    st_h(out, 0, wgte_mfc2(9));
    st_h(out, 2, wgte_mfc2(10));
    st_h(out, 4, wgte_mfc2(11));
    return out;
}

/* ---- the matrix stack (PushMatrix / PopMatrix: RT and TR, 20 levels) ---- */

static int32_t wgte_msp;              /* byte offset, 0..0x280 */
static int32_t wgte_mstack[0x280 / 4];

void PushMatrix(void)
{
    int i;
    if (wgte_msp >= 0x280)
        return; /* the library prints "stack full" and returns */
    for (i = 0; i < 8; i++)
        wgte_mstack[wgte_msp / 4 + i] = wgte_cfc2(i);
    wgte_msp += 0x20;
}

void PopMatrix(void)
{
    int i;
    if (wgte_msp <= 0)
        return; /* the library prints "stack empty" and returns */
    wgte_msp -= 0x20;
    for (i = 0; i < 8; i++)
        wgte_ctc2(i, wgte_mstack[wgte_msp / 4 + i]);
}

/* ---- perspective transformations ---- */

long RotTransPers(LG_SVECTOR *v0, int32_t *sxy, int32_t *p, int32_t *flag)
{
    int32_t fl;
    wgte_ldv0(v0);
    wgte_cmd(0x0180001);
    *sxy = wgte_mfc2(14);
    *p = wgte_mfc2(8);
    fl = wgte_cfc2(31);
    *flag = fl;
    return SRA(wgte_mfc2(19), 2);
}

long RotTransPers3(LG_SVECTOR *v0, LG_SVECTOR *v1, LG_SVECTOR *v2, int32_t *sxy0, int32_t *sxy1, int32_t *sxy2,
                   int32_t *p, int32_t *flag)
{
    wgte_ldv3(v0, v1, v2);
    wgte_cmd(0x0280030);
    *sxy0 = wgte_mfc2(12);
    *sxy1 = wgte_mfc2(13);
    *sxy2 = wgte_mfc2(14);
    *p = wgte_mfc2(8);
    *flag = wgte_cfc2(31);
    return SRA(wgte_mfc2(19), 2);
}

long RotTransPers4(LG_SVECTOR *v0, LG_SVECTOR *v1, LG_SVECTOR *v2, LG_SVECTOR *v3, int32_t *sxy0, int32_t *sxy1,
                   int32_t *sxy2, int32_t *sxy3, int32_t *p, int32_t *flag)
{
    int32_t f1, f2, z;
    wgte_ldv3(v0, v1, v2);
    wgte_cmd(0x0280030);
    *sxy0 = wgte_mfc2(12);
    *sxy1 = wgte_mfc2(13);
    *sxy2 = wgte_mfc2(14);
    f1 = wgte_cfc2(31);
    wgte_ldv0(v3);
    wgte_cmd(0x0180001);
    *sxy3 = wgte_mfc2(14);
    *p = wgte_mfc2(8);
    f2 = wgte_cfc2(31);
    z = SRA(wgte_mfc2(19), 2);
    *flag = f2 | f1;
    return z;
}

long RotNclip3(LG_SVECTOR *v0, LG_SVECTOR *v1, LG_SVECTOR *v2, int32_t *sxy0, int32_t *sxy1, int32_t *sxy2, int32_t *p,
               int32_t *otz, int32_t *flag)
{
    int32_t v;
    wgte_ldv3(v0, v1, v2);
    wgte_cmd(0x0280030);
    v = wgte_cfc2(31);
    wgte_cmd(0x1400006); /* nclip */
    *flag = v;
    v = wgte_mfc2(24);
    if (v > 0) {
        *sxy0 = wgte_mfc2(12);
        *sxy1 = wgte_mfc2(13);
        *sxy2 = wgte_mfc2(14);
        *p = wgte_mfc2(8);
        *otz = SRA(wgte_mfc2(19), 2);
    }
    return v;
}

/* Like the original: when the face is front-facing the value returned is the final flag word, not MAC0. */
long RotNclip4(LG_SVECTOR *v0, LG_SVECTOR *v1, LG_SVECTOR *v2, LG_SVECTOR *v3, int32_t *sxy0, int32_t *sxy1,
               int32_t *sxy2, int32_t *sxy3, int32_t *p, int32_t *otz, int32_t *flag)
{
    int32_t f1, v, z;
    wgte_ldv3(v0, v1, v2);
    wgte_cmd(0x0280030);
    f1 = wgte_cfc2(31);
    wgte_cmd(0x1400006);
    *flag = f1;
    v = wgte_mfc2(24);
    if (v > 0) {
        *sxy0 = wgte_mfc2(12);
        *sxy1 = wgte_mfc2(13);
        *sxy2 = wgte_mfc2(14);
        wgte_ldv0(v3);
        wgte_cmd(0x0180001);
        *sxy3 = wgte_mfc2(14);
        z = wgte_mfc2(19);
        *p = wgte_mfc2(8);
        v = wgte_cfc2(31);
        *otz = SRA(z, 2);
        v |= f1;
        *flag = v;
    }
    return v;
}

/* ---- libgs: coordinate systems and projection ---- */

/* GsIDMATRIX / GsIDMATRIX2 are filled in by the library at start-up; the identity is assumed here. */
static const int32_t gs_idmatrix[8] = {0x00001000, 0, 0x00001000, 0, 0x00001000, 0, 0, 0};

typedef struct LG_COORD2 {
    uint32_t flg;
    LG_MATRIX coord;
    LG_MATRIX workm;
    void *param;
    struct LG_COORD2 *super;
    struct LG_COORD2 *sub;
} LG_COORD2;

void GsInitCoordinate2(LG_COORD2 *super, LG_COORD2 *base)
{
    int i;
    for (i = 0; i < 8; i++)
        st_w(base, 4 + i * 4, gs_idmatrix[i]);
    base->super = super;
    base->flg = 0;
    if ((uintptr_t)super >= 2)
        super->sub = base;
}

void GsSetLsMatrix(LG_MATRIX *m)
{
    SetRotMatrix(m);
    SetTransMatrix(m);
}

void GsSetProjection(long h) { SetGeomScreen(h); }

void GsMulCoord0(LG_MATRIX *m1, LG_MATRIX *m2, LG_MATRIX *m3)
{
    ApplyMatrixLV(m1, (LG_VECTOR *)&m2->t[0], (LG_VECTOR *)&m3->t[0]);
    MulMatrix0(m1, m2, m3);
    m3->t[0] = (int32_t)((uint32_t)m3->t[0] + (uint32_t)m1->t[0]);
    m3->t[1] = (int32_t)((uint32_t)m3->t[1] + (uint32_t)m1->t[1]);
    m3->t[2] = (int32_t)((uint32_t)m3->t[2] + (uint32_t)m1->t[2]);
}

/* ------------------------------------------------------------------------------------------ */
/* libgs: view matrix (GsSetRefView2) and coordinate chains (GsGetLw, GsGetLws)                */
/* ------------------------------------------------------------------------------------------ */

/* Pointers inside the structures are 32-bit PlayStation addresses; in wasm32 they are the pointers. The oracle
   test redefines LG_PTR/LG_ADDR (and the library data) to run on a flat RAM image. */
#ifndef LG_PTR
#define LG_PTR(v) ((void *)(uintptr_t)(uint32_t)(v))
#define LG_ADDR(p) ((uint32_t)(uintptr_t)(p))
/* Library data the game code refers to by name (addresses in the US executable: 0x80136F84, 0x80136FA4,
   0x80136F24, 0x80136E08). PSDCNT is the frame counter GsSwapDispBuff increments (never 0). */
LG_MATRIX GsWSMATRIX, GsWSMATRIX_ORG, GsLIGHTWSMATRIX;
uint32_t PSDCNT;
#define LG_WS (&GsWSMATRIX)
#define LG_WS_ORG (&GsWSMATRIX_ORG)
#endif

/* GsGetLw/GsGetLws coordinate node: flg 0x00, coord 0x04, workm 0x24, param 0x44, super 0x48, sub 0x4C */
static void lg_copy32(void *dst, const void *src)
{
    uint32_t w[8];
    memcpy(w, src, 32);
    memcpy(dst, w, 32);
}

void MulMatrix(LG_MATRIX *m1, LG_MATRIX *m2) { mul_rot(m1, m2, m1); }
void MulMatrix2(LG_MATRIX *m1, LG_MATRIX *m2) { mul_rot(m1, m2, m2); }

/* the GTE's leading-zero counter, as mtc2 LZCS / mfc2 LZCR */
static int lg_lzcr(int32_t v)
{
    uint32_t u = (uint32_t)(v < 0 ? ~v : v);
    int n = 0;
    while (n < 32 && !(u & (0x80000000u >> n)))
        n++;
    return n;
}

int32_t SquareRoot0(int32_t a)
{
    int lz = lg_lzcr(a), t1, t2, t3, t4;
    if (lz == 32)
        return 0;
    t2 = lz & ~1;
    t1 = (0x1F - t2) >> 1;
    t3 = t2 - 0x18;
    t4 = t3 >= 0 ? (int32_t)((uint32_t)a << t3) : (a >> (0x18 - t2));
    t4 = (int32_t)((uint32_t)t4 - 0x40u);
    return (int32_t)(((uint32_t)(int32_t)SQRT[t4] << t1) >> 12);
}

static void lg_mulcoord2(LG_MATRIX *m1, LG_MATRIX *m2)
{
    int32_t tmp[4];
    ApplyMatrixLV(m1, (LG_VECTOR *)((uint8_t *)m2 + 0x14), (LG_VECTOR *)tmp);
    MulMatrix2(m1, m2);
    st_w(m2, 0x14, (int32_t)((uint32_t)tmp[0] + (uint32_t)m1->t[0]));
    st_w(m2, 0x18, (int32_t)((uint32_t)tmp[1] + (uint32_t)m1->t[1]));
    st_w(m2, 0x1C, (int32_t)((uint32_t)tmp[2] + (uint32_t)m1->t[2]));
}
void GsMulCoord2(LG_MATRIX *m1, LG_MATRIX *m2) { lg_mulcoord2(m1, m2); }

void GsMulCoord3(LG_MATRIX *m1, LG_MATRIX *m2)
{
    int32_t tmp[4];
    ApplyMatrixLV(m1, (LG_VECTOR *)((uint8_t *)m2 + 0x14), (LG_VECTOR *)tmp);
    MulMatrix(m1, m2);
    m1->t[0] = (int32_t)((uint32_t)tmp[0] + (uint32_t)m1->t[0]);
    m1->t[1] = (int32_t)((uint32_t)tmp[1] + (uint32_t)m1->t[1]);
    m1->t[2] = (int32_t)((uint32_t)tmp[2] + (uint32_t)m1->t[2]);
}

/* Walk up from node to the nearest ancestor whose cache is valid (flg == PSDCNT) or to the root; the cache
   is "dirty" while flg == 0, "refreshed this frame" while flg == PSDCNT. Then multiply down again. */
static void lg_get_lw(uint8_t *node, LG_MATRIX *out)
{
    uint8_t *stk[128];
    int s1 = 0, a1 = 100;
    for (;;) {
        uint32_t flg = (uint32_t)ld_w(node, 0), super = (uint32_t)ld_w(node, 0x48);
        stk[s1] = node;
        if (super != 0) {
            if (flg == PSDCNT) {
                lg_copy32(out, node + 0x24);
                break;
            }
            if (flg == 0)
                a1 = s1;
            node = (uint8_t *)LG_PTR(super);
            s1++;
            continue;
        }
        if (flg == PSDCNT || flg == 0) {
            lg_copy32(node + 0x24, node + 0x04);
            lg_copy32(out, node + 0x24);
            st_w(node, 0, (int32_t)PSDCNT);
        } else if (a1 == 100) {
            lg_copy32(out, stk[0] + 0x24);
            s1 = 0;
        } else {
            s1 = a1 + 1;
            lg_copy32(out, stk[s1] + 0x24);
        }
        break;
    }
    while (s1 > 0) {
        uint8_t *child = stk[s1 - 1];
        GsMulCoord3(out, (LG_MATRIX *)(child + 4));
        s1--;
        lg_copy32(child + 0x24, out);
        st_w(child, 0, (int32_t)PSDCNT);
    }
}

void GsGetLw(LG_COORD2 *coord, LG_MATRIX *out) { lg_get_lw((uint8_t *)coord, out); }

void GsGetLws(LG_COORD2 *coord, LG_MATRIX *lw, LG_MATRIX *ls)
{
    lg_get_lw((uint8_t *)coord, lw);
    lg_copy32(ls, lw);
    lg_mulcoord2(LG_WS, ls);
}

/* rotation about z by an angle given in the view's units (a1 / 360 of the 4096 circle table), as gte_rotate_z_matrix */
static void lg_rotate_z_matrix(LG_MATRIX *m, int32_t ang)
{
    int32_t hi = (int32_t)(((int64_t)ang * (int64_t)(int32_t)0xB60B60B7u) >> 32);
    int32_t a = (int32_t)(((uint32_t)hi + (uint32_t)ang)) >> 8;
    int32_t c, s;
    LG_MATRIX r;
    a -= ang >> 31;
    c = rcos(a);
    s = rsin(a);
    if (ang == 0)
        return;
    memset(&r, 0, sizeof(r));
    st_h(&r, 0x00, c); st_h(&r, 0x02, -s); st_h(&r, 0x04, 0);
    st_h(&r, 0x06, s); st_h(&r, 0x08, c);  st_h(&r, 0x0A, 0);
    st_h(&r, 0x0C, 0); st_h(&r, 0x0E, 0);  st_h(&r, 0x10, 0x1000);
    MulMatrix(m, &r);
}

/* identity matrix with one rotation set from (sin = a1, cos = a2), axis 'x', 'y' or 'z' (and capitals) */
static void lg_make_matrix(LG_MATRIX *m, int32_t a1, int32_t a2, int axis)
{
    int i;
    for (i = 0; i < 8; i++)
        st_w(m, i * 4, gs_idmatrix[i]);
    switch ((int8_t)(axis - 0x58)) {
    case 0x00: case 0x20: st_h(m, 8, a2); st_h(m, 0x10, a2); st_h(m, 0xA, -a1); st_h(m, 0xE, a1); break;
    case 0x01: case 0x21: st_h(m, 0, a2); st_h(m, 0x10, a2); st_h(m, 4, a1); st_h(m, 0xC, -a1); break;
    case 0x02: case 0x22: st_h(m, 0, a2); st_h(m, 8, a2); st_h(m, 2, -a1); st_h(m, 6, a1); break;
    default: break;
    }
}

static int32_t lg_idiv(int32_t a, int32_t b) { return (int32_t)((uint32_t)a << 12) / b; }
static uint32_t lg_sq(int32_t a) { return (uint32_t)a * (uint32_t)a; }

long GsSetRefView2(LG_COORD2 *view_)
{
    uint8_t *view = (uint8_t *)view_;
    int32_t p[6];
    LG_MATRIX tmp, tmp2, *ws = LG_WS;
    int32_t v[4], s0, s1, s2, mx, len, i;
    lg_copy32(ws, gs_idmatrix);
    lg_rotate_z_matrix(ws, -ld_w(view, 0x18));
    /* scale_view_param: bring the six values below 16 bits */
    mx = 0;
    for (i = 0; i < 6; i++) {
        int32_t a = ld_w(view, i * 4);
        if (a < 0)
            a = (int32_t)(0u - (uint32_t)a);
        if (mx < a)
            mx = a;
    }
    for (len = 0; mx > 0; len++)
        mx >>= 1;
    for (i = 0; i < 6; i++)
        p[i] = len >= 0x10 ? ld_w(view, i * 4) >> (len - 0xF) : ld_w(view, i * 4);
    s2 = SquareRoot0((int32_t)(lg_sq(p[3] - p[0]) + lg_sq(p[4] - p[1]) + lg_sq(p[5] - p[2])));
    if (s2 == 0)
        return 1;
    s0 = -lg_idiv(p[1] - p[4], s2);
    s1 = SquareRoot0((int32_t)(lg_sq(p[3] - p[0]) + lg_sq(p[5] - p[2])));
    lg_make_matrix(&tmp, (int16_t)s0, (int16_t)lg_idiv(s1, s2), 0x78);
    MulMatrix(ws, &tmp);
    if (s1 != 0) {
        int32_t a1 = lg_idiv(p[3] - p[0], s1), a2 = lg_idiv(p[5] - p[2], s1);
        lg_make_matrix(&tmp, (int16_t)-a1, (int16_t)a2, 0x79);
        MulMatrix(ws, &tmp);
    }
    v[0] = -ld_w(view, 0); v[1] = -ld_w(view, 4); v[2] = -ld_w(view, 8);
    ApplyMatrixLV(ws, (LG_VECTOR *)v, (LG_VECTOR *)((uint8_t *)ws + 0x14));
    if (ld_w(view, 0x1C) != 0) {
        GsGetLw((LG_COORD2 *)LG_PTR(ld_w(view, 0x1C)), &tmp);
        TransposeMatrix(&tmp, &tmp2);
        ApplyMatrixLV(&tmp2, (LG_VECTOR *)((uint8_t *)&tmp + 0x14), (LG_VECTOR *)v);
        st_w(&tmp2, 0x14, -v[0]); st_w(&tmp2, 0x18, -v[1]); st_w(&tmp2, 0x1C, -v[2]);
        lg_mulcoord2(ws, &tmp2);
        lg_copy32(ws, &tmp2);
    }
    lg_copy32(LG_WS_ORG, ws);
    return 0;
}
