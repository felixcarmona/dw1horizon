package com.dw1horizon.play;

import android.content.Context;
import android.os.Process;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.Scanner;
import java.util.regex.Pattern;

/**
 * AUTO UPDATE (docs/player.md): while the game runs, a newer release found by HorizonActivity.checkVersion is
 * downloaded in the background, into the folder UpdateActivity uses (UpdateProvider.dir), so that accepting the notice
 * only applies it. One low-priority thread (in the game's process) reads the manifest, plans the patches from the
 * disc the player has, checks the space and downloads each patch and the app, resuming `.part` files and checking
 * every file's SHA-256 as it completes. When everything is there `ready.txt` names the release and the game's notice
 * offers UPDATE READY (HorizonActivity.updateReady). The setting is the game's own: `auto_update N` in settings.txt
 * of the saves folder, read again every second, so switching it off stops the download at once.
 *
 * UpdateActivity (the main process) reuses what is here: its download() skips a file that is present and verified,
 * and fetches it again when it is missing or wrong, so a damaged cache only costs the download it would have made.
 */
final class BackgroundUpdate {
    private static final String READY = "ready.txt", MANIFEST = "horizon-update.txt", DISC_HASH = "disc-sha1.txt";
    private static final int DONE = 0, REPLAN = 1, STOPPED = 2, FAILED = 3;
    private static Thread worker;
    private static volatile boolean suspended;
    private static long lastSettingsCheck;
    private static boolean lastSetting = true;

    private static final class Edge {
        String asset, sha256, tag;
        long size;
    }

    private BackgroundUpdate() {}

    /** the worker starts (once): it looks every few seconds whether a newer release is found and wanted */
    static synchronized void start(final Context ctx) {
        suspended = false;
        if (worker != null && worker.isAlive()) return;
        final Context c = ctx.getApplicationContext();
        worker = new Thread(new Runnable() {
            public void run() {
                Process.setThreadPriority(Process.THREAD_PRIORITY_BACKGROUND);
                loop(c);
            }
        }, "update-bg");
        worker.setDaemon(true);
        worker.start();
    }

    /** the update screen takes over (or the game ends): no download goes on beside it */
    static void suspend() { suspended = true; }

    /** UpdateActivity has put the release in place: what was ready is used up */
    static void consumed(Context c) {
        File dir = UpdateProvider.dir(c);
        new File(dir, READY).delete();
        new File(dir, MANIFEST).delete();
        HorizonActivity.updateReady = false;
        HorizonActivity.updatePercent = -1;
    }

    /** the manifest of a download that finished, or null: UpdateActivity then makes no request for it */
    static String readyManifest(Context c) {
        try {
            File dir = UpdateProvider.dir(c);
            String latest = readText(new File(dir, READY)).trim();
            String text = readText(new File(dir, MANIFEST));
            if (latest.isEmpty() || !Pattern.compile("(?m)^latest\\s+" + Pattern.quote(latest) + "\\s*$").matcher(text).find())
                return null;
            return text;
        } catch (IOException e) {
            return null;
        }
    }

    // ---- the settings ----

    /** AUTO UPDATE in settings.txt (default yes), re-read at most once a second */
    private static boolean autoOn(Context c) {
        long now = System.currentTimeMillis();
        if (now - lastSettingsCheck < 1000) return lastSetting;
        lastSettingsCheck = now;
        boolean on = true;
        try (Scanner s = new Scanner(new File(new File(LauncherActivity.dataDir(c), "saves"), "settings.txt"), "UTF-8")) {
            while (s.hasNextLine()) {
                String[] t = s.nextLine().trim().split("\\s+");
                if (t.length == 2 && t[0].equals("auto_update")) on = !t[1].equals("0");
            }
        } catch (IOException e) {
            // no settings yet: the default
        }
        lastSetting = on;
        return on;
    }

    // ---- the worker ----

    private static void loop(Context c) {
        String failedTag = "", doneTag = "";
        long retryAt = 0;
        boolean first = true;
        while (true) {
            try {
                Thread.sleep(first ? 4000 : 10000);
            } catch (InterruptedException e) {
                return;
            }
            first = false;
            if (suspended) continue;
            String tag = HorizonActivity.newVersion;
            if (!autoOn(c)) {
                if (!HorizonActivity.updateReady) HorizonActivity.updatePercent = -1;
                continue;
            }
            if (tag == null || tag.isEmpty()) continue;
            if (tag.equals(doneTag) && HorizonActivity.updateReady) continue;
            if (tag.equals(failedTag) && System.currentTimeMillis() < retryAt) continue;
            int rc;
            try {
                rc = run(c, tag);
            } catch (Throwable e) {
                android.util.Log.w("HorizonPlay", "background update: " + e);
                rc = FAILED;
            }
            if (rc == DONE) { doneTag = tag; failedTag = ""; }
            else if (rc == FAILED) { failedTag = tag; retryAt = System.currentTimeMillis() + 30 * 60 * 1000L; }
            if (rc == REPLAN) { doneTag = ""; first = true; }
            if (rc == STOPPED && !autoOn(c) && !HorizonActivity.updateReady) HorizonActivity.updatePercent = -1;
        }
    }

    /** does this run still make sense: wanted, not put away, and still the newest release found */
    private static boolean going(Context c, String tag) {
        return !suspended && autoOn(c) && tag.equals(HorizonActivity.newVersion);
    }

    private static int run(Context c, String tag) throws IOException {
        if (!Updater.load()) return FAILED;
        File dir = UpdateProvider.dir(c);
        dir.mkdirs();
        String testBase = UpdateActivity.testBase(c);
        String repo = testBase != null ? "" : UpdateActivity.repository(c);
        if (testBase == null && repo == null) return FAILED;
        String base = testBase != null ? testBase : "https://github.com/" + repo + "/releases/latest/download/";
        HorizonActivity.updateReady = false;
        HorizonActivity.updatePercent = 0;

        String manifest = fetchText(base + MANIFEST);
        if (!going(c, tag)) return stopped(c, tag);
        UpdateActivity.Disc disc = UpdateActivity.currentDisc(c);
        if (disc == null) return FAILED;
        String sha = discSha1(c, dir, disc);
        if (!going(c, tag)) return stopped(c, tag);
        if (sha == null) return FAILED;
        String plan = Updater.plan(manifest, sha);
        if (Updater.failed(plan)) return FAILED;

        String latest = "";
        ArrayList<Edge> edges = new ArrayList<Edge>();
        String[] player = null;
        for (String line : plan.split("\n")) {
            String[] t = line.trim().split(" ");
            if (t[0].equals("latest") && t.length >= 2) latest = t[1];
            else if (t[0].equals("edge") && t.length == 8) {
                Edge e = new Edge();
                e.asset = t[4]; e.size = Long.parseLong(t[5]); e.sha256 = t[6]; e.tag = t[7];
                edges.add(e);
            } else if (t[0].equals("player") && t.length == 4) player = t;
        }
        boolean newApp = disc.embedded || UpdateActivity.older(UpdateActivity.installedVersion(c), latest);
        if (edges.isEmpty() && !newApp) { HorizonActivity.updatePercent = -1; return DONE; }   // nothing to fetch
        if (newApp && player == null) return FAILED;

        // what is in the folder from an earlier plan goes, what this plan keeps stays (its files, verified below)
        HashSet<String> keep = new HashSet<String>();
        long total = 0, have = 0;
        for (Edge e : edges) { keep.add(e.asset); total += e.size; }
        if (newApp) { keep.add(UpdateProvider.APK); total += Long.parseLong(player[2]); }
        File ready = new File(dir, READY);
        if (!latest.equals(readText(ready).trim())) { ready.delete(); new File(dir, MANIFEST).delete(); }
        File[] present = dir.listFiles();
        if (present != null) {
            for (File f : present) {
                String n = f.getName(), bare = n.endsWith(".part") ? n.substring(0, n.length() - 5) : n;
                if (n.equals(READY) || n.equals(MANIFEST) || n.equals(DISC_HASH)) continue;
                if (keep.contains(bare)) have += f.length(); else f.delete();
            }
        }

        // the space, before any download: the new disc beside the old one (two for a chain), the patches and the app
        long discSize = disc.size > 0 ? disc.size : Updater.fileSize(disc.path);
        long need = (edges.isEmpty() ? (disc.embedded ? 1 : 0) : Math.min(edges.size(), 2)) * discSize + (64L << 20) + total - have;
        long free = Updater.freeSpace(dir.getPath());
        if (free >= 0 && free < need) {
            android.util.Log.w("HorizonPlay", "background update: no space (" + need + " needed, " + free + " free)");
            HorizonActivity.updatePercent = -1;
            return FAILED;
        }

        long[] counted = {0};
        for (Edge e : edges) {
            int rc = get(c, tag, base, e, new File(dir, e.asset), e.asset, e.size, e.sha256, counted, total);
            if (rc != DONE) return rc;
        }
        if (newApp) {
            Edge a = new Edge();
            a.asset = player[1]; a.size = Long.parseLong(player[2]); a.sha256 = player[3];
            int rc = get(c, tag, base, a, new File(dir, UpdateProvider.APK), player[1], a.size, a.sha256, counted, total);
            if (rc != DONE) return rc;
        }
        if (!going(c, tag)) return stopped(c, tag);
        writeText(new File(dir, MANIFEST), manifest);
        writeText(ready, latest + "\n");   // last: only now is the cache complete
        HorizonActivity.updatePercent = 100;
        HorizonActivity.updateReady = true;
        return DONE;
    }

    private static int stopped(Context c, String tag) {
        if (!suspended && autoOn(c) && !tag.equals(HorizonActivity.newVersion)) return REPLAN;
        return STOPPED;
    }

    /** one file, checked as it completes; a wrong one is fetched once more from the start */
    private static int get(Context c, String tag, String base, Edge e, File dest, String asset, long size, String sha256,
                           long[] counted, long total) throws IOException {
        String url = base.contains("/releases/latest/download/") && e.tag != null && !e.tag.isEmpty()
            ? base.replace("/releases/latest/download/", "/releases/download/" + e.tag + "/") + asset : base + asset;
        if (dest.isFile() && dest.length() == size && sha256Matches(dest, sha256)) { counted[0] += size; progress(counted[0], total); return DONE; }
        dest.delete();
        File part = new File(dest.getPath() + ".part");
        for (int attempt = 0; attempt < 2; attempt++) {
            long from = part.length();
            if (from > size) { part.delete(); from = 0; }
            if (from < size) {
                HttpURLConnection h = open(url, from);
                int code = h.getResponseCode();
                if (code == 416) { part.delete(); continue; }
                if (code != 200 && code != 206) throw new IOException("HTTP " + code);
                boolean append = code == 206 && from > 0;
                long got = append ? from : 0;
                try (InputStream in = h.getInputStream(); OutputStream out = new FileOutputStream(part, append)) {
                    byte[] buf = new byte[1 << 16];
                    long tick = 0;
                    for (int n; (n = in.read(buf)) > 0; ) {
                        out.write(buf, 0, n);
                        got += n;
                        long now = System.currentTimeMillis();
                        if (now - tick > 500) {
                            tick = now;
                            progress(counted[0] + got, total);
                            if (!going(c, tag)) return stopped(c, tag);
                        }
                    }
                } finally {
                    h.disconnect();
                }
            }
            if (part.length() == size && sha256Matches(part, sha256)) {
                if (!part.renameTo(dest)) return FAILED;
                counted[0] += size;
                progress(counted[0], total);
                return DONE;
            }
            part.delete();   // not the file: once more from the start
        }
        return FAILED;
    }

    private static void progress(long done, long total) {
        HorizonActivity.updatePercent = total > 0 ? (int) Math.min(99, done * 100 / total) : 0;
    }

    private static boolean sha256Matches(File f, String want) {
        String h = Updater.sha256(f.getPath());
        return !Updater.failed(h) && h.equalsIgnoreCase(want);
    }

    /** the disc's SHA-1 (the plan's key); kept in a file with the disc's size and date, so the next look is free */
    private static String discSha1(Context c, File dir, UpdateActivity.Disc disc) {
        File f = new File(disc.path);
        String key = disc.path + " " + disc.off + " " + disc.size + " " + f.length() + " " + f.lastModified();
        File cache = new File(dir, DISC_HASH);
        try {
            String[] t = readText(cache).split("\n");
            if (t.length >= 2 && t[0].equals(key) && t[1].matches("[0-9a-f]{40}")) return t[1];
        } catch (IOException e) {
            // no cache yet
        }
        String sha = Updater.sha1(disc.path, disc.off, disc.size);
        if (Updater.failed(sha)) return null;
        try {
            writeText(cache, key + "\n" + sha + "\n");
        } catch (IOException e) {
            // only a cache
        }
        return sha;
    }

    // ---- the network and the files ----

    private static HttpURLConnection open(String url, long from) throws IOException {
        HttpURLConnection h = (HttpURLConnection) new URL(url).openConnection();
        h.setConnectTimeout(15000);
        h.setReadTimeout(30000);
        h.setRequestProperty("User-Agent", "HorizonPlay");
        h.setRequestProperty("Accept-Encoding", "identity");
        if (from > 0) h.setRequestProperty("Range", "bytes=" + from + "-");
        return h;
    }

    private static String fetchText(String url) throws IOException {
        HttpURLConnection h = open(url, 0);
        try {
            if (h.getResponseCode() != 200) throw new IOException("HTTP " + h.getResponseCode());
            try (InputStream in = h.getInputStream()) {
                ByteArrayOutputStream b = new ByteArrayOutputStream();
                byte[] buf = new byte[8192];
                for (int n; (n = in.read(buf)) > 0; ) {
                    b.write(buf, 0, n);
                    if (b.size() > (4 << 20)) throw new IOException("list too long");
                }
                return b.toString("UTF-8");
            }
        } finally {
            h.disconnect();
        }
    }

    private static String readText(File f) throws IOException {
        if (!f.isFile()) return "";
        try (InputStream in = new FileInputStream(f)) {
            ByteArrayOutputStream b = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            for (int n; (n = in.read(buf)) > 0; ) b.write(buf, 0, n);
            return b.toString("UTF-8");
        }
    }

    private static void writeText(File f, String text) throws IOException {
        File tmp = new File(f.getPath() + ".tmp");
        try (OutputStream o = new FileOutputStream(tmp)) { o.write(text.getBytes("UTF-8")); }
        f.delete();
        if (!tmp.renameTo(f)) throw new IOException("rename");
    }
}
