/* Live check of stream.c against a RAM dump of the real game: reads the dump (2 MB), attaches, applies the effects
 * named on the command line, and prints the care/stats before and after plus one "poke ADDR HEX" line per changed
 * byte run, for the emulator test to write back (tools/dev/playtest/stream_effects.py).
 * cc -o /tmp/st_live test_stream_live.c stream.c && /tmp/st_live ram.bin feast bits ... */
#include "stream.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int main(int argc, char **argv) {
  if (argc < 2) return 2;
  FILE *f = fopen(argv[1], "rb"); if (!f) return 2;
  uint8_t *ram = calloc(1, 0x800000), *orig = calloc(1, 0x800000);
  size_t n = fread(ram, 1, 0x800000, f); fclose(f);
  if (n < 0x200000) { printf("short dump\n"); return 2; }
  memcpy(orig, ram, 0x800000);
  StGame g;
  if (!st_attach(&g, ram, 0x800000)) { printf("attach: no table\n"); return 1; }
  printf("attach ok, free=%d\n", st_free(&g));
  for (int i = 2; i < argc; i++) {
    char msg[64]; StResult r = st_apply(&g, argv[i], 0, msg, sizeof msg);
    printf("effect %s -> %d \"%s\"\n", argv[i], r, msg);
  }
  for (uint32_t o = 0; o < 0x200000; ) {
    if (ram[o] == orig[o]) { o++; continue; }
    uint32_t e = o; while (e < 0x200000 && e - o < 64 && ram[e] != orig[e]) e++;
    printf("poke 0x%08x ", 0x80000000u + o); for (uint32_t k = o; k < e; k++) printf("%02x", ram[k]); printf("\n");
    o = e;
  }
  return 0;
}
