package com.sourceandroid;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import java.io.File;
import java.io.FileNotFoundException;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
public final class LogShareProvider extends ContentProvider {
    @Override // android.content.ContentProvider
    public boolean onCreate() {
        return true;
    }

    private File bundle(Uri uri) throws FileNotFoundException {
        String lastPathSegment = uri.getLastPathSegment();
        if (uri.getPathSegments().size() != 1 || lastPathSegment == null || !lastPathSegment.matches("source-logs-[0-9a-f-]{36}\\.zip")) {
            throw new FileNotFoundException("Invalid log bundle");
        }
        File file = new File(new File(getContext().getCacheDir(), "shared-logs"), lastPathSegment);
        if (file.isFile()) {
            return file;
        }
        throw new FileNotFoundException("Log bundle no longer available");
    }

    @Override // android.content.ContentProvider
    public ParcelFileDescriptor openFile(Uri uri, String str) throws FileNotFoundException {
        if (!"r".equals(str)) {
            throw new FileNotFoundException("Log bundles are read-only");
        }
        return ParcelFileDescriptor.open(bundle(uri), 268435456);
    }

    @Override // android.content.ContentProvider
    public String getType(Uri uri) {
        return "application/zip";
    }

    @Override // android.content.ContentProvider
    public Cursor query(Uri uri, String[] strArr, String str, String[] strArr2, String str2) {
        try {
            File fileBundle = bundle(uri);
            if (strArr == null) {
                strArr = new String[]{"_display_name", "_size"};
            }
            MatrixCursor matrixCursor = new MatrixCursor(strArr);
            Object[] objArr = new Object[strArr.length];
            for (int i = 0; i < strArr.length; i++) {
                if ("_display_name".equals(strArr[i])) {
                    objArr[i] = fileBundle.getName();
                }
                if ("_size".equals(strArr[i])) {
                    objArr[i] = Long.valueOf(fileBundle.length());
                }
            }
            matrixCursor.addRow(objArr);
            return matrixCursor;
        } catch (FileNotFoundException unused) {
            return null;
        }
    }

    @Override // android.content.ContentProvider
    public Uri insert(Uri uri, ContentValues contentValues) {
        throw new UnsupportedOperationException();
    }

    @Override // android.content.ContentProvider
    public int update(Uri uri, ContentValues contentValues, String str, String[] strArr) {
        throw new UnsupportedOperationException();
    }

    @Override // android.content.ContentProvider
    public int delete(Uri uri, String str, String[] strArr) {
        throw new UnsupportedOperationException();
    }
}
