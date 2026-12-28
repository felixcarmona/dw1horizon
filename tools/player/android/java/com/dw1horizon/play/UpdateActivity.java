package com.dw1horizon.play;

import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Scanner;

/**
 * The in-place update (docs/player.md "Updating in place"): the game (HorizonActivity) hands over here from its
 * NEW VERSION notice. It reads the latest release's list of patches (horizon-update.txt), finds the way from the disc
 * the player has to the newest one, downloads each patch (resuming, SHA-256 checked), builds the new disc with the
 * native code (Updater) and then installs the release's template APK over this app through the system installer.
 *
 * Where the disc lives: files/disc/horizon.bin, or, in the patcher's own APK, inside the APK (assets/horizon.bin),
 * which cannot change. The new disc is always written to files/disc/horizon.bin (a new file, then renamed), the file
 * `updated` beside it says the app should run it, and the old APK is only left when the new template replaces it. Nothing
 * of the old disc is touched until the new one has been checked, so a failure or a cancel leaves the game as it was.
 */
public class UpdateActivity extends Activity {
    @Override
    protected void attachBaseContext(android.content.Context base) { super.attachBaseContext(LangChoice.wrap(base)); }

    private static final int UNKNOWN_SOURCES = 7;
    private static final String APK_MIME = "application/vnd.android.package-archive";

    private TextView status;
    private ProgressBar bar;
    private Button primary, secondary;
    private final Handler ui = new Handler(Looper.getMainLooper());

    private volatile boolean running, cancelled, nativeWork;
    private volatile String stepText = "";
    private volatile long done, total;   // the Java side's counters (downloads, copies); natives report through Updater.progress

    /** a failure with words for the player */
    private static final class Stop extends Exception {
        Stop(String text) { super(text); }
    }

    static final class Disc {
        String path;
        long off, size;
        boolean embedded;
    }

    private static final class Edge {
        String from, to, version, asset, sha256, tag;
        long size;
    }

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setGravity(Gravity.CENTER);
        int pad = (int) (24 * getResources().getDisplayMetrics().density);
        root.setPadding(pad, pad, pad, pad);
        root.setBackgroundColor(Color.rgb(0x1b, 0x1a, 0x24));

        TextView title = new TextView(this);
        title.setText(R.string.upd_title);
        title.setTextSize(26);
        title.setTextColor(Color.rgb(0xff, 0xe1, 0xc4));
        title.setGravity(Gravity.CENTER);
        root.addView(title);

        status = new TextView(this);
        status.setTextSize(16);
        status.setTextColor(Color.rgb(0xcf, 0xd8, 0xf6));
        status.setGravity(Gravity.CENTER);
        status.setPadding(0, pad, 0, pad);
        root.addView(status);

        bar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        bar.setMax(1000);
        root.addView(bar, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                                                        LinearLayout.LayoutParams.WRAP_CONTENT));

        primary = new Button(this);
        primary.setTextSize(20);
        root.addView(primary);
        secondary = new Button(this);
        root.addView(secondary);
        setContentView(root);
        start();
    }

    // ---- the screen ----

    private void say(final String text) {
        runOnUiThread(new Runnable() {
            public void run() { status.setText(text); }
        });
    }

    /** The idle screen: a message and up to two buttons (a null label hides one). */
    private void rest(final String text, final int primaryLabel, final Runnable primaryAction, final int secondaryLabel,
                      final Runnable secondaryAction) {
        runOnUiThread(new Runnable() {
            public void run() {
                running = false;
                status.setText(text);
                bar.setVisibility(View.GONE);
                setButton(primary, primaryLabel, primaryAction);
                setButton(secondary, secondaryLabel, secondaryAction);
                if (primaryLabel != 0) primary.requestFocus(); else secondary.requestFocus();
            }
        });
    }

    private void setButton(Button b, int label, final Runnable action) {
        if (label == 0) { b.setVisibility(View.GONE); return; }
        b.setVisibility(View.VISIBLE);
        b.setText(label);
        b.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { action.run(); }
        });
    }

    private final Runnable cancelAction = new Runnable() {
        public void run() { cancelWork(); }
    };
    private final Runnable retryAction = new Runnable() {
        public void run() { start(); }
    };
    private final Runnable leaveAction = new Runnable() {
        public void run() { leave(); }
    };
    private final Runnable installAction = new Runnable() {
        public void run() { install(); }
    };

    /** the progress screen: the step, the bar, a Cancel button */
    private void working() {
        running = true; cancelled = false; nativeWork = false; done = total = 0;
        Updater.reset();
        bar.setProgress(0);
        bar.setVisibility(View.VISIBLE);
        setButton(primary, R.string.upd_cancel, cancelAction);
        setButton(secondary, 0, null);
        primary.requestFocus();
        ui.removeCallbacks(tick);
        ui.post(tick);
    }

    private final Runnable tick = new Runnable() {
        public void run() {
            if (!running) return;
            long d = done, t = total;
            if (nativeWork) {
                long[] p = Updater.progress();
                if (p != null && p.length == 2) { d = p[0]; t = p[1]; }
            }
            status.setText(stepText + (t > 0 ? "  " + (d >> 20) + " / " + (t >> 20) + " MB" : ""));
            bar.setProgress(t > 0 ? (int) Math.min(1000, d * 1000 / t) : 0);
            bar.setIndeterminate(t <= 0);
            ui.postDelayed(this, 250);
        }
    };

    private void step(int text, Object... args) {
        stepText = getString(text, args);
        done = total = 0;
        nativeWork = false;
    }

    private void cancelWork() {
        cancelled = true;
        Updater.cancel();
        setButton(primary, 0, null);
    }

    private void leave() {   // back to the game (or the launcher, which starts it)
        startActivity(new Intent(this, LauncherActivity.class));
        finish();
    }

    @Override
    public void onBackPressed() {
        if (running) cancelWork(); else leave();
    }

    // ---- the job ----

    private void start() {
        if (running) return;
        if (!Updater.load()) { rest(getString(R.string.upd_failed, "native library"), 0, null, R.string.upd_back, leaveAction); return; }
        working();
        new Thread(new Runnable() {
            public void run() {
                try {
                    job();
                } catch (Stop e) {
                    if (cancelled) rest(getString(R.string.upd_cancelled), R.string.upd_retry, retryAction, R.string.upd_back, leaveAction);
                    else rest(e.getMessage(), R.string.upd_retry, retryAction, R.string.upd_back, leaveAction);
                } catch (Throwable e) {
                    rest(getString(R.string.upd_failed, String.valueOf(e)), R.string.upd_retry, retryAction, R.string.upd_back, leaveAction);
                }
            }
        }).start();
    }

    private void job() throws Stop {
        File discDir = LauncherActivity.bin(this).getParentFile(), updDir = UpdateProvider.dir(this);
        discDir.mkdirs(); updDir.mkdirs();
        step(R.string.upd_checking);
        String testBase = testBase();   // test builds only (assets/update-base.txt): every file comes from that address
        String repo = testBase != null ? "" : repository();
        String base = testBase != null ? testBase : BetaChannel.base(this, repo, BetaChannel.on(this) ? BetaChannel.newest(repo) : null);   // BETA UPDATES: the newest release's own folder
        String manifest = BackgroundUpdate.readyManifest(this);   // a finished background download: its manifest, no request
        if (manifest == null) manifest = fetchText(base + "horizon-update.txt");
        check();

        Disc disc = currentDisc();
        if (disc == null) throw new Stop(getString(R.string.upd_no_disc));
        step(R.string.upd_reading);
        nativeWork = true;
        String sha = Updater.sha1(disc.path, disc.off, disc.size);
        nativeWork = false;
        check();
        if (Updater.failed(sha)) throw new Stop(getString(R.string.upd_failed, errText(Updater.code(sha))));
        String plan = Updater.plan(manifest, sha);
        if (Updater.failed(plan)) {
            int code = Updater.code(plan);
            throw new Stop(code == Updater.NO_PATH ? getString(R.string.upd_no_path) : getString(R.string.upd_failed, errText(code)));
        }
        String latest = "";
        java.util.ArrayList<Edge> edges = new java.util.ArrayList<Edge>();
        String[] playerLine = null;
        for (String line : plan.split("\n")) {
            String[] t = line.trim().split(" ");
            if (t[0].equals("latest") && t.length >= 2) latest = t[1];
            else if (t[0].equals("edge") && t.length == 8) {
                Edge e = new Edge();
                e.from = t[1]; e.to = t[2]; e.version = t[3]; e.asset = t[4]; e.size = Long.parseLong(t[5]); e.sha256 = t[6]; e.tag = t[7];
                edges.add(e);
            } else if (t[0].equals("player") && t.length == 4) playerLine = t;
        }

        boolean newApp = disc.embedded || older(installedVersion(), latest);
        if (edges.isEmpty() && !newApp) {
            rest(getString(R.string.upd_up_to_date), 0, null, R.string.upd_back, leaveAction);
            return;
        }
        if (newApp && playerLine == null) throw new Stop(getString(R.string.upd_no_app));

        // space: the new disc is written beside the old one (a chain of patches holds one more for a moment), then the
        // patches and the app; what the old APK holds is only freed when the new app replaces it
        long discSize = disc.size > 0 ? disc.size : Updater.fileSize(disc.path);
        long need = (edges.isEmpty() ? (disc.embedded ? 1 : 0) : Math.min(edges.size(), 2)) * discSize + (64L << 20);
        for (Edge e : edges) need += e.size;
        if (playerLine != null) need += Long.parseLong(playerLine[2]);
        cleanFolder(discDir, ".new");   // (a patch's .part file stays: a new try continues it)
        long free = Updater.freeSpace(discDir.getPath());
        if (free >= 0 && free < need)
            throw new Stop(getString(R.string.upd_no_space, (need + (1 << 20) - 1) >> 20, free >> 20));

        File bin = LauncherActivity.bin(this), marker = marker();
        Disc cur = disc;
        File last = null, previous = null;
        if (!edges.isEmpty()) {
            for (int i = 0; i < edges.size(); i++) {
                Edge e = edges.get(i);
                File patch = new File(updDir, e.asset);
                step(R.string.upd_download_patch, i + 1, edges.size());
                download(testBase != null ? testBase + e.asset : "https://github.com/" + repo + "/releases/download/" + e.tag + "/" + e.asset, patch, e.size, e.sha256);
                check();
                step(R.string.upd_apply_patch, i + 1, edges.size());
                last = new File(discDir, i == edges.size() - 1 ? "horizon.bin.new" : "step" + i + ".new");
                nativeWork = true;
                int rc = Updater.apply(cur.path, cur.off, cur.size, patch.getPath(), last.getPath(), e.to);
                nativeWork = false;
                patch.delete();
                if (rc != Updater.OK) {
                    last.delete();
                    if (previous != null) previous.delete();
                    check();
                    throw new Stop(getString(R.string.upd_failed, errText(rc)));
                }
                if (previous != null) previous.delete();
                previous = last;
                cur = new Disc();
                cur.path = last.getPath(); cur.off = 0; cur.size = -1;
            }
        } else if (disc.embedded) {   // the disc is already the latest: it still has to leave the APK
            step(R.string.upd_copy);
            last = new File(discDir, "horizon.bin.new");
            copyOut(disc, last);
            nativeWork = true;
            String h = Updater.sha1(last.getPath(), 0, -1);
            nativeWork = false;
            if (!sha.equals(h)) { last.delete(); check(); throw new Stop(getString(R.string.upd_failed, errText(Updater.BAD_HASH))); }
        }
        if (last != null) {   // the new disc replaces the old one in one step; the marker says the app should run it
            marker.delete();
            if (!last.renameTo(bin)) { last.delete(); throw new Stop(getString(R.string.upd_failed, "rename")); }
            try {
                writeText(LauncherActivity.cue(this), "FILE \"horizon.bin\" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n");
                writeText(marker, latest + "\n");
            } catch (IOException e) {
                throw new Stop(getString(R.string.upd_failed, String.valueOf(e.getMessage())));
            }
        } else if (!marker.exists() && !disc.embedded) {
            try { writeText(marker, latest + "\n"); } catch (IOException e) { /* the disc is in place: the app runs it either way */ }
        }

        BackgroundUpdate.consumed(this);   // the disc is in place: what the background download had ready is used
        if (!newApp) {
            rest(getString(R.string.upd_disc_done), 0, null, R.string.upd_back, leaveAction);
            return;
        }
        File apk = new File(updDir, UpdateProvider.APK);
        step(R.string.upd_download_app);
        download(base + playerLine[1], apk, Long.parseLong(playerLine[2]), playerLine[3]);
        check();
        PackageInfo pi = getPackageManager().getPackageArchiveInfo(apk.getPath(), 0);
        if (pi == null || !getPackageName().equals(pi.packageName)) { apk.delete(); throw new Stop(getString(R.string.upd_failed, "app")); }
        runOnUiThread(new Runnable() {
            public void run() { install(); }
        });
    }

    private void check() throws Stop {
        if (cancelled) throw new Stop(getString(R.string.upd_cancelled));
    }

    private File marker() { return marker(this); }
    static File marker(android.content.Context c) { return new File(LauncherActivity.bin(c).getParentFile(), "updated"); }

    /** the disc the player has now: the one in files/disc (an earlier update's, when the APK still carries its own), or the APK's */
    private Disc currentDisc() { return currentDisc(this); }
    static Disc currentDisc(android.content.Context c) {
        Disc d = new Disc();
        File bin = LauncherActivity.bin(c);
        long[] e = LauncherActivity.embedded(c);
        if (bin.length() > 0 && (e == null || marker(c).exists())) {
            d.path = bin.getPath(); d.off = 0; d.size = -1;
            return d;
        }
        if (e == null) return null;
        d.path = c.getApplicationInfo().sourceDir; d.off = e[0]; d.size = e[1]; d.embedded = true;
        return d;
    }

    /** The words for an UPD_ code in the language of the screen (upd_err_N); the program's own English if there are none. */
    private String errText(int code) {
        int id = getResources().getIdentifier("upd_err_" + code, "string", getPackageName());
        return id != 0 ? getString(id) : Updater.errorText(code);
    }
    private String installedVersion() { return installedVersion(this); }
    static String installedVersion(android.content.Context c) {
        try {
            return c.getPackageManager().getPackageInfo(c.getPackageName(), 0).versionName;
        } catch (Exception e) {
            return "";
        }
    }

    static boolean older(String mine, String latest) {
        int[] a = HorizonActivity.versionKey(mine), b = HorizonActivity.versionKey(latest);
        if (a == null || b == null) return false;
        for (int i = 0; i < 3; i++) if (a[i] != b[i]) return a[i] < b[i];
        return false;
    }

    /** assets/update-base.txt, written only by build_apk.py --update-base (tests): the folder to update from, with a final slash. */
    private String testBase() { return testBase(this); }
    static String testBase(android.content.Context c) {
        try (Scanner s = new Scanner(c.getAssets().open("update-base.txt"), "UTF-8")) {
            String b = s.hasNextLine() ? s.nextLine().trim() : "";
            return b.isEmpty() ? null : (b.endsWith("/") ? b : b + "/");
        } catch (Exception e) {
            return null;
        }
    }

    private String repository() throws Stop {
        String r = repository(this);
        if (r != null) return r;
        throw new Stop(getString(R.string.upd_failed, "releases.txt"));
    }
    /** assets/releases.txt: where the releases are, null when this build does not know */
    static String repository(android.content.Context c) {
        try (Scanner s = new Scanner(c.getAssets().open("releases.txt"), "UTF-8")) {
            String r = s.hasNextLine() ? s.nextLine().trim() : "";
            if (r.matches("[A-Za-z0-9._-]+/[A-Za-z0-9._-]+")) return r;
        } catch (IOException e) {
            // no releases.txt: this build does not know where its releases are
        }
        return null;
    }

    private static void cleanFolder(File dir, String suffix) {
        File[] files = dir.listFiles();
        if (files != null) for (File f : files) if (f.getName().endsWith(suffix)) f.delete();
    }

    private static void writeText(File f, String text) throws IOException {
        File tmp = new File(f.getPath() + ".tmp");
        try (OutputStream o = new FileOutputStream(tmp)) { o.write(text.getBytes("UTF-8")); }
        f.delete();
        if (!tmp.renameTo(f)) throw new IOException("rename");
    }

    // ---- the network (HttpsURLConnection, as HorizonActivity.checkVersion) ----

    private HttpURLConnection open(String url, long from) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(15000);
        c.setReadTimeout(30000);
        c.setRequestProperty("User-Agent", "HorizonPlay");
        c.setRequestProperty("Accept-Encoding", "identity");   // a patch is not to be re-encoded: ranges count raw bytes
        if (from > 0) c.setRequestProperty("Range", "bytes=" + from + "-");
        return c;
    }

    private String fetchText(String url) throws Stop {
        try {
            HttpURLConnection c = open(url, 0);
            if (c.getResponseCode() == 404) throw new Stop(getString(R.string.upd_no_list));
            if (c.getResponseCode() != 200) throw new IOException("HTTP " + c.getResponseCode());
            try (InputStream in = c.getInputStream()) {
                java.io.ByteArrayOutputStream b = new java.io.ByteArrayOutputStream();
                byte[] buf = new byte[8192];
                for (int n; (n = in.read(buf)) > 0; ) {
                    b.write(buf, 0, n);
                    if (b.size() > (4 << 20)) throw new IOException("list too long");
                }
                return b.toString("UTF-8");
            }
        } catch (IOException e) {
            throw new Stop(getString(R.string.upd_offline, String.valueOf(e.getMessage())));
        }
    }

    /** `url` into `dest`, continuing a `.part` file a stopped try left; the SHA-256 (and the length) must match. */
    private void download(String url, File dest, long size, String sha256) throws Stop {
        if (dest.isFile() && dest.length() == size && sha256Matches(dest, sha256)) return;
        dest.delete();
        File part = new File(dest.getPath() + ".part");
        try {
            for (int attempt = 0; attempt < 2; attempt++) {
                long have = part.length();
                if (size > 0 && have > size) { part.delete(); have = 0; }
                if (size > 0 && have == size) break;
                HttpURLConnection c = open(url, have);
                int code = c.getResponseCode();
                if (code == 416) { part.delete(); continue; }   // the file is not what the part was: from the start
                if (code != 200 && code != 206) throw new IOException("HTTP " + code);
                boolean append = code == 206 && have > 0;
                long length = c.getContentLengthLong();
                total = size > 0 ? size : (length > 0 ? length + (append ? have : 0) : 0);
                done = append ? have : 0;
                try (InputStream in = c.getInputStream(); OutputStream out = new FileOutputStream(part, append)) {
                    byte[] buf = new byte[1 << 16];
                    for (int n; (n = in.read(buf)) > 0; ) {
                        out.write(buf, 0, n);
                        done += n;
                        if (cancelled) throw new Stop(getString(R.string.upd_cancelled));
                    }
                }
                break;
            }
        } catch (IOException e) {   // the part stays: the next try goes on from it
            throw new Stop(getString(R.string.upd_offline, String.valueOf(e.getMessage())));
        }
        if (size > 0 && part.length() != size) throw new Stop(getString(R.string.upd_offline, "incomplete"));
        stepText = getString(R.string.upd_verify);
        if (!sha256Matches(part, sha256)) {
            part.delete();
            check();
            throw new Stop(getString(R.string.upd_bad_download));
        }
        if (!part.renameTo(dest)) throw new Stop(getString(R.string.upd_failed, "rename"));
    }

    private boolean sha256Matches(File f, String want) {
        nativeWork = true;
        String h = Updater.sha256(f.getPath());
        nativeWork = false;
        return !Updater.failed(h) && h.equalsIgnoreCase(want);
    }

    /** the disc out of the APK (stored, read in place) into a file */
    private void copyOut(Disc d, File dest) throws Stop {
        total = d.size; done = 0;
        try (FileInputStream in = new FileInputStream(d.path); OutputStream out = new FileOutputStream(dest)) {
            in.getChannel().position(d.off);
            byte[] buf = new byte[1 << 20];
            while (done < d.size) {
                int n = in.read(buf, 0, (int) Math.min(buf.length, d.size - done));
                if (n <= 0) throw new IOException("short read");
                out.write(buf, 0, n);
                done += n;
                if (cancelled) { dest.delete(); throw new Stop(getString(R.string.upd_cancelled)); }
            }
        } catch (IOException e) {
            dest.delete();
            throw new Stop(getString(R.string.upd_failed, String.valueOf(e.getMessage())));
        }
    }

    // ---- the installer ----

    /** Asks the system to install the downloaded template over this app (the saves stay: same package, same key). */
    private void install() {
        running = false;
        ui.removeCallbacks(tick);
        bar.setVisibility(View.GONE);
        if (Build.VERSION.SDK_INT >= 26 && !getPackageManager().canRequestPackageInstalls()) {
            // "install unknown apps" is off for this app: the settings page for it, then back here
            status.setText(R.string.upd_allow);
            setButton(primary, R.string.upd_install, installAction);
            setButton(secondary, R.string.upd_back, leaveAction);
            try {
                startActivityForResult(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + getPackageName())),
                                       UNKNOWN_SOURCES);
            } catch (RuntimeException e) {
                status.setText(getString(R.string.upd_failed, String.valueOf(e.getMessage())));
            }
            return;
        }
        status.setText(R.string.upd_installing);
        setButton(primary, R.string.upd_install, installAction);
        setButton(secondary, R.string.upd_back, leaveAction);
        primary.requestFocus();
        try {
            Intent i = new Intent(Intent.ACTION_VIEW);
            i.setDataAndType(UpdateProvider.uri(), APK_MIME);
            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivity(i);
        } catch (RuntimeException e) {
            status.setText(getString(R.string.upd_failed, String.valueOf(e.getMessage())));
        }
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request != UNKNOWN_SOURCES) return;
        if (Build.VERSION.SDK_INT >= 26 && !getPackageManager().canRequestPackageInstalls()) {
            status.setText(R.string.upd_not_allowed);
            setButton(primary, R.string.upd_install, installAction);
            setButton(secondary, R.string.upd_back, leaveAction);
        } else {
            install();
        }
    }

    @Override
    protected void onDestroy() {
        super.onDestroy();
        ui.removeCallbacks(tick);
    }
}
