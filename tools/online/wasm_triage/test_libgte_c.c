/* Property tests for libgte_c.c (no asm needed beyond the generated tables). */
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include "libgte_c.c"

static int bad;
#define CHECK(c, ...) do { if (!(c)) { bad++; printf("FAIL line %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void)
{
    int a, i, j;
    LG_MATRIX m, t, p;
    LG_SVECTOR ang;

    /* rsin/rcos against the closed form (4096 = full turn, 4096 = 1.0) */
    for (a = -8192; a <= 8192; a++) {
        double s = sin(a * 2 * M_PI / 4096) * 4096, c = cos(a * 2 * M_PI / 4096) * 4096;
        CHECK(abs(rsin(a) - (int)lround(s)) <= 2, "rsin(%d)=%d vs %.1f", a, rsin(a), s);
        CHECK(abs(rcos(a) - (int)lround(c)) <= 2, "rcos(%d)=%d vs %.1f", a, rcos(a), c);
    }
    CHECK(rsin(0) == 0 && rsin(1024) == 4096 && rsin(2048) == 0 && rsin(3072) == -4096, "rsin quadrants");
    CHECK(rcos(0) == 4096 && rcos(1024) == 0 && rcos(2048) == -4096 && rcos(3072) == 0, "rcos quadrants");
    CHECK(rsin(-100) == -rsin(100), "rsin odd");
    CHECK(ratan2(0, 100) == 0 && abs(ratan2(100, 100) - 512) <= 2 && abs(ratan2(100, 0) - 1024) <= 2, "ratan2 axes %ld %ld", (long)ratan2(100, 100), (long)ratan2(100, 0));

    /* RotMatrix: identity, orthogonality, closed form for single axes */
    memset(&ang, 0, sizeof ang);
    RotMatrix(&ang, &m);
    for (i = 0; i < 3; i++) for (j = 0; j < 3; j++) CHECK(m.m[i][j] == (i == j ? 4096 : 0), "identity %d %d", i, j);
    for (a = -2048; a <= 2048; a += 7) {
        long k;
        ang.vx = 0; ang.vy = 0; ang.vz = (int16_t)a;
        RotMatrix(&ang, &m);
        CHECK(abs(m.m[0][0] - rcos(a)) <= 1 && abs(m.m[0][1] + rsin(a)) <= 1 && abs(m.m[1][0] - rsin(a)) <= 1, "Rz %d", a);
        ang.vx = (int16_t)a; ang.vy = (int16_t)(a * 3); ang.vz = (int16_t)(a * 5);
        RotMatrix(&ang, &m);
        for (i = 0; i < 3; i++) {
            k = 0;
            for (j = 0; j < 3; j++) k += (long)m.m[i][j] * m.m[i][j];
            CHECK(labs(k - 4096L * 4096) < 4096L * 40, "row norm %ld a=%d", k, a);
        }
        for (i = 0; i < 3; i++) for (j = i + 1; j < 3; j++) {
            k = 0;
            for (int c = 0; c < 3; c++) k += (long)m.m[i][c] * m.m[j][c];
            CHECK(labs(k) < 4096L * 40, "orthogonality %ld a=%d", k, a);
        }
        /* M * M^T = identity (through MulMatrix0 and TransposeMatrix) */
        TransposeMatrix(&m, &t);
        MulMatrix0(&m, &t, &p);
        for (i = 0; i < 3; i++) for (j = 0; j < 3; j++) CHECK(abs(p.m[i][j] - (i == j ? 4096 : 0)) <= 10, "M*Mt a=%d", a);
        TransposeMatrix(&t, &p);
        CHECK(!memcmp(p.m, m.m, sizeof m.m), "transpose twice a=%d", a);
    }

    /* RotTransPers on known points: identity rotation, no translation, H=500, offset 0 */
    wgte_reset();
    memset(&ang, 0, sizeof ang);
    RotMatrix(&ang, &m);
    memset(m.t, 0, sizeof m.t);
    SetRotMatrix(&m); SetTransMatrix(&m);
    SetGeomOffset(0, 0); SetGeomScreen(500);
    {
        LG_SVECTOR v = {100, -200, 1000, 0};
        int32_t sxy, p_, fl;
        long otz = RotTransPers(&v, &sxy, &p_, &fl);
        CHECK((int16_t)(sxy & 0xFFFF) == 50 && (int16_t)(sxy >> 16) == -100, "RTP sxy %08x", (unsigned)sxy);
        CHECK(otz == 1000 / 4, "otz %ld", otz);
        CHECK(ReadGeomScreen() == 500, "H");
        CHECK(!(fl & 0x80000000u), "flag %08x", (unsigned)fl);
    }
    printf(bad ? "%d FAILURES\n" : "all property tests passed\n", bad);
    return bad != 0;
}
