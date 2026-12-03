/* Horizon Play's updater (docs/player.md, docs/handoff/player-updates-design.md).
 *
 * Part 1 is plain C with no program-specific calls: hashes, the manifest `horizon-update.txt`, the path planner, the
 * zstd patch apply and the free-space check. It takes plain file paths, so the Android Java side can call the same
 * functions through JNI and the desktop program uses them directly. Part 2 (update_desktop.c) is Windows, macOS and
 * Linux only: the downloads, the background job the menu shows, the swap and the restart.
 */
#pragma once
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* ---- results ---- */
enum { UPD_OK = 0, UPD_CANCELLED, UPD_IO, UPD_BAD_HASH, UPD_BAD_PATCH, UPD_NO_SPACE, UPD_NO_PATH, UPD_BAD_MANIFEST,
       UPD_NET, UPD_UNSUPPORTED, UPD_TOO_BIG };
const char *upd_error_text(int code);

/* a progress callback: bytes done of total (total 0 when unknown); a nonzero return cancels the work (UPD_CANCELLED) */
typedef int (*UpdProgress)(void *user, long long done, long long total);

/* ---- hashes ---- */
typedef struct { uint32_t h[5]; uint64_t n; uint8_t buf[64]; } UpdSha1;
typedef struct { uint32_t h[8]; uint64_t n; uint8_t buf[64]; } UpdSha256;
void upd_sha1_init(UpdSha1 *c);
void upd_sha1_update(UpdSha1 *c, const void *data, size_t n);
void upd_sha1_hex(UpdSha1 *c, char hex[41]);        /* finishes the hash */
void upd_sha256_init(UpdSha256 *c);
void upd_sha256_update(UpdSha256 *c, const void *data, size_t n);
void upd_sha256_hex(UpdSha256 *c, char hex[65]);    /* finishes the hash */
/* the hash of a file (or of `size` bytes of it from `off`; size < 0: to its end) */
int upd_sha1_file(const char *path, long long off, long long size, char hex[41], UpdProgress cb, void *user);
int upd_sha256_file(const char *path, char hex[65], UpdProgress cb, void *user);

/* ---- the manifest (design section 2) ---- */
typedef struct {
  char from[41], to[41];      /* SHA-1 of the whole disc .bin before and after */
  char version[24];           /* the release the result belongs to (X.Y.Z) */
  char asset[128];            /* the .zst patch (a zstd patch-from, window log 31) */
  long long size;
  char sha256[65];
  char tag[48];               /* the release that holds the asset */
} UpdEdge;
typedef struct {
  char platform[16];          /* windows, macos, linux, android */
  char asset[128];
  long long size;
  char sha256[65];
} UpdPlayer;
typedef struct {
  char latest[24];
  UpdEdge *edges; int n_edges;
  UpdPlayer players[8]; int n_players;
} UpdManifest;
int upd_manifest_parse(UpdManifest *m, const char *text, size_t len);   /* UPD_OK or UPD_BAD_MANIFEST */
void upd_manifest_free(UpdManifest *m);
const UpdPlayer *upd_manifest_player(const UpdManifest *m, const char *platform);
/* The shortest chain of edges (breadth first) from the disc with SHA-1 `from` to a disc of the latest release: their
 * indexes go in path[] (at most max). Returns the count (0: the disc already is the latest), or -1 when no chain
 * exists (not one of our discs, or a variant never published). */
int upd_plan(const UpdManifest *m, const char *from, int *path, int max);

/* ---- applying a patch ----
 * old_path is the disc to start from, or a file holding it from byte old_off for old_size bytes (Android: the APK;
 * old_size < 0: to the end of the file). It is mapped read-only as the decoder's reference, so it costs address
 * space, not memory. The result is written to new_path (any file there is overwritten), streamed, and kept only when
 * its SHA-1 is want_sha1; otherwise new_path is removed. */
int upd_apply(const char *old_path, long long old_off, long long old_size, const char *patch_path,
              const char *new_path, const char *want_sha1, UpdProgress cb, void *user);

/* ---- the disc ---- */
/* the .bin a .cue names (its first FILE line), as a path beside the cue; 0 when found */
int upd_cue_bin(const char *cue_path, char *bin, size_t n);
/* free bytes on the volume holding `path` (a file or folder), or -1 */
long long upd_free_space(const char *path);
/* file size, or -1 */
long long upd_file_size(const char *path);
long long upd_file_mtime(const char *path);   /* last write, seconds (any epoch: compared, not shown), or -1 */
int upd_make_dir(const char *path);   /* one folder; 0 also when it exists */
int upd_rename(const char *from, const char *to);   /* replaces an existing target */
int upd_remove(const char *path);

/* ======== desktop only (update_desktop.c): Windows, macOS, Linux ======== */

/* where files come from: an HTTPS release (repository "OWNER/NAME") or, for tests, a folder (a path with no "://") */
typedef struct { char repository[96]; char tag[48]; char folder[1024]; char base[160]; } UpdSource;
/* (base: tests only, a server like "http://127.0.0.1:8000" in place of https://github.com; curl systems only) */
/* one file of the source into dest: downloaded with a `.part` file that a restart continues, or copied from the
 * folder; its SHA-256 (when sha256 is not NULL) and length are checked before the name is final */
int upd_fetch(const UpdSource *src, const char *tag, const char *asset, const char *dest, const char *sha256,
              long long size, UpdProgress cb, void *user);   /* size: the expected length, or -1 */

/* the background job the menu shows */
enum { UJ_IDLE, UJ_RUNNING, UJ_READY, UJ_FAILED, UJ_CANCELLED };
enum { US_PLAN, US_HASH, US_DOWNLOAD, US_APPLY, US_PROGRAM, US_COUNT };   /* the steps, in order */
typedef struct {
  int state;                  /* UJ_ */
  int step;                   /* US_ */
  int edge, edges;            /* which patch of how many (US_DOWNLOAD, US_APPLY) */
  long long done, total;      /* of the step (total 0: unknown) */
  int code;                   /* UPD_ when failed */
  int stage_only;             /* a test run: nothing is installed at the end */
  char text[160];             /* what failed, in English words (the log; the menu words it again in its language) */
  int kind;                   /* UK_: a more exact reason than code, or 0 */
  long long n1, n2;           /* UK_NO_SPACE_MB: megabytes needed and free */
  int prefix;                 /* UP_: the text says first where the discs stand (reached) */
  char reached[24];
} UpdStatus;
enum { UK_NONE, UK_WORKDIR, UK_NET_SERVER, UK_NOT_START, UK_LATEST, UK_NO_SPACE_MB, UK_DISCFILE };
enum { UP_NONE, UP_STOPPED, UP_DISC_AT };
/* `cue` is the disc the player runs; `here` the program's folder; platform: "windows", "macos" or "linux". `test_swap`
 * 0 = a real update; 1 = stop when everything is staged (--update-test). Returns 0 when started. */
extern int upd_test_delay_ms;   /* (tests) milliseconds of pause at every progress report, to see a screen in the middle */
int upd_job_start(const UpdSource *src, const char *cue, const char *here, const char *platform, int stage_only);
void upd_job_status(UpdStatus *out);
void upd_job_cancel(void);
/* The background pre-download (AUTO UPDATE): while the game runs, a low-priority thread downloads the manifest, the
 * chain'"'"'s patches and this platform'"'"'s program archive into the job'"'"'s work folder, each file checked by its SHA-256 as
 * it completes. When all are there the state is UB_READY and an UPDATE started later (upd_job_start with the same tag)
 * only applies: it makes no request. A different tag (a newer release) is a new start: the files of the old plan are
 * removed. Files already there and verified are reused after a restart. */
enum { UB_IDLE, UB_RUNNING, UB_READY, UB_FAILED };
typedef struct {
  int state;                  /* UB_ */
  long long done, total;      /* bytes of all the files of the plan */
  int code;                   /* UPD_ when failed (UPD_NO_SPACE, UPD_NO_PATH: nothing was downloaded) */
  int requests;               /* files asked from the server so far (tests) */
  char tag[48];               /* the release the plan was made for */
} UpdBgStatus;
int upd_bg_start(const UpdSource *src, const char *cue, const char *platform);
void upd_bg_status(UpdBgStatus *out);
void upd_bg_stop(void);       /* cancels and waits (the partial files stay for a later start) */

/* after UJ_READY: replaces the disc and the program with the staged ones. The game must be unloaded (a disc cannot be
 * replaced while the emulator holds it open). Returns 0, or an UPD_ code with a message. Nothing is started here. */
int upd_install(char *msg, size_t n);
/* then starts the new program (argv: the cue) and the caller must quit at once; 0 when it was started */
int upd_restart(const char *cue);
/* at every start: removes what an earlier update left (`.hzold`) in the program's folder */
void upd_cleanup_old(const char *here);

/* the self-test: applies the plan found in MANIFEST against the assets in DIR, from OLD_DISC to OUT_DISC (0 = ok) */
int upd_selftest(const char *manifest, const char *dir, const char *old_disc, const char *out_disc);
/* the same as the job does: each verified disc replaces DISC in place; prints the steps, the version reached and the
 * peak bytes in the disc's folder */
int upd_selftest_commit(const char *manifest, const char *dir, const char *disc);
/* the swap test: replaces the disc and program files of a fake install from a staging folder (0 = ok) */
int upd_swap_selftest(const char *stage, const char *install, const char *new_disc, const char *disc);

#ifdef __cplusplus
}
#endif
