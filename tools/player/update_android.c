/* Horizon Play's updater for Android: the JNI side of com.dw1horizon.play.Updater (docs/player.md "Updating in place").
 * Java does the network, the screen and the installer; this does the work that needs C: the hashes, the manifest and
 * the path planner, and the patch apply (update.c) with the old disc read in place, from a file or from inside the APK.
 * It is its own library (libhorizonupd.so), loaded by Updater.java in the app's main process: the game (libmain.so)
 * runs in another one. Progress is polled from Java (progress()), and cancel() stops the work at its next report.
 */
#include <jni.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "update.h"

static volatile long long g_done, g_total;
static volatile int g_cancel;

static int on_progress(void *user, long long done, long long total) {
  (void)user;
  g_done = done; g_total = total;
  return g_cancel;
}

/* a Java string as UTF-8 (the caller releases it with put) */
static const char *get(JNIEnv *env, jstring s) { return s ? (*env)->GetStringUTFChars(env, s, NULL) : NULL; }
static void put(JNIEnv *env, jstring s, const char *c) { if (s && c) (*env)->ReleaseStringUTFChars(env, s, c); }

static jstring err_string(JNIEnv *env, int code) {
  char b[24];
  snprintf(b, sizeof b, "ERR %d", code);
  return (*env)->NewStringUTF(env, b);
}

JNIEXPORT void JNICALL Java_com_dw1horizon_play_Updater_reset(JNIEnv *env, jclass cls) {
  (void)env; (void)cls;
  g_done = g_total = 0; g_cancel = 0;
}

JNIEXPORT void JNICALL Java_com_dw1horizon_play_Updater_cancel(JNIEnv *env, jclass cls) {
  (void)env; (void)cls;
  g_cancel = 1;
}

/* {done, total} of the work in progress (total 0: unknown) */
JNIEXPORT jlongArray JNICALL Java_com_dw1horizon_play_Updater_progress(JNIEnv *env, jclass cls) {
  (void)cls;
  jlong v[2] = {g_done, g_total};
  jlongArray a = (*env)->NewLongArray(env, 2);
  if (a) (*env)->SetLongArrayRegion(env, a, 0, 2, v);
  return a;
}

JNIEXPORT jstring JNICALL Java_com_dw1horizon_play_Updater_errorText(JNIEnv *env, jclass cls, jint code) {
  (void)cls;
  return (*env)->NewStringUTF(env, upd_error_text(code));
}

JNIEXPORT jlong JNICALL Java_com_dw1horizon_play_Updater_fileSize(JNIEnv *env, jclass cls, jstring path) {
  (void)cls;
  const char *p = get(env, path);
  long long n = p ? upd_file_size(p) : -1;
  put(env, path, p);
  return n;
}

/* the SHA-1 of `size` bytes of `path` from `off` (size < 0: to the end): 40 hex digits, or "ERR code" */
JNIEXPORT jstring JNICALL Java_com_dw1horizon_play_Updater_sha1(JNIEnv *env, jclass cls, jstring path, jlong off, jlong size) {
  (void)cls;
  char hex[41]; const char *p = get(env, path);
  int rc = p ? upd_sha1_file(p, off, size, hex, on_progress, NULL) : UPD_IO;
  put(env, path, p);
  return rc ? err_string(env, rc) : (*env)->NewStringUTF(env, hex);
}

/* the SHA-256 of a file: 64 hex digits, or "ERR code" */
JNIEXPORT jstring JNICALL Java_com_dw1horizon_play_Updater_sha256(JNIEnv *env, jclass cls, jstring path) {
  (void)cls;
  char hex[65]; const char *p = get(env, path);
  int rc = p ? upd_sha256_file(p, hex, on_progress, NULL) : UPD_IO;
  put(env, path, p);
  return rc ? err_string(env, rc) : (*env)->NewStringUTF(env, hex);
}

/* The way from the disc with SHA-1 `from` to the latest release, as text, one line each:
 *   latest X.Y.Z
 *   edge FROM TO VERSION ASSET SIZE SHA256 TAG      (the patches to apply, in order; none: the disc is the latest)
 *   player ASSET SIZE SHA256                        (the Android template of the latest release, if the list has one)
 * or "ERR code" (UPD_NO_PATH when no chain exists, UPD_BAD_MANIFEST when the list is damaged). */
JNIEXPORT jstring JNICALL Java_com_dw1horizon_play_Updater_plan(JNIEnv *env, jclass cls, jstring manifest, jstring from) {
  (void)cls;
  const char *m = get(env, manifest), *f = get(env, from);
  jstring result;
  UpdManifest mf; int path[64], n, rc;
  if (!m || !f) { put(env, manifest, m); put(env, from, f); return err_string(env, UPD_IO); }
  rc = upd_manifest_parse(&mf, m, strlen(m));
  if (rc) { result = err_string(env, rc); goto out; }
  n = upd_plan(&mf, f, path, 64);
  if (n < 0) { upd_manifest_free(&mf); result = err_string(env, UPD_NO_PATH); goto out; }
  {
    size_t cap = 512 + (size_t)n * 512;
    char *text = malloc(cap);
    if (!text) { upd_manifest_free(&mf); result = err_string(env, UPD_IO); goto out; }
    size_t k = (size_t)snprintf(text, cap, "latest %s\n", mf.latest);
    for (int i = 0; i < n; i++) {
      const UpdEdge *e = &mf.edges[path[i]];
      k += (size_t)snprintf(text + k, cap - k, "edge %s %s %s %s %lld %s %s\n", e->from, e->to, e->version, e->asset,
                            e->size, e->sha256, e->tag);
    }
    const UpdPlayer *p = upd_manifest_player(&mf, "android");
    if (p) snprintf(text + k, cap - k, "player %s %lld %s\n", p->asset, p->size, p->sha256);
    upd_manifest_free(&mf);
    result = (*env)->NewStringUTF(env, text);
    free(text);
  }
out:
  put(env, manifest, m); put(env, from, f);
  return result;
}

/* Applies a patch: old disc (a file, or `size` bytes of it from `off`: the APK's embedded disc) + patch -> a new file,
 * kept only when its SHA-1 is `want`. Returns UPD_OK (0) or an UPD_ code. */
JNIEXPORT jint JNICALL Java_com_dw1horizon_play_Updater_apply(JNIEnv *env, jclass cls, jstring old, jlong off, jlong size,
                                                              jstring patch, jstring out, jstring want) {
  (void)cls;
  const char *o = get(env, old), *p = get(env, patch), *n = get(env, out), *w = get(env, want);
  int rc = o && p && n && w ? upd_apply(o, off, size, p, n, w, on_progress, NULL) : UPD_IO;
  put(env, old, o); put(env, patch, p); put(env, out, n); put(env, want, w);
  return rc;
}

/* free bytes on the volume holding `path` */
JNIEXPORT jlong JNICALL Java_com_dw1horizon_play_Updater_freeSpace(JNIEnv *env, jclass cls, jstring path) {
  (void)cls;
  const char *p = get(env, path);
  long long n = p ? upd_free_space(p) : -1;
  put(env, path, p);
  return n;
}
