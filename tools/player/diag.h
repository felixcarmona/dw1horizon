/* Horizon Play's diagnostics (docs/player.md, "Diagnostics"): a small ring of the program's own log lines, and the
 * scrubbing that keeps a report free of personal data (home folders, user and computer names, network addresses). No
 * SDL window or core calls here: plain text in, plain text out, so it has a self-test (--diag-selftest). */
#pragma once
#include <stddef.h>
#include <stdint.h>

void diag_init(void);                          /* the ring's lock; call once at the start */
void diag_log_add(const char *line);           /* any thread: one line (the end of line is dropped) */
/* the last max_lines lines, one per line, into out; returns the length */
size_t diag_log_tail(char *out, size_t cap, int max_lines);

void diag_scrub_reset(void);
/* something to hide wherever it appears (a folder, a user name), written as label instead; short ones (under 3
 * characters) are ignored: they would be everywhere */
void diag_scrub_add(const char *needle, const char *label);
/* in[n] with the known strings replaced (the longest first) and the patterns: /home/NAME, /Users/NAME, C:\Users\NAME,
 * Android's app and storage folders, IPv4 and IPv6 or MAC addresses. malloc'ed, NUL-terminated; the caller frees it. */
char *diag_scrub(const char *in, size_t n, size_t *out_n);

/* the same for a binary dump, in place: each known string and each home folder name becomes '#', the layout is kept */
void diag_scrub_binary(uint8_t *buf, size_t n);

int diag_selftest(void);                       /* 0 when all hold */
