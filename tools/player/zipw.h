/* Horizon Play's small writers (docs/player.md, "Screenshot" and "Diagnostics"): crc32, a deflate compressor, a PNG
 * image and a zip file. No zlib is linked, so the compressor is our own (LZ77 with the fixed Huffman code: valid for
 * every reader, smaller than a stored file, not as small as zlib's best). */
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

uint32_t zw_crc32(uint32_t crc, const void *data, size_t n);   /* start with 0 */
/* raw deflate of in[n] into a malloc'ed buffer (the caller frees it); returns its size, 0 on failure */
size_t zw_deflate(const uint8_t *in, size_t n, uint8_t **out);
/* a PNG of RGB pixels (3 bytes each, top row first) into a malloc'ed buffer; returns its size, 0 on failure */
size_t zw_png_rgb(const uint8_t *rgb, int w, int h, uint8_t **out);

typedef struct ZipW ZipW;
ZipW *zw_open(const char *path);                               /* NULL when the file cannot be made */
/* one entry; compress: deflate it when that makes it smaller. when: seconds since 1970 (UTC) for the entry's date. */
int zw_add(ZipW *z, const char *name, const void *data, size_t n, int compress, long long when);
int zw_close(ZipW *z);                                         /* writes the directory; 0 when the whole file is good */
