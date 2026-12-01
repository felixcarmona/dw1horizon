/*
 * Oracle test: runs the ORIGINAL libgte/libgs MIPS machine code (the words extracted into
 * gen/libgte_asm_image.h) in a small R3000 interpreter whose COP2 instructions call the GTE model of
 * libgte_c.c, and compares every result with the C port on random inputs.
 *
 * What this proves: the C port of each function does the same integer arithmetic, rounding, field
 * order and memory writes as the assembly, given the same GTE behaviour.
 * What it cannot prove: that the GTE model itself matches the real chip (both sides use it).
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>

/* flat RAM image for the C side of the libgs tests (view/coordinate code reads 32-bit PSX addresses) */
#define LG_TEST_RAM 1
static uint8_t cram[0x200000];
#define LG_PTR(v) ((void *)(cram + ((uint32_t)(v) & 0x1FFFFFu)))
#define LG_ADDR(p) ((uint32_t)(0x80000000u + (uint32_t)((uint8_t *)(p) - cram)))
#define LG_WS ((LG_MATRIX *)(cram + 0x136F84))
#define LG_WS_ORG ((LG_MATRIX *)(cram + 0x136FA4))
#define PSDCNT (*(uint32_t *)(cram + 0x136E08))
#include "libgte_c.c"
#include "gen/libgte_asm_image.h"

/* ---------------- minimal R3000 ---------------- */

#define RAM_SIZE 0x200000u
static uint8_t ram[RAM_SIZE];
#define RA_MAGIC 0xFFFF0000u

static uint32_t sym(const char *name)
{
    size_t i;
    for (i = 0; i < sizeof(ASM_SYMS) / sizeof(ASM_SYMS[0]); i++)
        if (!strcmp(ASM_SYMS[i].name, name))
            return ASM_SYMS[i].addr;
    fprintf(stderr, "no symbol %s\n", name);
    exit(2);
}

static uint8_t *at(uint32_t a, unsigned n)
{
    if ((a >> 29) != 4 || (a & (RAM_SIZE - 1)) + n > RAM_SIZE) {
        fprintf(stderr, "bad address %08x\n", a);
        exit(3);
    }
    return &ram[a & (RAM_SIZE - 1)];
}
static uint32_t rd32(uint32_t a) { uint32_t v; memcpy(&v, at(a, 4), 4); return v; }
static void wr32(uint32_t a, uint32_t v) { memcpy(at(a, 4), &v, 4); }

static uint32_t r[32], hi, lo;
static unsigned long insn_count;

static void load_image(void)
{
    size_t i;
    memset(ram, 0, sizeof(ram));
    for (i = 0; i < sizeof(ASM_IMAGE) / sizeof(ASM_IMAGE[0]); i++) {
        const AsmWord *w = &ASM_IMAGE[i];
        uint32_t v = w->value;
        memcpy(at(w->addr, w->width), &v, w->width);
    }
    {
        /* GsIDMATRIX (US build address read from the instructions of GsInitCoordinate2): identity */
        uint32_t a = 0x80136F64u;
        int k;
        for (k = 0; k < 8; k++)
            wr32(a + 4 * k, (uint32_t)gs_idmatrix[k]);
        a = 0x80136FC4u; /* GsIDMATRIX2: a copy of it made by the library start-up */
        for (k = 0; k < 8; k++)
            wr32(a + 4 * k, (uint32_t)gs_idmatrix[k]);
    }
}

static void run(uint32_t entry)
{
    uint32_t pc = entry, npc = entry + 4, nn;
    r[31] = RA_MAGIC;
    while (pc != RA_MAGIC) {
        uint32_t in = rd32(pc), op = in >> 26, rs = (in >> 21) & 31, rt = (in >> 16) & 31, rdd = (in >> 11) & 31,
                 sh = (in >> 6) & 31, fn = in & 63;
        int32_t imm = (int16_t)in;
        uint32_t uimm = in & 0xFFFF;
        nn = npc + 4;
        insn_count++;
#define BR(cond) do { if (cond) nn = npc + ((uint32_t)imm << 2); } while (0)
        switch (op) {
        case 0:
            switch (fn) {
            case 0: r[rdd] = r[rt] << sh; break;
            case 2: r[rdd] = r[rt] >> sh; break;
            case 3: r[rdd] = (uint32_t)((int32_t)r[rt] >> sh); break;
            case 4: r[rdd] = r[rt] << (r[rs] & 31); break;
            case 6: r[rdd] = r[rt] >> (r[rs] & 31); break;
            case 7: r[rdd] = (uint32_t)((int32_t)r[rt] >> (r[rs] & 31)); break;
            case 8: nn = r[rs]; break;
            case 9: { uint32_t t = r[rs]; r[rdd] = npc + 4; nn = t; break; }
            case 0x10: r[rdd] = hi; break;
            case 0x12: r[rdd] = lo; break;
            case 0x18: { int64_t p = (int64_t)(int32_t)r[rs] * (int32_t)r[rt]; lo = (uint32_t)p; hi = (uint32_t)(p >> 32); break; }
            case 0x19: { uint64_t p = (uint64_t)r[rs] * r[rt]; lo = (uint32_t)p; hi = (uint32_t)(p >> 32); break; }
            case 0x1A:
                if (r[rt] == 0) { fprintf(stderr, "div by zero (break 7) at %08x\n", pc); exit(4); }
                if ((int32_t)r[rs] == INT32_MIN && (int32_t)r[rt] == -1) { lo = r[rs]; hi = 0; }
                else { lo = (uint32_t)((int32_t)r[rs] / (int32_t)r[rt]); hi = (uint32_t)((int32_t)r[rs] % (int32_t)r[rt]); }
                break;
            case 0x1B: if (r[rt] == 0) exit(4); lo = r[rs] / r[rt]; hi = r[rs] % r[rt]; break;
            case 0x20: case 0x21: r[rdd] = r[rs] + r[rt]; break;
            case 0x22: case 0x23: r[rdd] = r[rs] - r[rt]; break;
            case 0x24: r[rdd] = r[rs] & r[rt]; break;
            case 0x25: r[rdd] = r[rs] | r[rt]; break;
            case 0x26: r[rdd] = r[rs] ^ r[rt]; break;
            case 0x27: r[rdd] = ~(r[rs] | r[rt]); break;
            case 0x2A: r[rdd] = (int32_t)r[rs] < (int32_t)r[rt]; break;
            case 0x2B: r[rdd] = r[rs] < r[rt]; break;
            default: fprintf(stderr, "special %02x at %08x\n", fn, pc); exit(5);
            }
            break;
        case 1:
            if (rt == 0) BR((int32_t)r[rs] < 0);
            else if (rt == 1) BR((int32_t)r[rs] >= 0);
            else { fprintf(stderr, "regimm %d at %08x\n", rt, pc); exit(5); }
            break;
        case 2: nn = (npc & 0xF0000000u) | ((in & 0x3FFFFFFu) << 2); break;
        case 3: r[31] = npc + 4; nn = (npc & 0xF0000000u) | ((in & 0x3FFFFFFu) << 2); break;
        case 4: BR(r[rs] == r[rt]); break;
        case 5: BR(r[rs] != r[rt]); break;
        case 6: BR((int32_t)r[rs] <= 0); break;
        case 7: BR((int32_t)r[rs] > 0); break;
        case 8: case 9: r[rt] = r[rs] + (uint32_t)imm; break;
        case 10: r[rt] = (int32_t)r[rs] < imm; break;
        case 11: r[rt] = r[rs] < (uint32_t)imm; break;
        case 12: r[rt] = r[rs] & uimm; break;
        case 13: r[rt] = r[rs] | uimm; break;
        case 14: r[rt] = r[rs] ^ uimm; break;
        case 15: r[rt] = uimm << 16; break;
        case 0x12:
            if (in & (1u << 25)) {
                wgte_cmd(in & 0x1FFFFFFu);
            } else {
                switch (rs) {
                case 0: r[rt] = (uint32_t)wgte_mfc2((int)rdd); break;
                case 2: r[rt] = (uint32_t)wgte_cfc2((int)rdd); break;
                case 4: wgte_mtc2((int)rdd, (int32_t)r[rt]); break;
                case 6: wgte_ctc2((int)rdd, (int32_t)r[rt]); break;
                default: fprintf(stderr, "cop2 rs %d at %08x\n", rs, pc); exit(5);
                }
            }
            break;
        case 0x20: r[rt] = (uint32_t)(int8_t)*at(r[rs] + (uint32_t)imm, 1); break;
        case 0x21: { int16_t v; memcpy(&v, at(r[rs] + (uint32_t)imm, 2), 2); r[rt] = (uint32_t)(int32_t)v; break; }
        case 0x23: r[rt] = rd32(r[rs] + (uint32_t)imm); break;
        case 0x24: r[rt] = *at(r[rs] + (uint32_t)imm, 1); break;
        case 0x25: { uint16_t v; memcpy(&v, at(r[rs] + (uint32_t)imm, 2), 2); r[rt] = v; break; }
        case 0x28: *at(r[rs] + (uint32_t)imm, 1) = (uint8_t)r[rt]; break;
        case 0x29: { uint16_t v = (uint16_t)r[rt]; memcpy(at(r[rs] + (uint32_t)imm, 2), &v, 2); break; }
        case 0x2B: wr32(r[rs] + (uint32_t)imm, r[rt]); break;
        case 0x32: wgte_mtc2((int)rt, (int32_t)rd32(r[rs] + (uint32_t)imm)); break;
        case 0x3A: wr32(r[rs] + (uint32_t)imm, (uint32_t)wgte_mfc2((int)rt)); break;
        default: fprintf(stderr, "opcode %02x at %08x\n", op, pc); exit(5);
        }
        r[0] = 0;
        pc = npc;
        npc = nn;
    }
}

/* call a function: up to 4 register args + stack args at sp+16.. */
static uint32_t asm_call(const char *name, uint32_t a0, uint32_t a1, uint32_t a2, uint32_t a3, const uint32_t *st, int nst)
{
    int i;
    memset(r, 0, sizeof(r));
    r[29] = 0x801F0000u;
    r[4] = a0; r[5] = a1; r[6] = a2; r[7] = a3;
    for (i = 0; i < nst; i++)
        wr32(r[29] + 16 + 4 * (uint32_t)i, st[i]);
    run(sym(name));
    return r[2];
}

/* ---------------- test plumbing ---------------- */

static uint64_t rng_s = 0x9E3779B97F4A7C15ull;
static uint32_t rnd(void)
{
    rng_s ^= rng_s << 13; rng_s ^= rng_s >> 7; rng_s ^= rng_s << 17;
    return (uint32_t)(rng_s >> 16);
}
static int32_t rrange(int32_t lo_, int32_t hi_) { return lo_ + (int32_t)(rnd() % (uint32_t)(hi_ - lo_ + 1)); }

static int16_t rangle(void)
{
    static const int16_t special[] = {0, 1, -1, 0x400, -0x400, 0x800, -0x800, 0xC00, -0xC00, 0x1000, -0x1000, 4095, -4095,
                                      32767, -32768, 0x7000, -0x7000, 0x401, 0x801, 0xC01, 0xFFF, 0x1001};
    switch (rnd() % 4) {
    case 0: return special[rnd() % (sizeof(special) / sizeof(special[0]))];
    case 1: return (int16_t)rrange(-4096, 4096);
    default: return (int16_t)rnd();
    }
}

static int32_t g_snap[64];
static void gte_snap(void) { memcpy(g_snap, wgte_reg, sizeof(g_snap)); }
static void gte_restore(void) { memcpy(wgte_reg, g_snap, sizeof(g_snap)); }

static int fails, checks;
#define SIM_BUF 0x80180000u /* the simulated copy of the argument buffer */
#define BUFSZ 0x400

static void random_gte_setup(void)
{
    int i;
    LG_SVECTOR ang;
    LG_MATRIX m;
    wgte_reset();
    for (i = 0; i < 64; i++)
        if (i >= 32 && i != 63)
            ; /* control regs set below */
    ang.vx = rangle(); ang.vy = rangle(); ang.vz = rangle(); ang.pad = 0;
    memset(&m, 0, sizeof(m));
    RotMatrix(&ang, &m);
    wgte_SetRotMatrix(&m);
    wgte_ctc2(5, rrange(-3000, 3000)); wgte_ctc2(6, rrange(-3000, 3000)); wgte_ctc2(7, rrange(0, 6000));
    if (rnd() % 8 == 0) { wgte_ctc2(5, (int32_t)rnd()); wgte_ctc2(7, (int32_t)rnd()); }
    wgte_ctc2(24, (int32_t)((uint32_t)rrange(-320, 320) << 16)); wgte_ctc2(25, (int32_t)((uint32_t)rrange(-240, 240) << 16));
    wgte_ctc2(26, rrange(0, 1200)); /* H */
    wgte_ctc2(27, rrange(-2000, 2000)); wgte_ctc2(28, rrange(-0x1000000, 0x1000000));
    wgte_ctc2(29, rrange(0, 0x1000)); wgte_ctc2(30, rrange(0, 0x1000));
    for (i = 0; i < 8; i++)
        if (rnd() % 3 == 0)
            wgte_mtc2(i, (int32_t)rnd());
}

static void fill_buf(uint8_t *b)
{
    int i;
    for (i = 0; i < BUFSZ; i++)
        b[i] = (uint8_t)rnd();
}
static void put_matrix(uint8_t *b, int off, int kind)
{
    int i;
    int16_t *p = (int16_t *)(b + off);
    for (i = 0; i < 9; i++)
        p[i] = kind == 0 ? (int16_t)rrange(-4096, 4096) : (kind == 1 ? (int16_t)rnd() : (int16_t)rrange(-300, 300));
    p[9] = (int16_t)rnd(); /* pad */
    {
        int32_t *t = (int32_t *)(b + off + 0x14);
        t[0] = rrange(-20000, 20000); t[1] = rrange(-20000, 20000); t[2] = rrange(-20000, 20000);
        if (kind == 1) { t[0] = (int32_t)rnd(); t[1] = (int32_t)rnd(); t[2] = (int32_t)rnd(); }
    }
}
static void put_svec(uint8_t *b, int off, int kind)
{
    int16_t *p = (int16_t *)(b + off);
    p[0] = kind == 1 ? (int16_t)rnd() : (int16_t)rrange(-3000, 3000);
    p[1] = kind == 1 ? (int16_t)rnd() : (int16_t)rrange(-3000, 3000);
    p[2] = kind == 1 ? (int16_t)rnd() : (int16_t)rrange(100, 6000);
    p[3] = (int16_t)rnd();
}
static void put_vec(uint8_t *b, int off, int kind)
{
    int32_t *p = (int32_t *)(b + off);
    int i;
    for (i = 0; i < 3; i++)
        p[i] = kind == 0 ? rrange(-40000, 40000) : (kind == 1 ? (int32_t)rnd() : rrange(-100, 100));
    p[3] = (int32_t)rnd();
}

static void compare(const char *what, int iter, const uint8_t *asm_buf, const uint8_t *c_buf, uint32_t asm_ret, uint32_t c_ret,
                    int cmp_ret, const int32_t *gte_after_asm, int cmp_gte)
{
    int bad = 0, i;
    checks++;
    if (memcmp(asm_buf, c_buf, BUFSZ)) {
        for (i = 0; i < BUFSZ; i++)
            if (asm_buf[i] != c_buf[i]) {
                if (!bad)
                    printf("  %s #%d: memory differs first at +0x%x asm=%02x c=%02x\n", what, iter, i, asm_buf[i], c_buf[i]);
                bad++;
            }
    }
    if (cmp_ret && asm_ret != c_ret) {
        printf("  %s #%d: return asm=%08x c=%08x\n", what, iter, asm_ret, c_ret);
        bad++;
    }
    if (cmp_gte) {
        for (i = 0; i < 64; i++)
            if (gte_after_asm[i] != wgte_reg[i]) {
                printf("  %s #%d: GTE reg %d asm=%08x c=%08x\n", what, iter, i, (uint32_t)gte_after_asm[i], (uint32_t)wgte_reg[i]);
                bad++;
                break;
            }
    }
    if (bad)
        fails++;
}

/* A test case: set up inputs in buf; call the C port with pointers into cbuf; call the asm with the
   matching simulated addresses. "calls" are generated per function below. */
#define NITER 20000

typedef struct {
    const char *name;
    int cmp_ret, cmp_gte, gte_setup;
    /* returns C return value; operates on cbuf */
    uint32_t (*run_c)(uint8_t *cbuf);
    /* returns the asm return value: sets up args and calls */
    uint32_t (*run_asm)(void);
    void (*fill)(uint8_t *buf);
} Case;

static uint8_t *S(int off) { return (uint8_t *)0 + off; } /* unused helper placeholder */

/* ---- individual cases ---- */
#define B SIM_BUF
#define SIMP(off) (B + (off))

/* RotMatrix family: svector at 0, matrix out at 0x40 */
static void fill_rot(uint8_t *b) { fill_buf(b); { int16_t *p = (int16_t *)b; p[0] = rangle(); p[1] = rangle(); p[2] = rangle(); } }
static uint32_t c_RotMatrix(uint8_t *c) { return (uint32_t)(uintptr_t)RotMatrix((LG_SVECTOR *)c, (LG_MATRIX *)(c + 0x40)) != 0; }
static uint32_t a_RotMatrix(void) { return asm_call("RotMatrix", SIMP(0), SIMP(0x40), 0, 0, 0, 0) == SIMP(0x40); }
static uint32_t c_RotMatrixYXZ(uint8_t *c) { return RotMatrixYXZ((LG_SVECTOR *)c, (LG_MATRIX *)(c + 0x40)) != 0; }
static uint32_t a_RotMatrixYXZ(void) { return asm_call("RotMatrixYXZ", SIMP(0), SIMP(0x40), 0, 0, 0, 0) == SIMP(0x40); }
static uint32_t c_RotMatrixZYX(uint8_t *c) { return RotMatrixZYX((LG_SVECTOR *)c, (LG_MATRIX *)(c + 0x40)) != 0; }
static uint32_t a_RotMatrixZYX(void) { return asm_call("RotMatrixZYX", SIMP(0), SIMP(0x40), 0, 0, 0, 0) == SIMP(0x40); }

/* matrices at 0x00 (m1), 0x40 (m2), out at 0x80 */
static int mkind;
static void fill_mm(uint8_t *b) { fill_buf(b); mkind = (int)(rnd() % 3); put_matrix(b, 0, mkind); put_matrix(b, 0x40, (int)(rnd() % 3)); }
static uint32_t c_MulMatrix0(uint8_t *c) { MulMatrix0((LG_MATRIX *)c, (LG_MATRIX *)(c + 0x40), (LG_MATRIX *)(c + 0x80)); return 0; }
static uint32_t a_MulMatrix0(void) { asm_call("MulMatrix0", SIMP(0), SIMP(0x40), SIMP(0x80), 0, 0, 0); return 0; }
static uint32_t c_MulMatrix0_alias(uint8_t *c) { MulMatrix0((LG_MATRIX *)c, (LG_MATRIX *)(c + 0x40), (LG_MATRIX *)(c + 0x40)); return 0; }
static uint32_t a_MulMatrix0_alias(void) { asm_call("MulMatrix0", SIMP(0), SIMP(0x40), SIMP(0x40), 0, 0, 0); return 0; }
static uint32_t c_CompMatrix(uint8_t *c) { CompMatrix((LG_MATRIX *)c, (LG_MATRIX *)(c + 0x40), (LG_MATRIX *)(c + 0x80)); return 0; }
static uint32_t a_CompMatrix(void) { asm_call("CompMatrix", SIMP(0), SIMP(0x40), SIMP(0x80), 0, 0, 0); return 0; }
static uint32_t c_CompMatrix_alias(uint8_t *c) { CompMatrix((LG_MATRIX *)c, (LG_MATRIX *)(c + 0x40), (LG_MATRIX *)(c + 0x40)); return 0; }
static uint32_t a_CompMatrix_alias(void) { asm_call("CompMatrix", SIMP(0), SIMP(0x40), SIMP(0x40), 0, 0, 0); return 0; }
static uint32_t c_TransposeMatrix(uint8_t *c) { return TransposeMatrix((LG_MATRIX *)c, (LG_MATRIX *)(c + 0x40)) != 0; }
static uint32_t a_TransposeMatrix(void) { return asm_call("TransposeMatrix", SIMP(0), SIMP(0x40), 0, 0, 0, 0) == SIMP(0x40); }
static uint32_t c_TransposeMatrix_inplace(uint8_t *c) { TransposeMatrix((LG_MATRIX *)c, (LG_MATRIX *)c); return 0; }
static uint32_t a_TransposeMatrix_inplace(void) { asm_call("TransposeMatrix", SIMP(0), SIMP(0), 0, 0, 0, 0); return 0; }
static uint32_t c_MulMatrix0_self(uint8_t *c) { MulMatrix0((LG_MATRIX *)c, (LG_MATRIX *)(c + 0x40), (LG_MATRIX *)c); return 0; }
static uint32_t a_MulMatrix0_self(void) { asm_call("MulMatrix0", SIMP(0), SIMP(0x40), SIMP(0), 0, 0, 0); return 0; }

/* ScaleMatrix: matrix at 0, vector at 0x40 */
static void fill_scale(uint8_t *b) { fill_buf(b); put_matrix(b, 0, (int)(rnd() % 3)); put_vec(b, 0x40, (int)(rnd() % 3)); }
static uint32_t c_ScaleMatrix(uint8_t *c) { return ScaleMatrix((LG_MATRIX *)c, (LG_VECTOR *)(c + 0x40)) != 0; }
static uint32_t a_ScaleMatrix(void) { return asm_call("ScaleMatrix", SIMP(0), SIMP(0x40), 0, 0, 0, 0) == SIMP(0); }
static void fill_scale_gs(uint8_t *b) { fill_scale(b); { int32_t *v = (int32_t *)(b + 0x40); int i; for (i = 0; i < 3; i++) v[i] = rrange(-0x2000, 0x2000); } }

/* ApplyMatrixLV/SV: matrix 0, vec 0x40, out 0x60 */
static void fill_apply(uint8_t *b) { fill_buf(b); put_matrix(b, 0, (int)(rnd() % 3)); put_vec(b, 0x40, (int)(rnd() % 3)); }
static uint32_t c_ApplyMatrixLV(uint8_t *c) { return ApplyMatrixLV((LG_MATRIX *)c, (LG_VECTOR *)(c + 0x40), (LG_VECTOR *)(c + 0x60)) != 0; }
static uint32_t a_ApplyMatrixLV(void) { return asm_call("ApplyMatrixLV", SIMP(0), SIMP(0x40), SIMP(0x60), 0, 0, 0) == SIMP(0x60); }
static uint32_t c_ApplyMatrixLV_inplace(uint8_t *c) { ApplyMatrixLV((LG_MATRIX *)c, (LG_VECTOR *)(c + 0x40), (LG_VECTOR *)(c + 0x40)); return 0; }
static uint32_t a_ApplyMatrixLV_inplace(void) { asm_call("ApplyMatrixLV", SIMP(0), SIMP(0x40), SIMP(0x40), 0, 0, 0); return 0; }
static void fill_applysv(uint8_t *b) { fill_buf(b); put_matrix(b, 0, (int)(rnd() % 3)); put_svec(b, 0x40, (int)(rnd() % 2)); }
static uint32_t c_ApplyMatrixSV(uint8_t *c) { return ApplyMatrixSV((LG_MATRIX *)c, (LG_SVECTOR *)(c + 0x40), (LG_SVECTOR *)(c + 0x60)) != 0; }
static uint32_t a_ApplyMatrixSV(void) { return asm_call("ApplyMatrixSV", SIMP(0), SIMP(0x40), SIMP(0x60), 0, 0, 0) == SIMP(0x60); }

/* TransMatrix: matrix 0, vector 0x40 */
static uint32_t c_TransMatrix(uint8_t *c) { return TransMatrix((LG_MATRIX *)c, (LG_VECTOR *)(c + 0x40)) != 0; }
static uint32_t a_TransMatrix(void) { return asm_call("TransMatrix", SIMP(0), SIMP(0x40), 0, 0, 0, 0) == SIMP(0); }

/* RotTransPers family. Vertices at 0,8,0x10,0x18; outputs at 0x40+ */
static void fill_rtp(uint8_t *b) { int k = (int)(rnd() % 2); fill_buf(b); put_svec(b, 0, k); put_svec(b, 8, k); put_svec(b, 0x10, k); put_svec(b, 0x18, k); }
static uint32_t c_RTP(uint8_t *c) { return (uint32_t)RotTransPers((LG_SVECTOR *)c, (int32_t *)(c + 0x40), (int32_t *)(c + 0x44), (int32_t *)(c + 0x48)); }
static uint32_t a_RTP(void) { return asm_call("RotTransPers", SIMP(0), SIMP(0x40), SIMP(0x44), SIMP(0x48), 0, 0); }
static uint32_t c_RTP3(uint8_t *c)
{
    return (uint32_t)RotTransPers3((LG_SVECTOR *)c, (LG_SVECTOR *)(c + 8), (LG_SVECTOR *)(c + 0x10), (int32_t *)(c + 0x40),
                                   (int32_t *)(c + 0x44), (int32_t *)(c + 0x48), (int32_t *)(c + 0x4C), (int32_t *)(c + 0x50));
}
static uint32_t a_RTP3(void)
{
    uint32_t st[4] = {SIMP(0x44), SIMP(0x48), SIMP(0x4C), SIMP(0x50)};
    return asm_call("RotTransPers3", SIMP(0), SIMP(8), SIMP(0x10), SIMP(0x40), st, 4);
}
static uint32_t c_RTP4(uint8_t *c)
{
    return (uint32_t)RotTransPers4((LG_SVECTOR *)c, (LG_SVECTOR *)(c + 8), (LG_SVECTOR *)(c + 0x10), (LG_SVECTOR *)(c + 0x18),
                                   (int32_t *)(c + 0x40), (int32_t *)(c + 0x44), (int32_t *)(c + 0x48), (int32_t *)(c + 0x4C),
                                   (int32_t *)(c + 0x50), (int32_t *)(c + 0x54));
}
static uint32_t a_RTP4(void)
{
    uint32_t st[6] = {SIMP(0x40), SIMP(0x44), SIMP(0x48), SIMP(0x4C), SIMP(0x50), SIMP(0x54)};
    return asm_call("RotTransPers4", SIMP(0), SIMP(8), SIMP(0x10), SIMP(0x18), st, 6);
}
static uint32_t c_RN3(uint8_t *c)
{
    return (uint32_t)RotNclip3((LG_SVECTOR *)c, (LG_SVECTOR *)(c + 8), (LG_SVECTOR *)(c + 0x10), (int32_t *)(c + 0x40),
                               (int32_t *)(c + 0x44), (int32_t *)(c + 0x48), (int32_t *)(c + 0x4C), (int32_t *)(c + 0x50), (int32_t *)(c + 0x54));
}
static uint32_t a_RN3(void)
{
    uint32_t st[6] = {SIMP(0x44), SIMP(0x48), SIMP(0x4C), SIMP(0x50), SIMP(0x54), 0};
    return asm_call("RotNclip3", SIMP(0), SIMP(8), SIMP(0x10), SIMP(0x40), st, 5);
}
static uint32_t c_RN4(uint8_t *c)
{
    return (uint32_t)RotNclip4((LG_SVECTOR *)c, (LG_SVECTOR *)(c + 8), (LG_SVECTOR *)(c + 0x10), (LG_SVECTOR *)(c + 0x18),
                               (int32_t *)(c + 0x40), (int32_t *)(c + 0x44), (int32_t *)(c + 0x48), (int32_t *)(c + 0x4C),
                               (int32_t *)(c + 0x50), (int32_t *)(c + 0x54), (int32_t *)(c + 0x58));
}
static uint32_t a_RN4(void)
{
    uint32_t st[7] = {SIMP(0x40), SIMP(0x44), SIMP(0x48), SIMP(0x4C), SIMP(0x50), SIMP(0x54), SIMP(0x58)};
    return asm_call("RotNclip4", SIMP(0), SIMP(8), SIMP(0x10), SIMP(0x18), st, 7);
}

/* Push/Pop: round trip through the matrix stack, observed through the GTE registers */
static uint32_t c_PushPop(uint8_t *c) { (void)c; PushMatrix(); wgte_SetRotMatrix(c); wgte_SetTransMatrix(c); PopMatrix(); return 0; }
static uint32_t a_PushPop(void)
{
    asm_call("PushMatrix", 0, 0, 0, 0, 0, 0);
    asm_call("SetRotMatrix", SIMP(0), 0, 0, 0, 0, 0);
    asm_call("SetTransMatrix", SIMP(0), 0, 0, 0, 0, 0);
    asm_call("PopMatrix", 0, 0, 0, 0, 0, 0);
    return 0;
}

/* GsMulCoord0 (matrices m1 0, m2 0x40, out 0x80), GsSetLsMatrix, GsInitCoordinate2 */
static uint32_t c_GsMulCoord0(uint8_t *c) { GsMulCoord0((LG_MATRIX *)c, (LG_MATRIX *)(c + 0x40), (LG_MATRIX *)(c + 0x80)); return 0; }
static uint32_t a_GsMulCoord0(void) { asm_call("GsMulCoord0", SIMP(0), SIMP(0x40), SIMP(0x80), 0, 0, 0); return 0; }
static uint32_t c_GsMulCoord0_alias(uint8_t *c) { GsMulCoord0((LG_MATRIX *)c, (LG_MATRIX *)(c + 0x40), (LG_MATRIX *)(c + 0x40)); return 0; }
static uint32_t a_GsMulCoord0_alias(void) { asm_call("GsMulCoord0", SIMP(0), SIMP(0x40), SIMP(0x40), 0, 0, 0); return 0; }
static uint32_t c_GsSetLsMatrix(uint8_t *c) { GsSetLsMatrix((LG_MATRIX *)c); return 0; }
static uint32_t a_GsSetLsMatrix(void) { asm_call("GsSetLsMatrix", SIMP(0), 0, 0, 0, 0, 0); return 0; }
static uint32_t c_GsSetProjection(uint8_t *c) { GsSetProjection(*(int16_t *)c); return 0; }
static uint32_t a_GsSetProjection(void) { asm_call("GsSetProjection", (uint32_t)(int32_t)(int16_t)rd32(SIMP(0)), 0, 0, 0, 0, 0); return 0; }
static uint32_t c_ReadGeomScreen(uint8_t *c) { (void)c; return (uint32_t)ReadGeomScreen(); }
static uint32_t a_ReadGeomScreen(void) { return asm_call("ReadGeomScreen", 0, 0, 0, 0, 0, 0); }

/* rsin/rcos/ratan2 (exhaustive-ish, no memory) */
static uint32_t g_arg0, g_arg1;
static void fill_args(uint8_t *b)
{
    fill_buf(b);
    switch (rnd() % 3) {
    case 0: g_arg0 = (uint32_t)rrange(-0x1200, 0x1200); g_arg1 = (uint32_t)rrange(-0x1200, 0x1200); break;
    case 1: g_arg0 = (uint32_t)rrange(-0x300000, 0x300000); g_arg1 = (uint32_t)rrange(-0x300000, 0x300000); break;
    default: g_arg0 = rnd(); g_arg1 = rnd(); break;
    }
    if (rnd() % 8 == 0) g_arg1 = g_arg0;
    if (rnd() % 16 == 0) g_arg0 = 0;
    if (rnd() % 16 == 0) g_arg1 = 0;
    if ((int32_t)g_arg0 == INT32_MIN) g_arg0 = 5;
    if ((int32_t)g_arg1 == INT32_MIN) g_arg1 = 7;
    /* the division stays defined for any int32, except the y/0x7FE... corner that traps on hardware */
    if ((int32_t)g_arg0 >= 0x200000 && (int32_t)g_arg0 < 0x400) g_arg0 = 1;
}
static uint32_t c_rsin(uint8_t *c) { (void)c; return (uint32_t)rsin((int)g_arg0); }
static uint32_t a_rsin(void) { return asm_call("rsin", g_arg0, 0, 0, 0, 0, 0); }
static uint32_t c_rcos(uint8_t *c) { (void)c; return (uint32_t)rcos((int)g_arg0); }
static uint32_t a_rcos(void) { return asm_call("rcos", g_arg0, 0, 0, 0, 0, 0); }
static uint32_t c_ratan2(uint8_t *c) { (void)c; return (uint32_t)(int32_t)ratan2((long)(int32_t)g_arg0, (long)(int32_t)g_arg1); }
static uint32_t a_ratan2(void) { return asm_call("ratan2", g_arg0, g_arg1, 0, 0, 0, 0); }

/* MulMatrix (m1 = m1 * m2), MulMatrix2 (m2 = m1 * m2): matrices at 0 and 0x40 */
static uint32_t c_MulMatrix(uint8_t *c) { MulMatrix((LG_MATRIX *)c, (LG_MATRIX *)(c + 0x40)); return 0; }
static uint32_t a_MulMatrix(void) { asm_call("MulMatrix", SIMP(0), SIMP(0x40), 0, 0, 0, 0); return 0; }
static uint32_t c_MulMatrix2(uint8_t *c) { MulMatrix2((LG_MATRIX *)c, (LG_MATRIX *)(c + 0x40)); return 0; }
static uint32_t a_MulMatrix2(void) { asm_call("MulMatrix2", SIMP(0), SIMP(0x40), 0, 0, 0, 0); return 0; }
static uint32_t c_GsMulCoord2(uint8_t *c) { GsMulCoord2((LG_MATRIX *)c, (LG_MATRIX *)(c + 0x40)); return 0; }
static uint32_t a_GsMulCoord2(void) { asm_call("GsMulCoord2", SIMP(0), SIMP(0x40), 0, 0, 0, 0); return 0; }
static uint32_t c_GsMulCoord3(uint8_t *c) { GsMulCoord3((LG_MATRIX *)c, (LG_MATRIX *)(c + 0x40)); return 0; }
static uint32_t a_GsMulCoord3(void) { asm_call("GsMulCoord3", SIMP(0), SIMP(0x40), 0, 0, 0, 0); return 0; }
static uint32_t c_SquareRoot0(uint8_t *c) { (void)c; return (uint32_t)SquareRoot0((int32_t)g_arg0); }
static uint32_t a_SquareRoot0(void) { return asm_call("SquareRoot0", g_arg0, 0, 0, 0, 0, 0); }
static void fill_sqrt(uint8_t *b)
{
    fill_buf(b);
    switch (rnd() % 5) {
    case 0: g_arg0 = rnd() % 5000; break;
    case 1: g_arg0 = (rnd() >> 1) >> (rnd() % 31); break;
    case 2: g_arg0 = (rnd() >> 1) >> (rnd() % 31); break; /* negative inputs index outside the table: not valid uses */
    case 3: g_arg0 = (rnd() % 2) ? 0u : 0xFFFFFFFFu; break;
    default: g_arg0 = rnd() >> 1; break;
    }
}

/* libgs tests on a flat RAM image: the library data window (matrices, PSDCNT) is mirrored into both RAMs and
   a hash of the results (return value, GsWSMATRIX, GsWSMATRIX_ORG, PSDCNT) is returned. */
#define GLOB_LO 0x136E00u
#define GLOB_SZ 0x200u
static uint8_t g_glob[GLOB_SZ];
static uint32_t glob_hash(const uint8_t *ramwin)
{
    uint32_t h = 2166136261u;
    unsigned i;
    for (i = 0x136F84u - GLOB_LO; i < 0x136FC4u - GLOB_LO; i++) { h ^= ramwin[i]; h *= 16777619u; }
    for (i = 0x136E08u - GLOB_LO; i < 0x136E0Cu - GLOB_LO; i++) { h ^= ramwin[i]; h *= 16777619u; }
    return h;
}
static void fill_glob_chain(uint8_t *b)
{
    int depth = 1 + (int)(rnd() % 4), k;
    static const uint32_t flg_pick[] = {0, 1, 2, 3, 0x1234, 0xFFFFFFFFu};
    uint32_t psd = 1 + rnd() % 3;
    fill_buf(b);
    memset(g_glob, 0, sizeof(g_glob));
    ((uint32_t *)g_glob)[(0x136E08u - GLOB_LO) / 4] = psd;
    for (k = 0; k < 8; k++) {
        ((int32_t *)(g_glob + 0x136F64u - GLOB_LO))[k] = gs_idmatrix[k]; /* GsIDMATRIX, GsIDMATRIX2 */
        ((int32_t *)(g_glob + 0x136FC4u - GLOB_LO))[k] = gs_idmatrix[k];
    }
    for (k = 0; k < 0x40; k++) g_glob[0x136F84u - GLOB_LO + (unsigned)k] = (uint8_t)rnd(); /* WS, WS_ORG start random */
    for (k = 0; k < depth; k++) {
        uint8_t *n = b + 0x100 + k * 0x50;
        uint32_t f = rnd() % 3 == 0 ? flg_pick[rnd() % 6] : (rnd() % 2 ? 0 : psd);
        memcpy(n, &f, 4);
        put_matrix(n, 4, (int)(rnd() % 3 == 0 ? 2 : 0));
        put_matrix(n, 0x24, (int)(rnd() % 3 == 0 ? 2 : 0));
        { uint32_t sup = k + 1 < depth ? SIM_BUF + 0x100 + (uint32_t)(k + 1) * 0x50 : 0; memcpy(n + 0x48, &sup, 4); }
    }
    put_matrix(b, 0x40 + 0x2C0, 0); /* spare */
}
static void glob_to(uint8_t *win) { memcpy(win, g_glob, GLOB_SZ); }
static uint32_t a_glob_pre(void) { glob_to(at(0x80000000u + GLOB_LO, GLOB_SZ)); return 0; }
static void c_glob_pre(uint8_t *c) { glob_to(cram + GLOB_LO); memcpy(cram + (SIM_BUF & 0x1FFFFF), c, BUFSZ); }
static uint32_t c_glob_post(uint8_t *c, uint32_t ret) { memcpy(c, cram + (SIM_BUF & 0x1FFFFF), BUFSZ); return ret ^ glob_hash(cram + GLOB_LO); }
static uint32_t a_glob_post(uint32_t ret) { return ret ^ glob_hash(at(0x80000000u + GLOB_LO, GLOB_SZ)); }

/* GsGetLw: coord at +0x100, out matrix at +0x3A0 */
static uint32_t c_GsGetLw(uint8_t *c) { c_glob_pre(c); GsGetLw((LG_COORD2 *)LG_PTR(SIM_BUF + 0x100), (LG_MATRIX *)LG_PTR(SIM_BUF + 0x3A0)); return c_glob_post(c, 0); }
static uint32_t a_GsGetLw(void) { a_glob_pre(); asm_call("GsGetLw", SIMP(0x100), SIMP(0x3A0), 0, 0, 0, 0); return a_glob_post(0); }
static uint32_t c_GsGetLws(uint8_t *c) { c_glob_pre(c); GsGetLws((LG_COORD2 *)LG_PTR(SIM_BUF + 0x100), (LG_MATRIX *)LG_PTR(SIM_BUF + 0x3A0), (LG_MATRIX *)LG_PTR(SIM_BUF + 0x3C0)); return c_glob_post(c, 0); }
static uint32_t a_GsGetLws(void) { a_glob_pre(); asm_call("GsGetLws", SIMP(0x100), SIMP(0x3A0), SIMP(0x3C0), 0, 0, 0); return a_glob_post(0); }

/* GsSetRefView2: the view (vp x y z, vr x y z, rz, super) at +0, chain at +0x100 */
static void fill_view(uint8_t *b)
{
    int32_t *v = (int32_t *)b;
    int i, mode = (int)(rnd() % 5), k;
    fill_glob_chain(b);
    for (i = 0; i < 6; i++) {
        switch (mode) {
        case 0: v[i] = rrange(-3000, 3000); break;
        case 1: v[i] = rrange(-0x100000, 0x100000); break;
        case 2: v[i] = (int32_t)rnd() >> (rnd() % 20); break;
        case 3: v[i] = (i % 3 == 2) ? rrange(-5000, 5000) : rrange(-200, 200); break;
        default: v[i] = (int32_t)(rnd() % 2 ? 0 : rrange(-100, 100)); break;
        }
    }
    if (rnd() % 12 == 0) for (k = 0; k < 3; k++) v[3 + k] = v[k]; /* look-at point = eye: the early return */
    if (rnd() % 12 == 0) { v[3] = v[0]; v[5] = v[2]; }             /* straight up/down: s1 == 0 */
    /* SquareRoot0 of a sum >= 2^31 indexes outside its table (garbage on the console too): keep views the game could use */
    for (;;) {
        int32_t mx = 0, p[6];
        int len = 0;
        int64_t s3, s2;
        for (i = 0; i < 6; i++) { int32_t a = v[i] < 0 ? -v[i] : v[i]; if (a > mx) mx = a; }
        for (; mx > 0; mx >>= 1) len++;
        for (i = 0; i < 6; i++) p[i] = len >= 0x10 ? v[i] >> (len - 0xF) : v[i];
        s2 = (int64_t)(p[3] - p[0]) * (p[3] - p[0]) + (int64_t)(p[5] - p[2]) * (p[5] - p[2]);
        s3 = s2 + (int64_t)(p[4] - p[1]) * (p[4] - p[1]);
        if (s3 < 0x7FFFFFFF) break;
        for (i = 0; i < 6; i++) v[i] >>= 1;
    }
    v[6] = rnd() % 4 == 0 ? 0 : (int32_t)(rnd() % 2 ? rrange(-5760, 5760) : (int32_t)rnd());
    v[7] = rnd() % 2 ? 0 : (int32_t)(SIM_BUF + 0x100);
}
static void fill_view_nosuper(uint8_t *b) { fill_view(b); ((int32_t *)b)[7] = 0; }
static uint32_t c_GsSetRefView2(uint8_t *c) { uint32_t r; c_glob_pre(c); r = (uint32_t)GsSetRefView2((LG_COORD2 *)LG_PTR(SIM_BUF)); return c_glob_post(c, r); }
static uint32_t a_GsSetRefView2(void) { uint32_t r; a_glob_pre(); r = asm_call("GsSetRefView2", SIMP(0), 0, 0, 0, 0, 0); return a_glob_post(r); }

static const Case cases[] = {
    {"MulMatrix (m1 = m1*m2)", 0, 1, 1, c_MulMatrix, a_MulMatrix, fill_mm},
    {"MulMatrix2 (m2 = m1*m2)", 0, 1, 1, c_MulMatrix2, a_MulMatrix2, fill_mm},
    {"GsMulCoord2", 0, 0, 1, c_GsMulCoord2, a_GsMulCoord2, fill_mm},
    {"GsMulCoord3", 0, 0, 1, c_GsMulCoord3, a_GsMulCoord3, fill_mm},
    {"SquareRoot0", 1, 0, 0, c_SquareRoot0, a_SquareRoot0, fill_sqrt},
    {"GsGetLw", 1, 0, 1, c_GsGetLw, a_GsGetLw, fill_glob_chain},
    {"GsGetLws", 1, 0, 1, c_GsGetLws, a_GsGetLws, fill_glob_chain},
    {"GsSetRefView2 (no super)", 1, 0, 1, c_GsSetRefView2, a_GsSetRefView2, fill_view_nosuper},
    {"GsSetRefView2", 1, 0, 1, c_GsSetRefView2, a_GsSetRefView2, fill_view},
    {"RotMatrix", 1, 0, 0, c_RotMatrix, a_RotMatrix, fill_rot},
    {"RotMatrixYXZ", 1, 0, 0, c_RotMatrixYXZ, a_RotMatrixYXZ, fill_rot},
    {"RotMatrixZYX", 1, 0, 0, c_RotMatrixZYX, a_RotMatrixZYX, fill_rot},
    {"MulMatrix0", 0, 1, 1, c_MulMatrix0, a_MulMatrix0, fill_mm},
    {"MulMatrix0 (out = m2)", 0, 1, 1, c_MulMatrix0_alias, a_MulMatrix0_alias, fill_mm},
    {"MulMatrix0 (out = m1)", 0, 1, 1, c_MulMatrix0_self, a_MulMatrix0_self, fill_mm},
    {"CompMatrix", 0, 1, 1, c_CompMatrix, a_CompMatrix, fill_mm},
    {"CompMatrix (out = m2)", 0, 1, 1, c_CompMatrix_alias, a_CompMatrix_alias, fill_mm},
    {"TransposeMatrix", 1, 0, 0, c_TransposeMatrix, a_TransposeMatrix, fill_mm},
    {"TransposeMatrix (in place)", 0, 0, 0, c_TransposeMatrix_inplace, a_TransposeMatrix_inplace, fill_mm},
    {"ScaleMatrix", 1, 0, 0, c_ScaleMatrix, a_ScaleMatrix, fill_scale},
    {"ScaleMatrix (typical scales)", 1, 0, 0, c_ScaleMatrix, a_ScaleMatrix, fill_scale_gs},
    {"ApplyMatrixLV", 1, 1, 1, c_ApplyMatrixLV, a_ApplyMatrixLV, fill_apply},
    {"ApplyMatrixLV (in place)", 0, 1, 1, c_ApplyMatrixLV_inplace, a_ApplyMatrixLV_inplace, fill_apply},
    {"ApplyMatrixSV", 1, 1, 1, c_ApplyMatrixSV, a_ApplyMatrixSV, fill_applysv},
    {"TransMatrix", 1, 0, 0, c_TransMatrix, a_TransMatrix, fill_apply},
    {"RotTransPers", 1, 1, 1, c_RTP, a_RTP, fill_rtp},
    {"RotTransPers3", 1, 1, 1, c_RTP3, a_RTP3, fill_rtp},
    {"RotTransPers4", 1, 1, 1, c_RTP4, a_RTP4, fill_rtp},
    {"RotNclip3", 1, 1, 1, c_RN3, a_RN3, fill_rtp},
    {"RotNclip4", 1, 1, 1, c_RN4, a_RN4, fill_rtp},
    {"PushMatrix/PopMatrix", 0, 1, 1, c_PushPop, a_PushPop, fill_mm},
    {"GsMulCoord0", 0, 1, 1, c_GsMulCoord0, a_GsMulCoord0, fill_mm},
    {"GsMulCoord0 (out = m2)", 0, 1, 1, c_GsMulCoord0_alias, a_GsMulCoord0_alias, fill_mm},
    {"GsSetLsMatrix", 0, 1, 1, c_GsSetLsMatrix, a_GsSetLsMatrix, fill_mm},
    {"GsSetProjection", 0, 1, 1, c_GsSetProjection, a_GsSetProjection, fill_mm},
    {"ReadGeomScreen", 1, 1, 1, c_ReadGeomScreen, a_ReadGeomScreen, fill_mm},
    {"rsin", 1, 0, 0, c_rsin, a_rsin, fill_args},
    {"rcos", 1, 0, 0, c_rcos, a_rcos, fill_args},
    {"ratan2", 1, 0, 0, c_ratan2, a_ratan2, fill_args},
};

int main(void)
{
    size_t ci;
    int total_fail = 0;
    uint8_t buf[BUFSZ], cbuf[BUFSZ];
    (void)S;
    load_image();
    for (ci = 0; ci < sizeof(cases) / sizeof(cases[0]); ci++) {
        const Case *cs = &cases[ci];
        int it, f0 = fails;
        for (it = 0; it < NITER; it++) {
            uint32_t ar, cr = 0;
            int32_t after_asm[64];
            fill_buf(buf);
            cs->fill(buf);
            if (cs->gte_setup)
                random_gte_setup();
            gte_snap();
            memcpy(at(SIM_BUF, BUFSZ), buf, BUFSZ);
            ar = cs->run_asm();
            memcpy(after_asm, wgte_reg, sizeof(after_asm));
            gte_restore();
            memcpy(cbuf, buf, BUFSZ);
            cr = cs->run_c(cbuf);
            compare(cs->name, it, at(SIM_BUF, BUFSZ), cbuf, ar, cr, cs->cmp_ret, after_asm, cs->cmp_gte);
            if (fails - f0 > 3)
                break;
        }
        printf("%-30s %s (%d cases)\n", cs->name, fails == f0 ? "ok" : "MISMATCH", it);
        if (fails != f0)
            total_fail++;
    }
    printf("unsupported GTE commands issued: %u; instructions executed: %lu\n", wgte_unsupported, insn_count);
    return total_fail ? 1 : 0;
}
