package com.dw1horizon.play;

/**
 * The native half of the in-place update (tools/player/update.c and update_android.c, libhorizonupd.so): hashes, the
 * manifest's path planner and the patch apply. It lives in the app's main process (UpdateActivity); the game's own
 * process does not load it. Work reports its progress to a counter that progress() reads, and cancel() stops it at
 * its next report. A function that returns text answers "ERR n" when it fails (n is an UPD_ code, errorText(n) says it).
 */
final class Updater {
    static final int OK = 0, CANCELLED = 1, IO = 2, BAD_HASH = 3, BAD_PATCH = 4, NO_SPACE = 5, NO_PATH = 6;

    private static boolean loaded;

    /** Loads the library; false when this device cannot (the update is then not offered). */
    static synchronized boolean load() {
        if (!loaded) {
            try {
                System.loadLibrary("horizonupd");
                loaded = true;
            } catch (UnsatisfiedLinkError e) {
                return false;
            }
        }
        return true;
    }

    static native void reset();
    static native void cancel();
    /** {done, total} of the work in progress (total 0: unknown). */
    static native long[] progress();
    static native String errorText(int code);
    static native long fileSize(String path);
    static native long freeSpace(String path);
    /** SHA-1 of `size` bytes of the file from `off` (size < 0: to its end). */
    static native String sha1(String path, long off, long size);
    static native String sha256(String path);
    /** The patches from the disc `fromSha1` to the latest release, see update_android.c. */
    static native String plan(String manifest, String fromSha1);
    /** old disc (or `size` bytes of a file from `off`) + patch -> a new file, kept when its SHA-1 is `want`. */
    static native int apply(String oldPath, long off, long size, String patch, String out, String want);

    static boolean failed(String s) { return s == null || s.startsWith("ERR "); }

    static int code(String s) {
        try {
            return s != null && s.startsWith("ERR ") ? Integer.parseInt(s.substring(4).trim()) : IO;
        } catch (NumberFormatException e) {
            return IO;
        }
    }

    private Updater() {}
}
