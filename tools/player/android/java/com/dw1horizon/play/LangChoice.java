package com.dw1horizon.play;

import android.content.Context;
import android.content.res.Configuration;
import java.io.File;
import java.io.IOException;
import java.util.Locale;
import java.util.Scanner;

/**
 * The LANGUAGE card of the game's SETTINGS (`language CODE` in settings.txt, Horizon Play's own file) also decides the
 * language of these screens; with `language auto` or no line they follow Android's language (res/values-*).
 */
final class LangChoice {
    private LangChoice() {}

    /** The context with the chosen language, or the same one when none is chosen. */
    static Context wrap(Context base) {
        String code = null;
        try (Scanner s = new Scanner(new File(new File(LauncherActivity.dataDir(base), "saves"), "settings.txt"), "UTF-8")) {
            while (s.hasNextLine()) {
                String[] t = s.nextLine().trim().split("\\s+");
                if (t.length == 2 && t[0].equals("language")) code = t[1];
            }
        } catch (IOException | RuntimeException e) {
            return base;   // no settings yet: Android's language
        }
        Locale loc = locale(code);
        if (loc == null) return base;
        Configuration cfg = new Configuration(base.getResources().getConfiguration());
        cfg.setLocale(loc);
        return base.createConfigurationContext(cfg);
    }

    /** The game's language codes (en es pt-br fr de it ja ca zh-hans id) as a Locale; null for auto or an unknown one. */
    static Locale locale(String code) {
        if (code == null) return null;
        switch (code) {
            case "en": case "es": case "fr": case "de": case "it": case "ja": case "ca": return new Locale(code);
            case "pt-br": return new Locale("pt", "BR");
            case "zh-hans": return Locale.forLanguageTag("zh-Hans");
            case "id": return new Locale("id");   // Android reads it as "in": res/values-in
            default: return null;
        }
    }
}
