package com.dw1horizon.play;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;
import java.io.File;
import java.io.FileNotFoundException;

/**
 * Hands the downloaded template APK to the system's installer (UpdateActivity.install). It does what androidx's
 * FileProvider would, for the one file we have to share: content://com.dw1horizon.play.updates/Horizon-Play.apk is
 * read-only and is the single name it answers to.
 */
public class UpdateProvider extends ContentProvider {
    static final String AUTHORITY = "com.dw1horizon.play.updates", APK = "Horizon-Play.apk";

    static File dir(android.content.Context c) { return new File(LauncherActivity.dataDir(c), "update"); }

    static Uri uri() { return Uri.parse("content://" + AUTHORITY + "/" + APK); }

    private File file(Uri u) throws FileNotFoundException {
        if (u == null || !APK.equals(u.getLastPathSegment())) throw new FileNotFoundException(String.valueOf(u));
        File f = new File(dir(getContext()), APK);
        if (!f.isFile()) throw new FileNotFoundException(f.getName());
        return f;
    }

    @Override public boolean onCreate() { return true; }

    @Override
    public ParcelFileDescriptor openFile(Uri u, String mode) throws FileNotFoundException {
        if (!"r".equals(mode)) throw new FileNotFoundException("read only");
        return ParcelFileDescriptor.open(file(u), ParcelFileDescriptor.MODE_READ_ONLY);
    }

    @Override
    public Cursor query(Uri u, String[] projection, String selection, String[] args, String order) {
        try {
            File f = file(u);
            MatrixCursor c = new MatrixCursor(new String[] {OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE});
            c.addRow(new Object[] {f.getName(), f.length()});
            return c;
        } catch (FileNotFoundException e) {
            return null;
        }
    }

    @Override public String getType(Uri u) { return "application/vnd.android.package-archive"; }
    @Override public Uri insert(Uri u, ContentValues v) { return null; }
    @Override public int delete(Uri u, String s, String[] a) { return 0; }
    @Override public int update(Uri u, ContentValues v, String s, String[] a) { return 0; }
}
