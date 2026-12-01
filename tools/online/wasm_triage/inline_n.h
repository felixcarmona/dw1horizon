/* wasm stand-in: the GTE macros call plain C functions (a bit-exact GTE goes behind them) */
#include_next <inline_n.h>
#include <stdint.h>
void wgte_ldv0(const void *v);
void wgte_ldv3(const void *a, const void *b, const void *c);
void wgte_rtps(void);
void wgte_rtpt(void);
void wgte_stsxy(void *out);
void wgte_stsxy3(void *a, void *b, void *c);
void wgte_stszotz(void *out);
void wgte_SetRotMatrix(const void *m);
void wgte_SetTransMatrix(const void *m);
void wgte_mtc2(int r, int32_t v);
int32_t wgte_mfc2(int r);
#undef gte_ldlzc
#undef gte_stlzc
#undef gte_ldv0
#undef gte_ldv3
#undef gte_rtps
#undef gte_rtpt
#undef gte_stsxy
#undef gte_stsxy3
#undef gte_stszotz
#undef gte_SetRotMatrix
#undef gte_SetTransMatrix
#define gte_ldv0(r0) wgte_ldv0(r0)
#define gte_ldv3(r0, r1, r2) wgte_ldv3(r0, r1, r2)
#define gte_rtps() wgte_rtps()
#define gte_rtpt() wgte_rtpt()
#define gte_stsxy(r0) wgte_stsxy(r0)
#define gte_stsxy3(r0, r1, r2) wgte_stsxy3(r0, r1, r2)
#define gte_stszotz(r0) wgte_stszotz(r0)
#define gte_SetRotMatrix(r0) wgte_SetRotMatrix(r0)
#define gte_SetTransMatrix(r0) wgte_SetTransMatrix(r0)
#define gte_ldlzc(r0) wgte_mtc2(30, (r0))
#define gte_stlzc(r0) (*(int32_t *)(r0) = wgte_mfc2(31))
