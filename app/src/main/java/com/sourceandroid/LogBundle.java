package com.sourceandroid;

import android.content.Context;
import android.os.Build;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Date;
import java.util.HashSet;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.function.ToLongFunction;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;
import org.apache.commons.lang3.StringUtils;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
final class LogBundle {
    private static final int MAX_FILES = 20;
    private static final int MAX_FILE_BYTES = 4194304;

    LogBundle() {
    }

    static File create(Context context, String str) throws Exception {
        String str2;
        Process processStart;
        File file = new File(context.getCacheDir(), "shared-logs");
        Storage.mkdir(file);
        File[] fileArrListFiles = file.listFiles();
        if (fileArrListFiles != null) {
            for (File file2 : fileArrListFiles) {
                if (file2.lastModified() < System.currentTimeMillis() - TimeUnit.DAYS.toMillis(7L)) {
                    file2.delete();
                }
            }
        }
        File file3 = new File(file, "source-logs-" + UUID.randomUUID() + ".zip");
        File fileCreateTempFile = File.createTempFile("app-logcat-", ".txt", context.getCacheDir());
        try {
            processStart = new ProcessBuilder("logcat", "-d", "-t", "1500", "-v", "threadtime").redirectErrorStream(true).redirectOutput(fileCreateTempFile).start();
        } catch (IOException e) {
            str2 = "Logcat unavailable: " + e.getMessage();
        }
        try {
            if (!processStart.waitFor(3L, TimeUnit.SECONDS)) {
                str2 = "Logcat capture timed out; partial output included.";
            } else if (processStart.exitValue() == 0) {
                str2 = "Captured recent app logs.";
            } else {
                str2 = "Logcat capture failed; output included.";
            }
            processStart.destroyForcibly();
            try {
                try {
                    write(file3, Storage.root(context), context.getFilesDir(), fileCreateTempFile, "App: " + context.getPackageName() + "\nVersion: " + BuildConfig.VERSION_NAME + " (10)\nSelected game: " + str + "\nDevice: " + Build.MANUFACTURER + " " + Build.MODEL + "\nAndroid: " + Build.VERSION.RELEASE + " (API " + Build.VERSION.SDK_INT + ")\nCollected: " + new Date() + StringUtils.LF + str2 + "\nIncludes available engine/crash logs, limited to 20 files and the last 4 MiB per file.\nEngine logs are replaced when the game starts again.\n");
                    return file3;
                } catch (Exception e2) {
                    file3.delete();
                    throw e2;
                }
            } finally {
                fileCreateTempFile.delete();
            }
        } catch (Throwable th) {
            processStart.destroyForcibly();
            throw th;
        }
    }

    static void write(File file, File file2, File file3, File file4, String str) throws IOException {
        ZipOutputStream zipOutputStream = new ZipOutputStream(new FileOutputStream(file));
        try {
            zipOutputStream.putNextEntry(new ZipEntry("device.txt"));
            zipOutputStream.write(str.getBytes(StandardCharsets.UTF_8));
            zipOutputStream.closeEntry();
            add(zipOutputStream, file4, "logcat.txt");
            ArrayList<File> arrayList = new ArrayList();
            collect(new File(file2, "user"), 6, arrayList);
            collect(new File(file2, "diagnostics"), 1, arrayList);
            collect(new File(file3, "diagnostics"), 1, arrayList);
            arrayList.sort(Comparator.comparingLong(new ToLongFunction() { // from class: com.sourceandroid.LogBundle$$ExternalSyntheticLambda0
                @Override // java.util.function.ToLongFunction
                public final long applyAsLong(Object obj) {
                    return ((File) obj).lastModified();
                }
            }).reversed());
            HashSet hashSet = new HashSet();
            int i = 0;
            for (File file5 : arrayList) {
                if (hashSet.add(file5.getCanonicalPath())) {
                    if (i == 20) {
                        break;
                    }
                    i++;
                    add(zipOutputStream, file5, "logs/" + i + "-" + file5.getName());
                }
            }
            zipOutputStream.close();
        } catch (Throwable th) {
            try {
                zipOutputStream.close();
            } catch (Throwable th2) {
                th.addSuppressed(th2);
            }
            throw th;
        }
    }

    private static void collect(File file, int i, List<File> list) {
        File[] fileArrListFiles = file.listFiles();
        if (fileArrListFiles == null) {
            return;
        }
        for (File file2 : fileArrListFiles) {
            if (!Files.isSymbolicLink(file2.toPath())) {
                if (file2.isDirectory() && i > 0) {
                    collect(file2, i - 1, list);
                } else if (file2.isFile() && (file2.getName().equals("engine.log") || file2.getName().matches("crash-.*\\.txt"))) {
                    list.add(file2);
                }
            }
        }
    }

    private static void add(ZipOutputStream zipOutputStream, File file, String str) throws IOException {
        zipOutputStream.putNextEntry(new ZipEntry(str));
        RandomAccessFile randomAccessFile = new RandomAccessFile(file, "r");
        try {
            long length = randomAccessFile.length();
            randomAccessFile.seek(Math.max(0L, length - 4194304));
            long jMin = Math.min(length, 4194304L);
            byte[] bArr = new byte[8192];
            while (jMin > 0) {
                int i = randomAccessFile.read(bArr, 0, (int) Math.min(8192, jMin));
                if (i < 0) {
                    break;
                }
                zipOutputStream.write(bArr, 0, i);
                jMin -= i;
            }
            randomAccessFile.close();
            zipOutputStream.closeEntry();
        } catch (Throwable th) {
            try {
                randomAccessFile.close();
            } catch (Throwable th2) {
                th.addSuppressed(th2);
            }
            throw th;
        }
    }
}
