/* Horizon Play's updater, the desktop part (update.h): downloads, the background job the menu shows, the swap of the
 * disc and the program, and the restart. Windows, macOS and Linux. SDL gives the thread and the clock; processes (curl,
 * tar, codesign, open) are started without a shell. The swap and the restart for Windows and macOS were written
 * without being able to run them on those systems: see docs/player.md. */
#include "update.h"
#include <SDL.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#include <windows.h>
#include <winhttp.h>
#else
#include <dirent.h>
#include <signal.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

#define WORK_DIR ".horizon-update"
#define OLD_EXT ".hzold"

/* ---- small file helpers ---- */
#ifdef _WIN32
static int wide(const char *s, wchar_t *w, int n) { return MultiByteToWideChar(CP_UTF8, 0, s, -1, w, n) > 0; }
#endif

static int is_dir(const char *p) {
#ifdef _WIN32
  wchar_t w[2048]; DWORD a;
  if (!wide(p, w, 2048)) return 0;
  a = GetFileAttributesW(w);
  return a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_DIRECTORY);
#else
  struct stat st;
  return stat(p, &st) == 0 && S_ISDIR(st.st_mode);
#endif
}
static int make_dir(const char *p) {
  if (is_dir(p)) return 0;
#ifdef _WIN32
  wchar_t w[2048];
  return wide(p, w, 2048) && CreateDirectoryW(w, NULL) ? 0 : -1;
#else
  return mkdir(p, 0755);
#endif
}
static int remove_dir(const char *p) {
#ifdef _WIN32
  wchar_t w[2048];
  return wide(p, w, 2048) && RemoveDirectoryW(w) ? 0 : -1;
#else
  return rmdir(p);
#endif
}

/* calls cb(name) for each entry of dir (not . and ..) */
typedef void (*EntryCb)(const char *name, void *user);
static void each_entry(const char *dir, EntryCb cb, void *user) {
#ifdef _WIN32
  wchar_t pat[2048]; char dir_[2048]; WIN32_FIND_DATAW fd;
  snprintf(dir_, sizeof dir_, "%s/*", dir);
  if (!wide(dir_, pat, 2048)) return;
  HANDLE h = FindFirstFileW(pat, &fd);
  if (h == INVALID_HANDLE_VALUE) return;
  do {
    char name[1024];
    if (!wcscmp(fd.cFileName, L".") || !wcscmp(fd.cFileName, L"..")) continue;
    if (WideCharToMultiByte(CP_UTF8, 0, fd.cFileName, -1, name, sizeof name, NULL, NULL) > 0) cb(name, user);
  } while (FindNextFileW(h, &fd));
  FindClose(h);
#else
  DIR *d = opendir(dir);
  if (!d) return;
  /* collected first: the callback may move or delete entries */
  char **names = NULL; int n = 0, cap = 0;
  for (struct dirent *e; (e = readdir(d));) {
    if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..")) continue;
    if (n == cap) { cap = cap ? cap * 2 : 32; names = realloc(names, (size_t)cap * sizeof *names); if (!names) { closedir(d); return; } }
    names[n++] = strdup(e->d_name);
  }
  closedir(d);
  for (int i = 0; i < n; i++) { cb(names[i], user); free(names[i]); }
  free(names);
#endif
}

static void path_join(char *out, size_t n, const char *a, const char *b) {
  size_t l = strlen(a);
  snprintf(out, n, "%s%s%s", a, l && (a[l - 1] == '/' || a[l - 1] == '\\') ? "" : "/", b);
}

typedef struct { const char *dir; } RmCtx;
static void rm_entry(const char *name, void *u) {
  char p[2048];
  path_join(p, sizeof p, ((RmCtx *)u)->dir, name);
#ifndef _WIN32
  struct stat st;
  if (lstat(p, &st) == 0 && S_ISLNK(st.st_mode)) { unlink(p); return; }
#endif
  if (is_dir(p)) {
    RmCtx c = {p};
    each_entry(p, rm_entry, &c);
    remove_dir(p);
  } else upd_remove(p);
}
static void remove_tree(const char *dir) {
  RmCtx c = {dir};
  each_entry(dir, rm_entry, &c);
  remove_dir(dir);
}

/* ---- processes (no shell) ---- */
static volatile int cancel_flag;
static char disc_hex[41]; static long long disc_hex_size = -1;   /* (the disc's SHA-1 kept: hash_disc) */
static int run_nice;      /* (not Windows) the background download runs its curl at a lower priority */
static volatile int fetch_count;   /* files asked from the source so far (tests) */

/* runs argv[0] with the arguments; 0 when it exits with 0. While it runs, tick() is called every 150 ms and a
 * nonzero return kills it (UPD_CANCELLED). */
static int run_process(char *const argv[], int (*tick)(void *), void *user) {
#ifdef _WIN32
  wchar_t cmd[4096], exe[1024]; size_t k = 0;
  /* the system's own tar and curl, not whatever the PATH holds first */
  GetSystemDirectoryW(exe, 1024);
  wchar_t name[64]; wide(argv[0], name, 64);
  wcscat(exe, L"\\"); wcscat(exe, name); wcscat(exe, L".exe");
  for (int i = 0; argv[i] && k < 4000; i++) {
    wchar_t a[2048];
    if (!wide(argv[i], a, 2048)) return UPD_IO;
    k += (size_t)swprintf(cmd + k, 4096 - k, L"%s\"%ls\"", i ? L" " : L"", a);
  }
  STARTUPINFOW si = {sizeof si}; PROCESS_INFORMATION pi;
  si.dwFlags = STARTF_USESHOWWINDOW; si.wShowWindow = SW_HIDE;
  if (!CreateProcessW(exe, cmd, NULL, NULL, FALSE, CREATE_NO_WINDOW, NULL, NULL, &si, &pi)) return UPD_UNSUPPORTED;
  DWORD code = 1;
  for (;;) {
    if (WaitForSingleObject(pi.hProcess, 150) == WAIT_OBJECT_0) { GetExitCodeProcess(pi.hProcess, &code); break; }
    if (tick && tick(user)) { TerminateProcess(pi.hProcess, 1); WaitForSingleObject(pi.hProcess, 2000); CloseHandle(pi.hProcess); CloseHandle(pi.hThread); return UPD_CANCELLED; }
  }
  CloseHandle(pi.hProcess); CloseHandle(pi.hThread);
  return code == 0 ? 0 : UPD_IO;
#else
  pid_t pid = fork();
  if (pid < 0) return UPD_UNSUPPORTED;
  if (pid == 0) { if (run_nice && nice(run_nice) < 0) {} execvp(argv[0], argv); _exit(127); }
  int st = 0;
  for (;;) {
    pid_t r = waitpid(pid, &st, WNOHANG);
    if (r == pid) break;
    if (r < 0) return UPD_IO;
    SDL_Delay(150);
    if (tick && tick(user)) { kill(pid, SIGTERM); waitpid(pid, &st, 0); return UPD_CANCELLED; }
  }
  if (WIFEXITED(st) && WEXITSTATUS(st) == 127) return UPD_UNSUPPORTED;   /* no such program */
  return WIFEXITED(st) && WEXITSTATUS(st) == 0 ? 0 : UPD_IO;
#endif
}

/* ---- fetching ---- */
static int copy_file(const char *from, const char *to, UpdProgress cb, void *user) {
  FILE *in, *out;
#ifdef _WIN32
  wchar_t a[2048], b[2048];
  if (!wide(from, a, 2048) || !wide(to, b, 2048)) return UPD_IO;
  in = _wfopen(a, L"rb"); out = _wfopen(b, L"wb");
#else
  in = fopen(from, "rb"); out = fopen(to, "wb");
#endif
  if (!in || !out) { if (in) fclose(in); if (out) fclose(out); return UPD_IO; }
  long long total = upd_file_size(from), done = 0; size_t n; int rc = UPD_OK;
  static char buf[1 << 18];   /* (one job at a time) */
  while ((n = fread(buf, 1, sizeof buf, in)) > 0) {
    if (fwrite(buf, 1, n, out) != n) { rc = UPD_NO_SPACE; break; }
    done += (long long)n;
    if (cb && cb(user, done, total)) { rc = UPD_CANCELLED; break; }
  }
  fclose(in);
  if (fclose(out) != 0 && rc == UPD_OK) rc = UPD_NO_SPACE;
  return rc;
}

typedef struct { const char *part; long long expect; UpdProgress cb; void *user; } CurlTick;
static int curl_tick(void *u) {
  CurlTick *t = u;
  long long have = upd_file_size(t->part);
  return t->cb ? t->cb(t->user, have < 0 ? 0 : have, t->expect > 0 ? t->expect : 0) : 0;
}

#ifdef _WIN32
static int http_download(const char *path8, const char *part, long long expect, UpdProgress cb, void *user) {
  wchar_t wpath[1024], hdr[80]; int rc = UPD_NET;
  long long have = upd_file_size(part); if (have < 0) have = 0;
  if (!wide(path8, wpath, 1024)) return UPD_NET;
  HINTERNET ses = WinHttpOpen(L"Horizon Play", WINHTTP_ACCESS_TYPE_DEFAULT_PROXY, WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
  HINTERNET con = ses ? WinHttpConnect(ses, L"github.com", INTERNET_DEFAULT_HTTPS_PORT, 0) : NULL;
  HINTERNET req = con ? WinHttpOpenRequest(con, L"GET", wpath, NULL, WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES, WINHTTP_FLAG_SECURE) : NULL;
  FILE *out = NULL;
  if (req) {
    WinHttpSetTimeouts(ses, 15000, 15000, 30000, 30000);
    if (have > 0) swprintf(hdr, 80, L"Range: bytes=%lld-\r\n", have);
    if (WinHttpSendRequest(req, have > 0 ? hdr : WINHTTP_NO_ADDITIONAL_HEADERS, have > 0 ? (DWORD)-1L : 0, WINHTTP_NO_REQUEST_DATA, 0, 0, 0)
        && WinHttpReceiveResponse(req, NULL)) {
      DWORD code = 0, len = sizeof code;
      WinHttpQueryHeaders(req, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, WINHTTP_HEADER_NAME_BY_INDEX, &code, &len, WINHTTP_NO_HEADER_INDEX);
      if (code == 200 || code == 206) {
        wchar_t wp[2048];
        if (code == 200) have = 0;   /* the server sent it all again */
        if (wide(part, wp, 2048)) out = _wfopen(wp, have > 0 ? L"ab" : L"wb");
        static char buf[1 << 16]; DWORD n;
        rc = out ? UPD_OK : UPD_IO;
        while (out && WinHttpReadData(req, buf, sizeof buf, &n) && n) {
          if (fwrite(buf, 1, n, out) != n) { rc = UPD_NO_SPACE; break; }
          have += n;
          if (cb && cb(user, have, expect > 0 ? expect : 0)) { rc = UPD_CANCELLED; break; }
        }
        if (rc == UPD_OK && expect > 0 && have < expect) rc = UPD_NET;   /* cut short: the next try continues */
      }
    }
  }
  if (out) fclose(out);
  if (req) WinHttpCloseHandle(req);
  if (con) WinHttpCloseHandle(con);
  if (ses) WinHttpCloseHandle(ses);
  return rc;
}
#endif

int upd_fetch(const UpdSource *src, const char *tag, const char *asset, const char *dest, const char *sha256,
              long long size, UpdProgress cb, void *user) {
  char part[2100], hex[65];
  snprintf(part, sizeof part, "%s.part", dest);
  int rc = UPD_OK;
  if (sha256 && upd_file_size(dest) >= 0 && (size < 0 || upd_file_size(dest) == size)
      && upd_sha256_file(dest, hex, NULL, NULL) == UPD_OK && !strcmp(hex, sha256))
    return UPD_OK;   /* fetched and checked by an earlier try: no request */
  fetch_count++;
  SDL_Log("update: fetch %s", asset);
  if (src->folder[0]) {
    char from[2100];
    path_join(from, sizeof from, src->folder, asset);
    rc = copy_file(from, part, cb, user);
  } else {
    char path[512];
    if (tag && *tag) snprintf(path, sizeof path, "/%s/releases/download/%s/%s", src->repository, tag, asset);
    else snprintf(path, sizeof path, "/%s/releases/latest/download/%s", src->repository, asset);
    long long have = upd_file_size(part);
    if (size < 0 || have > size) upd_remove(part), have = 0;   /* an unknown or longer file: from the start */
    if (size >= 0 && have == size) rc = UPD_OK;               /* all there, only unchecked */
    else {
#ifdef _WIN32
      rc = http_download(path, part, size, cb, user);
#else
      char url[700]; CurlTick t = {part, size, cb, user};
      snprintf(url, sizeof url, "%s%s", src->base[0] ? src->base : "https://github.com", path);
      char *const argv[] = {"curl", "-L", "-f", "-sS", "-C", "-", "--retry", "2", "--connect-timeout", "20", "-o", (char *)part, url, NULL};
      rc = run_process(argv, curl_tick, &t);
      if (rc == UPD_IO || rc == UPD_UNSUPPORTED) rc = UPD_NET;
#endif
    }
  }
  if (rc != UPD_OK) { if (src->folder[0]) upd_remove(part); return rc; }   /* (a download keeps its .part to continue) */
  if (size >= 0 && upd_file_size(part) != size) { upd_remove(part); return UPD_BAD_HASH; }
  if (sha256) {
    if (upd_sha256_file(part, hex, NULL, NULL) != UPD_OK) return UPD_IO;
    if (strcmp(hex, sha256)) { upd_remove(part); return UPD_BAD_HASH; }
  }
  return upd_rename(part, dest) == 0 ? UPD_OK : UPD_IO;
}

/* ---- the chain of patches, shared by the job and the self-test ---- */
typedef struct {
  const UpdSource *src; const UpdManifest *m; const int *path; int count;
  const char *disc;          /* the disc to start from */
  const char *work;          /* a folder for the patches and the in-between discs */
  const char *final_new;     /* where the last disc is written */
  UpdProgress cb; void *user;
  void (*step)(void *user, int step, int edge);   /* a new stage begins */
  int commit;                /* each verified disc replaces `disc` at once (the job); else only the last is written to final_new */
  int *committed;            /* (commit) how many discs were put in place so far */
  char *reached;             /* (commit) the version of the disc now in place, 24 bytes */
} Chain;

/* the verified `next` becomes the disc: the old one is set aside, the new one renamed in, and only then the old one
 * deleted (so a crash leaves one of the two as the disc, never none) */
static int commit_disc(const char *disc, const char *next) {
  char old[2200];
  snprintf(old, sizeof old, "%s" OLD_EXT, disc);
  upd_remove(old);
  if (upd_rename(disc, old)) return UPD_IO;
  if (upd_rename(next, disc)) { upd_rename(old, disc); return UPD_IO; }
  upd_remove(old);
  return UPD_OK;
}

static int chain_run(const Chain *c) {
  char cur[2100], next[2100], patch[2100];
  snprintf(cur, sizeof cur, "%s", c->disc);
  for (int i = 0; i < c->count; i++) {
    const UpdEdge *e = &c->m->edges[c->path[i]];
    path_join(patch, sizeof patch, c->work, e->asset);
    if (c->step) c->step(c->user, US_DOWNLOAD, i);
    int rc = upd_fetch(c->src, e->tag, e->asset, patch, e->sha256, e->size, c->cb, c->user);
    if (rc) return rc;
    if (c->commit || i == c->count - 1) snprintf(next, sizeof next, "%s", c->final_new);
    else snprintf(next, sizeof next, "%s/step%d.bin", c->work, i + 1);
    if (c->step) c->step(c->user, US_APPLY, i);
    rc = upd_apply(cur, 0, -1, patch, next, e->to, c->cb, c->user);
    upd_remove(patch);   /* used (or useless) */
    if (c->commit) {
      if (rc) return rc;
      rc = commit_disc(c->disc, next);
      if (rc) { upd_remove(next); return rc; }
      disc_hex_size = -1;
      if (c->committed) (*c->committed)++;
      if (c->reached) snprintf(c->reached, 24, "%s", e->version);
      continue;   /* the next patch starts from the disc now in place */
    }
    if (i > 0) upd_remove(cur);   /* an in-between disc, its work done */
    if (rc) return rc;
    snprintf(cur, sizeof cur, "%s", next);
  }
  return UPD_OK;
}

/* ---- the job ---- */
static SDL_mutex *job_mutex;
static SDL_Thread *job_thread;
static UpdStatus job;
static struct {
  UpdSource src; char cue[1100], here[1100], platform[16], bin[1100], newdisc[1120], stage[1200], stage_root[1300];
  int stage_only, have_program, staged;
} jc;

static void job_set(int step, int edge, long long done, long long total) {
  SDL_LockMutex(job_mutex);
  job.step = step; job.edge = edge; job.done = done; job.total = total;
  SDL_UnlockMutex(job_mutex);
}
int upd_test_delay_ms;
static int job_progress(void *u, long long done, long long total) {
  (void)u;
  if (upd_test_delay_ms > 0) SDL_Delay((Uint32)upd_test_delay_ms);
  SDL_LockMutex(job_mutex);
  job.done = done; job.total = total;
  SDL_UnlockMutex(job_mutex);
  return cancel_flag;
}
static void job_step(void *u, int step, int edge) { (void)u; job_set(step, edge, 0, 0); }
static void job_fail_k(int code, const char *text, int kind, long long n1, long long n2, int prefix, const char *reached) {
  SDL_LockMutex(job_mutex);
  job.state = code == UPD_CANCELLED ? UJ_CANCELLED : UJ_FAILED;
  job.code = code;
  job.kind = kind; job.n1 = n1; job.n2 = n2; job.prefix = prefix;
  snprintf(job.reached, sizeof job.reached, "%s", reached ? reached : "");
  snprintf(job.text, sizeof job.text, "%s", text ? text : upd_error_text(code));
  SDL_UnlockMutex(job_mutex);
}
static void job_fail(int code, const char *text) { job_fail_k(code, text, UK_NONE, 0, 0, UP_NONE, NULL); }

static int cancel_tick(void *u) { (void)u; return cancel_flag; }

/* the program's archive unpacked with the system's tar (Windows 10 and macOS read zip with it, Linux tar.gz); the one
 * folder inside, when there is just one, is the root of the program's files */
typedef struct { char only[1024]; int n; } Roots;
static void root_entry(const char *name, void *u) { Roots *r = u; if (r->n++ == 0) snprintf(r->only, sizeof r->only, "%s", name); }

static int unpack_player(const char *archive, const char *stage, char *root, size_t rootn) {
  remove_tree(stage);
  if (make_dir(stage)) return UPD_IO;
  char *const argv[] = {"tar", "-xf", (char *)archive, "-C", (char *)stage, NULL};
  int rc = run_process(argv, cancel_tick, NULL);
  if (rc) return rc;
  Roots r = {{0}, 0};
  each_entry(stage, root_entry, &r);
  if (!r.n) return UPD_BAD_PATCH;
  snprintf(root, rootn, "%s", stage);
  if (r.n == 1) {
    char sub[1300]; path_join(sub, sizeof sub, stage, r.only);
    if (is_dir(sub)) snprintf(root, rootn, "%s", sub);
  }
  return UPD_OK;
}

static void dir_of(char *path) {   /* the folder holding path: cuts the last component (and a trailing slash first) */
  size_t n = strlen(path);
  while (n > 1 && (path[n - 1] == '/' || path[n - 1] == '\\')) path[--n] = 0;
  while (n > 0 && path[n - 1] != '/' && path[n - 1] != '\\') n--;
  if (n > 1) n--;
  path[n] = 0;
}

/* the manifest file read and parsed */
static int load_manifest(const char *mf, UpdManifest *m) {
  long long sz = upd_file_size(mf); char *text = sz > 0 && sz < (1 << 22) ? malloc((size_t)sz) : NULL;
  FILE *f = NULL;
#ifdef _WIN32
  wchar_t w[2048]; if (wide(mf, w, 2048)) f = _wfopen(w, L"rb");
#else
  f = fopen(mf, "rb");
#endif
  size_t got = text && f ? fread(text, 1, (size_t)sz, f) : 0;
  if (f) fclose(f);
  int rc = got == (size_t)sz && sz > 0 ? upd_manifest_parse(m, text, got) : UPD_BAD_MANIFEST;
  free(text);
  return rc;
}

/* the SHA-1 of the disc, kept for as long as the file is the same size (the disc only changes through the job, which
 * forgets it): the background download and the update both ask */
static int hash_disc(const char *bin, char hex[41], UpdProgress cb, void *user) {
  long long sz = upd_file_size(bin);
  if (sz > 0 && sz == disc_hex_size) { memcpy(hex, disc_hex, 41); return UPD_OK; }
  int rc = upd_sha1_file(bin, 0, -1, hex, cb, user);
  if (!rc) { memcpy(disc_hex, hex, 41); disc_hex_size = sz; }
  return rc;
}

/* removes from the work folder everything but the manifest and the files of the plan (and their .part): what an older
 * release's plan left */
typedef struct { const char *dir; char keep[24][140]; int n; } KeepCtx;
static void keep_add(KeepCtx *k, const char *name) {
  if (k->n + 2 > 24) return;
  snprintf(k->keep[k->n++], 140, "%s", name);
  snprintf(k->keep[k->n++], 140, "%s.part", name);
}
static void keep_entry(const char *name, void *u) {
  KeepCtx *k = u; char p[2300];
  for (int i = 0; i < k->n; i++) if (!strcmp(name, k->keep[i])) return;
  path_join(p, sizeof p, k->dir, name);
  if (is_dir(p)) remove_tree(p); else upd_remove(p);
}
static void purge_stale(const char *work, const UpdManifest *m, const int *path, int count, const UpdPlayer *pl) {
  KeepCtx k; k.dir = work; k.n = 0;
  keep_add(&k, "horizon-update.txt");
  for (int i = 0; i < count; i++) keep_add(&k, m->edges[path[i]].asset);
  if (pl) keep_add(&k, pl->asset);
  each_entry(work, keep_entry, &k);
}

static int bg_stage_ready(const char *tag);   /* below: the background download holds the plan of `tag`, all of it */

static int job_main(void *unused) {
  (void)unused;
  UpdManifest m; int path[16], rc, count;
  char work[1200], mf[1300], hex[41];
  memset(&m, 0, sizeof m);
  { char t[1200]; snprintf(t, sizeof t, "%s", jc.bin); dir_of(t); path_join(work, sizeof work, t, WORK_DIR); }
  if (make_dir(work)) { job_fail_k(UPD_IO, "cannot make a work folder beside the disc", UK_WORKDIR, 0, 0, UP_NONE, NULL); return 0; }
  job_set(US_PLAN, 0, 0, 0);
  path_join(mf, sizeof mf, work, "horizon-update.txt");
  int staged = jc.staged && load_manifest(mf, &m) == UPD_OK;   /* the background download holds the whole plan: no request */
  if (!staged) {
    upd_manifest_free(&m); memset(&m, 0, sizeof m);
    upd_remove(mf);   /* always the current list */
    rc = upd_fetch(&jc.src, jc.src.tag, "horizon-update.txt", mf, NULL, -1, job_progress, NULL);
    if (rc) { job_fail_k(rc, rc == UPD_NET ? "cannot reach the update server" : NULL, rc == UPD_NET ? UK_NET_SERVER : UK_NONE, 0, 0, UP_NONE, NULL); return 0; }
    rc = load_manifest(mf, &m);
    if (rc) { job_fail(rc, NULL); return 0; }
  }
  job_set(US_HASH, 0, 0, 0);
  rc = hash_disc(jc.bin, hex, job_progress, NULL);
  if (rc) { job_fail(rc, NULL); upd_manifest_free(&m); return 0; }
  count = upd_plan(&m, hex, path, 16);
  if (count < 0) { job_fail_k(UPD_NO_PATH, "this disc is not one an update can start from", UK_NOT_START, 0, 0, UP_NONE, NULL); upd_manifest_free(&m); return 0; }
  if (count == 0) { job_fail_k(UPD_NO_PATH, "this disc already is the latest", UK_LATEST, 0, 0, UP_NONE, NULL); upd_manifest_free(&m); return 0; }
  const UpdPlayer *pl = upd_manifest_player(&m, jc.platform);
  purge_stale(work, &m, path, count, pl);
  {
    /* one disc beyond the current one (each step replaces it), the biggest patch, the program archive three times;
     * what the background download already holds is on the disk and no longer needed */
    long long bin = upd_file_size(jc.bin), need = bin + (64LL << 20), free_ = upd_free_space(jc.bin), big = 0;
    for (int i = 0; i < count; i++) {
      char pp[2300]; path_join(pp, sizeof pp, work, m.edges[path[i]].asset);
      if (upd_file_size(pp) < 0 && m.edges[path[i]].size > big) big = m.edges[path[i]].size;
    }
    need += big;
    if (pl) { char pp[2300]; path_join(pp, sizeof pp, work, pl->asset); need += (upd_file_size(pp) < 0 ? 3 : 2) * pl->size; }
    if (free_ >= 0 && free_ < need) {
      char t[120]; snprintf(t, sizeof t, "not enough free space: %lld MB needed, %lld MB free", need >> 20, free_ >> 20);
      job_fail_k(UPD_NO_SPACE, t, UK_NO_SPACE_MB, need >> 20, free_ >> 20, UP_NONE, NULL); upd_manifest_free(&m); return 0;
    }
  }
  int committed = 0; char reached[24] = "";
  Chain c = {&jc.src, &m, path, count, jc.bin, work, jc.newdisc, job_progress, NULL, job_step, 1, &committed, reached};
  job_set(US_DOWNLOAD, 0, 0, 0);
  SDL_LockMutex(job_mutex); job.edges = count; SDL_UnlockMutex(job_mutex);
  rc = chain_run(&c);
  if (rc) {
    upd_remove(jc.newdisc);
    char t[160];   /* the discs already put in place stay: the player is playable on the last one */
    if (committed) snprintf(t, sizeof t, "stopped at version %s. %s", reached, upd_error_text(rc));
    else snprintf(t, sizeof t, "%s", upd_error_text(rc));
    job_fail_k(rc, rc == UPD_CANCELLED && !committed ? NULL : t, UK_NONE, 0, 0, committed ? UP_STOPPED : UP_NONE, reached); upd_manifest_free(&m); return 0;
  }
  jc.have_program = 0;
  if (pl) {
    char arch[1300];
    job_set(US_PROGRAM, 0, 0, 0);
    path_join(arch, sizeof arch, work, pl->asset);
    rc = upd_fetch(&jc.src, m.edges[path[count - 1]].tag, pl->asset, arch, pl->sha256, pl->size, job_progress, NULL);
    if (!rc) rc = unpack_player(arch, jc.stage, jc.stage_root, sizeof jc.stage_root);
    upd_remove(arch);
    if (rc) {
      remove_tree(jc.stage);
      char t[160]; snprintf(t, sizeof t, "the disc is at version %s. %s", reached, upd_error_text(rc));
      job_fail_k(rc, rc == UPD_CANCELLED ? NULL : t, UK_NONE, 0, 0, UP_DISC_AT, reached); upd_manifest_free(&m); return 0;
    }
    jc.have_program = 1;
  }
  upd_manifest_free(&m);
  SDL_LockMutex(job_mutex); job.state = UJ_READY; SDL_UnlockMutex(job_mutex);
  return 0;
}

int upd_job_start(const UpdSource *src, const char *cue, const char *here, const char *platform, int stage_only) {
  if (!job_mutex) job_mutex = SDL_CreateMutex();
  SDL_LockMutex(job_mutex);
  int busy = job.state == UJ_RUNNING;
  SDL_UnlockMutex(job_mutex);
  if (busy) return -1;
  if (job_thread) { SDL_WaitThread(job_thread, NULL); job_thread = NULL; }
  int staged = bg_stage_ready(src->tag);
  upd_bg_stop();   /* a download still going is stopped: the update fetches what is missing (its .part files continue) */
  memset(&jc, 0, sizeof jc);
  jc.src = *src; jc.stage_only = stage_only; jc.staged = staged;
  snprintf(jc.cue, sizeof jc.cue, "%s", cue);
  snprintf(jc.here, sizeof jc.here, "%s", here);
  snprintf(jc.platform, sizeof jc.platform, "%s", platform);
  memset(&job, 0, sizeof job);
  cancel_flag = 0;
  job.state = UJ_RUNNING;
  job.stage_only = stage_only;
  if (upd_cue_bin(cue, jc.bin, sizeof jc.bin) || upd_file_size(jc.bin) <= 0) { job_fail_k(UPD_IO, "cannot find this disc's file", UK_DISCFILE, 0, 0, UP_NONE, NULL); return -1; }
  snprintf(jc.newdisc, sizeof jc.newdisc, "%s.new", jc.bin);
  { char h[1200]; snprintf(h, sizeof h, "%s", here); size_t n = strlen(h);
    while (n > 1 && (h[n - 1] == '/' || h[n - 1] == '\\')) h[--n] = 0;
    path_join(jc.stage, sizeof jc.stage, h, WORK_DIR "-stage"); }
  job_thread = SDL_CreateThread(job_main, "update", NULL);
  if (!job_thread) { job_fail(UPD_UNSUPPORTED, NULL); return -1; }
  return 0;
}

void upd_job_status(UpdStatus *out) {
  if (!job_mutex) { memset(out, 0, sizeof *out); return; }
  SDL_LockMutex(job_mutex);
  *out = job;
  SDL_UnlockMutex(job_mutex);
}
void upd_job_cancel(void) { cancel_flag = 1; }

/* ---- the background pre-download ---- */
static SDL_mutex *bg_mutex;
static SDL_Thread *bg_thread;
static UpdBgStatus bg;
static volatile int bg_cancel;
static struct { UpdSource src; char bin[1100], platform[16]; } bgc;

static void bg_progress_set(long long done, long long total) {
  SDL_LockMutex(bg_mutex); bg.done = done; bg.total = total; SDL_UnlockMutex(bg_mutex);
}
static long long bg_base, bg_total;   /* bytes of the files done, and of the whole plan */
static int bg_progress(void *u, long long done, long long total) {
  (void)u; (void)total;
  if (upd_test_delay_ms > 0) SDL_Delay((Uint32)upd_test_delay_ms);
  else SDL_Delay(1);   /* a hash block or a copy block, then a breath: the game's frames come first */
  bg_progress_set(bg_base + done, bg_total);
  return bg_cancel;
}
static int bg_quiet(void *u, long long done, long long total) {   /* the manifest and the disc's hash: a breath, no progress */
  (void)u; (void)done; (void)total;
  SDL_Delay(1);
  return bg_cancel;
}
static void bg_end(int state, int code) {
  SDL_LockMutex(bg_mutex); bg.state = state; bg.code = code; SDL_UnlockMutex(bg_mutex);
  SDL_Log("update: background download %s (%d)", state == UB_READY ? "ready" : state == UB_FAILED ? "stopped" : "idle", code);
}

/* one file, checked as it completes; a wrong hash is asked for once more from the start */
static int bg_get(const char *tag, const char *asset, const char *dest, const char *sha, long long size) {
  int rc = UPD_OK;
  for (int tries = 0; tries < 2; tries++) {
    rc = upd_fetch(&bgc.src, tag, asset, dest, sha, size, bg_progress, NULL);
    if (rc != UPD_BAD_HASH) break;
  }
  if (rc == UPD_OK) bg_base += size;
  return rc;
}

static int bg_main(void *unused) {
  (void)unused;
  SDL_SetThreadPriority(SDL_THREAD_PRIORITY_LOW);
  run_nice = 10;
  UpdManifest m; int path[16], count, rc; char work[1200], mf[1300], hex[41];
  memset(&m, 0, sizeof m);
  { char t[1200]; snprintf(t, sizeof t, "%s", bgc.bin); dir_of(t); path_join(work, sizeof work, t, WORK_DIR); }
  if (make_dir(work)) { bg_end(UB_FAILED, UPD_IO); run_nice = 0; return 0; }
  path_join(mf, sizeof mf, work, "horizon-update.txt");
  bg_base = bg_total = 0;
  rc = upd_fetch(&bgc.src, bgc.src.tag, "horizon-update.txt", mf, NULL, -1, bg_quiet, NULL);
  if (!rc) rc = load_manifest(mf, &m);
  if (!rc) rc = hash_disc(bgc.bin, hex, bg_quiet, NULL);
  if (rc) { bg_end(rc == UPD_CANCELLED ? UB_IDLE : UB_FAILED, rc); goto out; }
  count = upd_plan(&m, hex, path, 16);
  if (count <= 0) { bg_end(UB_FAILED, UPD_NO_PATH); goto out; }
  const UpdPlayer *pl = upd_manifest_player(&m, bgc.platform);
  {
    long long need = 64LL << 20, free_ = upd_free_space(bgc.bin);
    for (int i = 0; i < count; i++) bg_total += m.edges[path[i]].size;
    if (pl) bg_total += pl->size;
    /* the same check the update makes, before any download: a disc beyond the current one, the patches kept, the
     * program archive three times */
    need += upd_file_size(bgc.bin) + bg_total + (pl ? 2 * pl->size : 0);
    if (free_ >= 0 && free_ < need) { bg_end(UB_FAILED, UPD_NO_SPACE); goto out; }
  }
  purge_stale(work, &m, path, count, pl);
  bg_progress_set(0, bg_total);
  for (int i = 0; i < count && !rc; i++) {
    const UpdEdge *e = &m.edges[path[i]]; char dest[2300];
    path_join(dest, sizeof dest, work, e->asset);
    rc = bg_get(e->tag, e->asset, dest, e->sha256, e->size);
  }
  if (!rc && pl) {
    char dest[2300]; path_join(dest, sizeof dest, work, pl->asset);
    rc = bg_get(m.edges[path[count - 1]].tag, pl->asset, dest, pl->sha256, pl->size);
  }
  if (rc == UPD_CANCELLED) bg_end(UB_IDLE, rc);
  else if (rc) bg_end(UB_FAILED, rc);
  else { bg_progress_set(bg_total, bg_total); bg_end(UB_READY, 0); }
out:
  upd_manifest_free(&m);
  run_nice = 0;
  return 0;
}

int upd_bg_start(const UpdSource *src, const char *cue, const char *platform) {
  if (!bg_mutex) bg_mutex = SDL_CreateMutex();
  upd_bg_stop();
  UpdStatus js; upd_job_status(&js);
  if (js.state == UJ_RUNNING) return -1;   /* an update in progress does its own downloading */
  memset(&bgc, 0, sizeof bgc);
  bgc.src = *src;
  snprintf(bgc.platform, sizeof bgc.platform, "%s", platform);
  if (upd_cue_bin(cue, bgc.bin, sizeof bgc.bin) || upd_file_size(bgc.bin) <= 0) return -1;
  SDL_LockMutex(bg_mutex);
  memset(&bg, 0, sizeof bg);
  bg.state = UB_RUNNING;
  snprintf(bg.tag, sizeof bg.tag, "%s", src->tag);
  SDL_UnlockMutex(bg_mutex);
  bg_cancel = 0;
  bg_thread = SDL_CreateThread(bg_main, "update-bg", NULL);
  if (!bg_thread) { bg_end(UB_FAILED, UPD_UNSUPPORTED); return -1; }
  return 0;
}
void upd_bg_status(UpdBgStatus *out) {
  if (!bg_mutex) { memset(out, 0, sizeof *out); return; }
  SDL_LockMutex(bg_mutex); *out = bg; SDL_UnlockMutex(bg_mutex);
  out->requests = fetch_count;
}
void upd_bg_stop(void) {
  if (!bg_thread) return;
  bg_cancel = 1;
  SDL_WaitThread(bg_thread, NULL);
  bg_thread = NULL;
  bg_cancel = 0;
}
static int bg_stage_ready(const char *tag) {
  if (!bg_mutex) return 0;
  SDL_LockMutex(bg_mutex);
  int ok = bg.state == UB_READY && !strcmp(bg.tag, tag ? tag : "");
  SDL_UnlockMutex(bg_mutex);
  return ok;
}

/* ---- the swap ---- */
typedef struct { const char *src, *dst; int fails; } SwapCtx;
static int is_link(const char *p) {
#ifdef _WIN32
  (void)p; return 0;
#else
  struct stat st;
  return lstat(p, &st) == 0 && S_ISLNK(st.st_mode);
#endif
}
static void swap_entry(const char *name, void *u) {
  SwapCtx *c = u; char s[2100], d[2100];
  path_join(s, sizeof s, c->src, name); path_join(d, sizeof d, c->dst, name);
  if (is_dir(s) && !is_link(s)) {
    SwapCtx sub = {s, d, 0};
    if (make_dir(d)) { c->fails++; return; }
    each_entry(s, swap_entry, &sub);
    c->fails += sub.fails;
    return;
  }
  if (upd_rename(s, d) == 0) return;   /* (a running program's file is replaced as it is on Linux and macOS) */
  /* Windows: the running program and the loaded core cannot be overwritten but can be renamed; the next start
   * removes what was moved aside */
  char old[2200]; snprintf(old, sizeof old, "%s" OLD_EXT, d);
  upd_remove(old);
  if (upd_rename(d, old) == 0 && upd_rename(s, d) == 0) return;
  c->fails++;
}

static int do_install(const char *stage_root, const char *stage_dir, const char *program_dir, const char *new_disc,
                      const char *disc, int resign, char *msg, size_t n) {
  char old[1300];
  snprintf(old, sizeof old, "%s" OLD_EXT, disc);
  if (new_disc) {   /* (the updater's job puts each disc in place itself; this is the swap self-test) */
    upd_remove(old);
    if (upd_rename(disc, old)) { snprintf(msg, n, "cannot replace the disc (is it open elsewhere?)"); return UPD_IO; }
    if (upd_rename(new_disc, disc)) { upd_rename(old, disc); snprintf(msg, n, "cannot put the new disc in place"); return UPD_IO; }
  }
  int fails = 0;
  if (stage_root) {
    SwapCtx c = {stage_root, program_dir, 0};
    each_entry(stage_root, swap_entry, &c);
    fails = c.fails;
    remove_tree(stage_dir);
  }
  if (resign) {   /* the macOS bundle: its seal covers the disc, so the old disc goes first; then signed ad hoc again */
    upd_remove(old);
    char *const argv[] = {"codesign", "--force", "--deep", "-s", "-", (char *)program_dir, NULL};
    if (run_process(argv, NULL, NULL)) SDL_Log("update: codesign failed");
  }
  if (fails) { snprintf(msg, n, "%d program files could not be replaced", fails); return UPD_IO; }
  snprintf(msg, n, "installed");
  return UPD_OK;
}

static int program_exe(char *out, size_t n) {   /* what to start again, and where the program's folder is */
  char dir[1200]; snprintf(dir, sizeof dir, "%s", jc.here);
  size_t l = strlen(dir);
  while (l > 1 && (dir[l - 1] == '/' || dir[l - 1] == '\\')) dir[--l] = 0;
  if (!strcmp(jc.platform, "macos")) { dir_of(dir); dir_of(dir); snprintf(out, n, "%s", dir); return 0; }   /* Contents/Resources -> the .app */
  path_join(out, n, dir, !strcmp(jc.platform, "windows") ? "horizon-play.exe" : "horizon-play");
  return 0;
}

int upd_install(char *msg, size_t n) {
  char dir[1200];
  snprintf(dir, sizeof dir, "%s", jc.here);
  size_t l = strlen(dir);
  while (l > 1 && (dir[l - 1] == '/' || dir[l - 1] == '\\')) dir[--l] = 0;
  int mac = !strcmp(jc.platform, "macos");
  if (mac) { dir_of(dir); dir_of(dir); }
  return do_install(jc.have_program ? jc.stage_root : NULL, jc.stage, dir, NULL, jc.bin, mac, msg, n);
}

int upd_restart(const char *cue) {
  char exe[1300];
  program_exe(exe, sizeof exe);
#ifdef _WIN32
  wchar_t cmd[4096], w[1300], c[1300];
  STARTUPINFOW si = {sizeof si}; PROCESS_INFORMATION pi;
  if (!wide(exe, w, 1300) || !wide(cue, c, 1300)) return -1;
  swprintf(cmd, 4096, L"\"%ls\" \"%ls\"", w, c);
  if (!CreateProcessW(w, cmd, NULL, NULL, FALSE, DETACHED_PROCESS, NULL, NULL, &si, &pi)) return -1;
  CloseHandle(pi.hProcess); CloseHandle(pi.hThread);
  return 0;
#else
  pid_t pid = fork();
  if (pid < 0) return -1;
  if (pid == 0) {
    setsid();
    if (!strcmp(jc.platform, "macos")) {
      sleep(1);   /* the old program has quit by then */
      execlp("open", "open", "-n", exe, "--args", cue, (char *)NULL);
    } else execl(exe, exe, cue, (char *)NULL);
    _exit(127);
  }
  return 0;
#endif
}

/* ---- what an update leaves behind ---- */
typedef struct { const char *dir; int depth; } SweepCtx;
static void sweep_entry(const char *name, void *u) {
  SweepCtx *c = u; char p[2100];
  size_t l = strlen(name), e = strlen(OLD_EXT);
  path_join(p, sizeof p, c->dir, name);
  if (l > e && !strcmp(name + l - e, OLD_EXT)) { if (is_dir(p)) remove_tree(p); else upd_remove(p); return; }
  if (c->depth < 3 && name[0] != '.' && is_dir(p) && !is_link(p)) {
    SweepCtx sub = {p, c->depth + 1};
    each_entry(p, sweep_entry, &sub);
  }
}
void upd_cleanup_old(const char *here) {
  SweepCtx c = {here, 0};
  each_entry(here, sweep_entry, &c);
}

/* ---- the tests that need no network ---- */
static int test_progress(void *u, long long done, long long total) {
  static int last = -1;
  (void)u;
  if (total > 0 && done * 10 / total != last) { last = (int)(done * 10 / total); printf("  %lld / %lld bytes\n", done, total); }
  return 0;
}

int upd_selftest(const char *manifest, const char *dir, const char *old_disc, const char *out_disc) {
  UpdManifest m; int path[16], rc;
  char hex[41], work[1300], fin[1300];
  FILE *f = fopen(manifest, "rb");
  long long sz = upd_file_size(manifest);
  char *text = sz > 0 ? malloc((size_t)sz) : NULL;
  size_t got = f && text ? fread(text, 1, (size_t)sz, f) : 0;
  if (f) fclose(f);
  rc = got == (size_t)sz && sz > 0 ? upd_manifest_parse(&m, text, got) : UPD_BAD_MANIFEST;
  free(text);
  if (rc) { fprintf(stderr, "update-selftest: bad manifest (%s)\n", upd_error_text(rc)); return 2; }
  rc = upd_sha1_file(old_disc, 0, -1, hex, NULL, NULL);
  if (rc) { fprintf(stderr, "update-selftest: cannot read %s\n", old_disc); return 2; }
  int count = upd_plan(&m, hex, path, 16);
  printf("disc %s, latest %s, %d edges: ", hex, m.latest, m.n_edges);
  if (count < 0) { printf("no path\n"); return 3; }
  printf("%d step(s)\n", count);
  if (count == 0) return 0;
  snprintf(work, sizeof work, "%s.work", out_disc);
  snprintf(fin, sizeof fin, "%s.new", out_disc);
  make_dir(work);
  UpdSource src; memset(&src, 0, sizeof src);
  snprintf(src.folder, sizeof src.folder, "%s", dir);
  Chain c = {&src, &m, path, count, old_disc, work, fin, test_progress, NULL, NULL};
  rc = chain_run(&c);
  remove_tree(work);
  if (rc) { fprintf(stderr, "update-selftest: %s\n", upd_error_text(rc)); return 2; }
  if (upd_rename(fin, out_disc)) { fprintf(stderr, "update-selftest: cannot write %s\n", out_disc); return 2; }
  printf("update-selftest: ok, %s is the disc of %s\n", out_disc, m.latest);
  upd_manifest_free(&m);
  return 0;
}

/* the committing chain on a disc in place (what the job does), with the peak of the bytes in the disc's folder */
typedef struct { const char *dir; long long peak, sum; } PeakCtx;
static void peak_entry(const char *name, void *u) {
  PeakCtx *p = u; char f[2300]; path_join(f, sizeof f, p->dir, name);
  long long s = upd_file_size(f);
  if (s > 0) p->sum += s;
}
static int peak_progress(void *u, long long done, long long total) {
  PeakCtx *p = u; (void)done; (void)total;
  p->sum = 0; each_entry(p->dir, peak_entry, p);
  if (p->sum > p->peak) p->peak = p->sum;
  return 0;
}
int upd_selftest_commit(const char *manifest, const char *dir, const char *disc) {
  UpdManifest m; int path[16], rc;
  char hex[41], folder[1300], work[1300], fin[1300];
  FILE *f = fopen(manifest, "rb");
  long long sz = upd_file_size(manifest);
  char *text = sz > 0 ? malloc((size_t)sz) : NULL;
  size_t got = f && text ? fread(text, 1, (size_t)sz, f) : 0;
  if (f) fclose(f);
  rc = got == (size_t)sz && sz > 0 ? upd_manifest_parse(&m, text, got) : UPD_BAD_MANIFEST;
  free(text);
  if (rc) { fprintf(stderr, "update-selftest: bad manifest\n"); return 2; }
  rc = upd_sha1_file(disc, 0, -1, hex, NULL, NULL);
  if (rc) { fprintf(stderr, "update-selftest: cannot read %s\n", disc); return 2; }
  int count = upd_plan(&m, hex, path, 16);
  if (count < 0) { printf("no path\n"); return 3; }
  printf("%d step(s)\n", count);
  if (count == 0) return 0;
  snprintf(folder, sizeof folder, "%s", disc); dir_of(folder);
  snprintf(work, sizeof work, "%s.work", disc);
  snprintf(fin, sizeof fin, "%s.new", disc);
  make_dir(work);
  UpdSource src; memset(&src, 0, sizeof src);
  snprintf(src.folder, sizeof src.folder, "%s", dir);
  PeakCtx pk = {folder, 0, 0};
  int committed = 0; char reached[24] = "";
  Chain c = {&src, &m, path, count, disc, work, fin, peak_progress, &pk, NULL, 1, &committed, reached};
  rc = chain_run(&c);
  remove_tree(work); upd_remove(fin);
  printf("committed %d, reached %s, peak %lld, disc %lld\n", committed, reached, pk.peak, upd_file_size(disc));
  upd_manifest_free(&m);
  if (rc) { fprintf(stderr, "update-selftest: %s\n", upd_error_text(rc)); return 2; }
  return 0;
}

int upd_swap_selftest(const char *stage, const char *install, const char *new_disc, const char *disc) {
  char msg[200];
  int rc = do_install(stage, stage, install, new_disc, disc, 0, msg, sizeof msg);
  printf("update-swap-selftest: %s\n", msg);
  return rc ? 2 : 0;
}
