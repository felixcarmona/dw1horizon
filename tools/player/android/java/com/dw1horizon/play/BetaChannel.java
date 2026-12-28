package com.dw1horizon.play;

import android.content.Context;
import java.io.File;
import java.io.IOException;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Scanner;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * BETA UPDATES (`beta 1` in settings.txt, Horizon Play's own file; the game's SETTINGS switch writes it). Testers take
 * the newest published release, a beta (a GitHub prerelease) included; everyone else takes releases/latest, which never
 * names a beta. The same rule as tools/patcher/desktop.py beta_release() and tools/player/release_pick.c: the highest
 * vX.Y.Z of the release list that is not a draft and whose title does not say "withdrawn"; with no beta newer than the
 * stable release that is the stable release. Stable users never reach this code.
 */
final class BetaChannel {
    private BetaChannel() {}

    /** BETA UPDATES is on (off without a settings file or line) */
    static boolean on(Context c) {
        boolean on = false;
        try (Scanner s = new Scanner(new File(new File(LauncherActivity.dataDir(c), "saves"), "settings.txt"), "UTF-8")) {
            while (s.hasNextLine()) {
                String[] t = s.nextLine().trim().split("\\s+");
                if (t.length == 2 && t[0].equals("beta")) on = t[1].equals("1");
            }
        } catch (IOException e) {
            // no settings yet: off
        }
        return on;
    }

    private static final Pattern TAG = Pattern.compile("^v(\\d+)\\.(\\d+)\\.(\\d+)$");

    /** the pick of the release list (GET /repos/OWNER/NAME/releases): a tag, or null when it holds no usable release */
    static String pick(String json) {
        String best = null;
        int[] bestKey = null;
        try {
            JSONArray list = new JSONArray(json);
            for (int i = 0; i < list.length(); i++) {
                JSONObject r = list.getJSONObject(i);
                String tag = r.optString("tag_name", "");
                Matcher m = TAG.matcher(tag);
                if (r.optBoolean("draft", false) || r.optString("name", "").toLowerCase(java.util.Locale.ROOT).contains("withdrawn")
                    || !m.matches()) continue;
                int[] key = {Integer.parseInt(m.group(1)), Integer.parseInt(m.group(2)), Integer.parseInt(m.group(3))};
                boolean newer = bestKey == null;
                for (int k = 0; k < 3 && bestKey != null; k++) {
                    if (key[k] != bestKey[k]) { newer = key[k] > bestKey[k]; break; }
                }
                if (newer) { best = tag; bestKey = key; }
            }
        } catch (Exception e) {
            return null;   // not a list (GitHub refused): no pick
        }
        return best;
    }

    /** the newest release's tag from GitHub, or null (offline, refused, nothing listed): the caller then asks for the stable one */
    static String newest(String repo) {
        try {
            HttpURLConnection c = (HttpURLConnection) new URL("https://api.github.com/repos/" + repo + "/releases?per_page=6").openConnection();
            c.setConnectTimeout(10000); c.setReadTimeout(20000);
            c.setRequestProperty("Accept", "application/vnd.github+json");
            if (c.getResponseCode() != 200) return null;
            try (Scanner s = new Scanner(c.getInputStream(), "UTF-8")) {
                return pick(s.useDelimiter("\\A").hasNext() ? s.next() : "");
            }
        } catch (Exception e) {
            return null;
        }
    }

    /** where a release's files are: the latest release's folder, or (BETA UPDATES with a tag found) that release's own */
    static String base(Context c, String repo, String tag) {
        if (tag != null && !tag.isEmpty() && on(c)) return "https://github.com/" + repo + "/releases/download/" + tag + "/";
        return "https://github.com/" + repo + "/releases/latest/download/";
    }

    private static final Pattern RELEASE_FOLDER = Pattern.compile("^(https://github\\.com/[^/]+/[^/]+/releases/)(latest/download|download/[^/]+)/$");

    /** the address of `asset` of the release `edgeTag` (the manifest's tag of a patch: it can be an older release), or of base's own release */
    static String assetUrl(String base, String edgeTag, String asset) {
        Matcher m = RELEASE_FOLDER.matcher(base);
        if (edgeTag != null && !edgeTag.isEmpty() && m.matches()) return m.group(1) + "download/" + edgeTag + "/" + asset;
        return base + asset;
    }
}
