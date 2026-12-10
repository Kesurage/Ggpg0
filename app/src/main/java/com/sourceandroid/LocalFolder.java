package com.sourceandroid;

import android.content.Context;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.os.storage.StorageManager;
import android.os.storage.StorageVolume;
import android.provider.DocumentsContract;
import java.io.BufferedReader;
import java.io.File;
import java.io.FileReader;
import java.io.IOException;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
final class LocalFolder {
    LocalFolder() {
    }

    static boolean hasAccess(Context context) {
        return Build.VERSION.SDK_INT >= 30 ? Environment.isExternalStorageManager() : context.checkSelfPermission("android.permission.WRITE_EXTERNAL_STORAGE") == 0;
    }

    static File destination(Context context) throws IOException {
        File file = new File(Environment.getExternalStorageDirectory(), "srceng");
        Storage.mkdir(file);
        return file.getCanonicalFile();
    }

    static File resolve(Context context, Uri uri) throws IOException {
        if (!"content".equals(uri.getScheme()) || !"com.android.externalstorage.documents".equals(uri.getAuthority()) || !DocumentsContract.isTreeUri(uri)) {
            throw new IOException("Choose the folder under Internal storage. Cloud and other file providers cannot do a direct move.");
        }
        String treeDocumentId = DocumentsContract.getTreeDocumentId(uri);
        if (!treeDocumentId.startsWith("primary:")) {
            throw new IOException("Fast move requires internal shared storage. USB and SD-card transfers require copying first.");
        }
        File canonicalFile = Environment.getExternalStorageDirectory().getCanonicalFile();
        File fileChild = Storage.child(canonicalFile, treeDocumentId.substring("primary:".length()));
        File canonicalFile2 = new File(canonicalFile, "Android").getCanonicalFile();
        if (fileChild.equals(canonicalFile2) || fileChild.toPath().startsWith(canonicalFile2.toPath())) {
            throw new IOException("Select your game folder outside Android/data.");
        }
        return fileChild;
    }

    static File path(Context context, Uri uri) throws IOException {
        String lastPathSegment;
        String strSubstring;
        if (uri == null) {
            throw new IOException("No folder was selected.");
        }
        if ("file".equals(uri.getScheme())) {
            File file = new File(uri.getPath());
            if (file.isDirectory()) {
                return file.getCanonicalFile();
            }
            throw new IOException("Folder does not exist: " + uri.getPath());
        }
        if (!"content".equals(uri.getScheme())) {
            throw new IOException("Unsupported URI scheme: " + uri.getScheme());
        }
        try {
            if (DocumentsContract.isTreeUri(uri)) {
                lastPathSegment = DocumentsContract.getTreeDocumentId(uri);
            } else if (DocumentsContract.isDocumentUri(context, uri)) {
                lastPathSegment = DocumentsContract.getDocumentId(uri);
            } else {
                lastPathSegment = uri.getLastPathSegment();
            }
        } catch (Throwable unused) {
            lastPathSegment = uri.getLastPathSegment();
        }
        if (lastPathSegment == null || lastPathSegment.isEmpty()) {
            throw new IOException("Cannot determine selected folder from " + uri);
        }
        String strDecode = Uri.decode(lastPathSegment);
        if (strDecode.startsWith("raw:")) {
            strDecode = strDecode.substring(4);
        }
        File file2 = new File(strDecode);
        if (file2.isDirectory()) {
            return file2.getCanonicalFile();
        }
        int iIndexOf = strDecode.indexOf(58);
        if (iIndexOf >= 0) {
            String strSubstring2 = strDecode.substring(0, iIndexOf);
            strSubstring = strDecode.substring(iIndexOf + 1);
            strDecode = strSubstring2;
        } else {
            strSubstring = "";
        }
        if (strDecode.isEmpty() && !strSubstring.isEmpty()) {
            strDecode = "primary";
        }
        File fileVolume = volume(context, strDecode, strSubstring);
        if (strSubstring == null || strSubstring.isEmpty()) {
            return fileVolume;
        }
        File file3 = new File(fileVolume, strSubstring);
        if (file3.exists()) {
            return file3.getCanonicalFile();
        }
        try {
            return Storage.child(fileVolume, strSubstring);
        } catch (IOException unused2) {
            return fileVolume;
        }
    }

    private static File volume(Context context, String str) throws IOException {
        return volume(context, str, "");
    }

    private static File getVolumeDirectory(StorageVolume storageVolume) {
        Object obj;
        Object obj2;
        if (storageVolume == null) {
            return null;
        }
        if (Build.VERSION.SDK_INT >= 30) {
            try {
                File directory = storageVolume.getDirectory();
                if (directory != null) {
                    if (directory.isDirectory()) {
                        return directory;
                    }
                }
            } catch (Throwable unused) {
            }
        }
        try {
            File file = (File) storageVolume.getClass().getMethod("getPathFile", new Class[0]).invoke(storageVolume, new Object[0]);
            if (file != null) {
                if (file.isDirectory()) {
                    return file;
                }
            }
        } catch (Throwable unused2) {
        }
        try {
            String str = (String) storageVolume.getClass().getMethod("getPath", new Class[0]).invoke(storageVolume, new Object[0]);
            if (str != null) {
                File file2 = new File(str);
                if (file2.isDirectory()) {
                    return file2;
                }
            }
        } catch (Throwable unused3) {
        }
        try {
            Field declaredField = StorageVolume.class.getDeclaredField("mPath");
            declaredField.setAccessible(true);
            obj2 = declaredField.get(storageVolume);
        } catch (Throwable unused4) {
        }
        if ((obj2 instanceof File) && ((File) obj2).isDirectory()) {
            return (File) obj2;
        }
        if ((obj2 instanceof String) && new File((String) obj2).isDirectory()) {
            return new File((String) obj2);
        }
        try {
            Field declaredField2 = StorageVolume.class.getDeclaredField("mInternalPath");
            declaredField2.setAccessible(true);
            obj = declaredField2.get(storageVolume);
        } catch (Throwable unused5) {
        }
        if ((obj instanceof File) && ((File) obj).isDirectory()) {
            return (File) obj;
        }
        if ((obj instanceof String) && new File((String) obj).isDirectory()) {
            return new File((String) obj);
        }
        if (storageVolume.isPrimary()) {
            return Environment.getExternalStorageDirectory();
        }
        if (storageVolume.getUuid() != null) {
            File file3 = new File("/storage", storageVolume.getUuid());
            if (file3.isDirectory()) {
                return file3;
            }
        }
        return null;
    }

    /* JADX WARN: Code restructure failed: missing block: B:30:0x0083, code lost:
    
        if (r5.toLowerCase(java.util.Locale.ROOT).contains("mumu") != false) goto L31;
     */
    /* JADX WARN: Code restructure failed: missing block: B:40:0x00b9, code lost:
    
        if (r10.toLowerCase(java.util.Locale.ROOT).contains(r5.toLowerCase(java.util.Locale.ROOT)) != false) goto L41;
     */
    /*
        Code decompiled incorrectly, please refer to instructions dump.
        To view partially-correct add '--show-bad-code' argument
    */
    private static boolean matchesVolume(android.os.storage.StorageVolume r8, java.lang.String r9, android.content.Context r10) {
        /*
            java.lang.String r0 = "mumu"
            java.lang.String r1 = "shared"
            r2 = 0
            if (r9 == 0) goto Le4
            boolean r3 = r9.isEmpty()
            if (r3 == 0) goto Lf
            goto Le4
        Lf:
            java.lang.String r3 = "$"
            java.lang.String r4 = ""
            java.lang.String r5 = r9.replace(r3, r4)
            java.lang.String r5 = r5.trim()
            java.lang.String r6 = r8.getUuid()
            boolean r6 = r9.equalsIgnoreCase(r6)
            r7 = 1
            if (r6 != 0) goto Le3
            java.lang.String r6 = r8.getUuid()
            boolean r6 = r5.equalsIgnoreCase(r6)
            if (r6 == 0) goto L32
            goto Le3
        L32:
            java.lang.String r10 = r8.getDescription(r10)     // Catch: java.lang.Throwable -> L86
            if (r10 == 0) goto L86
            boolean r6 = r9.equalsIgnoreCase(r10)     // Catch: java.lang.Throwable -> L86
            if (r6 != 0) goto L85
            boolean r6 = r5.equalsIgnoreCase(r10)     // Catch: java.lang.Throwable -> L86
            if (r6 == 0) goto L45
            goto L85
        L45:
            java.lang.String r10 = r10.replace(r3, r4)     // Catch: java.lang.Throwable -> L86
            java.lang.String r10 = r10.trim()     // Catch: java.lang.Throwable -> L86
            boolean r3 = r5.equalsIgnoreCase(r10)     // Catch: java.lang.Throwable -> L86
            if (r3 == 0) goto L54
            return r7
        L54:
            java.util.Locale r3 = java.util.Locale.ROOT     // Catch: java.lang.Throwable -> L86
            java.lang.String r3 = r10.toLowerCase(r3)     // Catch: java.lang.Throwable -> L86
            boolean r3 = r3.contains(r1)     // Catch: java.lang.Throwable -> L86
            if (r3 == 0) goto L6d
            java.util.Locale r3 = java.util.Locale.ROOT     // Catch: java.lang.Throwable -> L86
            java.lang.String r3 = r5.toLowerCase(r3)     // Catch: java.lang.Throwable -> L86
            boolean r1 = r3.contains(r1)     // Catch: java.lang.Throwable -> L86
            if (r1 == 0) goto L6d
            return r7
        L6d:
            java.util.Locale r1 = java.util.Locale.ROOT     // Catch: java.lang.Throwable -> L86
            java.lang.String r10 = r10.toLowerCase(r1)     // Catch: java.lang.Throwable -> L86
            boolean r10 = r10.contains(r0)     // Catch: java.lang.Throwable -> L86
            if (r10 == 0) goto L86
            java.util.Locale r10 = java.util.Locale.ROOT     // Catch: java.lang.Throwable -> L86
            java.lang.String r10 = r5.toLowerCase(r10)     // Catch: java.lang.Throwable -> L86
            boolean r10 = r10.contains(r0)     // Catch: java.lang.Throwable -> L86
            if (r10 == 0) goto L86
        L85:
            return r7
        L86:
            java.lang.Class r10 = r8.getClass()     // Catch: java.lang.Throwable -> Lbc
            java.lang.String r0 = "getId"
            java.lang.Class[] r1 = new java.lang.Class[r2]     // Catch: java.lang.Throwable -> Lbc
            java.lang.reflect.Method r10 = r10.getMethod(r0, r1)     // Catch: java.lang.Throwable -> Lbc
            java.lang.Object[] r0 = new java.lang.Object[r2]     // Catch: java.lang.Throwable -> Lbc
            java.lang.Object r10 = r10.invoke(r8, r0)     // Catch: java.lang.Throwable -> Lbc
            java.lang.String r10 = (java.lang.String) r10     // Catch: java.lang.Throwable -> Lbc
            if (r10 == 0) goto Lbc
            boolean r0 = r9.equalsIgnoreCase(r10)     // Catch: java.lang.Throwable -> Lbc
            if (r0 != 0) goto Lbb
            boolean r0 = r5.equalsIgnoreCase(r10)     // Catch: java.lang.Throwable -> Lbc
            if (r0 == 0) goto La9
            goto Lbb
        La9:
            java.util.Locale r0 = java.util.Locale.ROOT     // Catch: java.lang.Throwable -> Lbc
            java.lang.String r10 = r10.toLowerCase(r0)     // Catch: java.lang.Throwable -> Lbc
            java.util.Locale r0 = java.util.Locale.ROOT     // Catch: java.lang.Throwable -> Lbc
            java.lang.String r0 = r5.toLowerCase(r0)     // Catch: java.lang.Throwable -> Lbc
            boolean r10 = r10.contains(r0)     // Catch: java.lang.Throwable -> Lbc
            if (r10 == 0) goto Lbc
        Lbb:
            return r7
        Lbc:
            java.io.File r8 = getVolumeDirectory(r8)
            if (r8 == 0) goto Le2
            java.lang.String r10 = r8.getName()
            boolean r10 = r9.equalsIgnoreCase(r10)
            if (r10 != 0) goto Le1
            java.lang.String r10 = r8.getName()
            boolean r10 = r5.equalsIgnoreCase(r10)
            if (r10 == 0) goto Ld7
            goto Le1
        Ld7:
            java.lang.String r8 = r8.getPath()
            boolean r8 = r9.equalsIgnoreCase(r8)
            if (r8 == 0) goto Le2
        Le1:
            return r7
        Le2:
            return r2
        Le3:
            return r7
        Le4:
            return r2
        */
        throw new UnsupportedOperationException("Method not decompiled: com.sourceandroid.LocalFolder.matchesVolume(android.os.storage.StorageVolume, java.lang.String, android.content.Context):boolean");
    }

    private static File volume(Context context, String str, String str2) throws IOException {
        File[] fileArrListFiles;
        File volumeDirectory;
        File volumeDirectory2;
        StorageManager storageManager;
        if (str == null || str.isEmpty() || "primary".equalsIgnoreCase(str)) {
            return Environment.getExternalStorageDirectory().getCanonicalFile();
        }
        if ("home".equalsIgnoreCase(str)) {
            return new File(Environment.getExternalStorageDirectory(), Environment.DIRECTORY_DOCUMENTS).getCanonicalFile();
        }
        String strTrim = str.replace("$", "").trim();
        try {
            storageManager = (StorageManager) context.getSystemService(StorageManager.class);
        } catch (Throwable unused) {
        }
        List<StorageVolume> storageVolumes = storageManager != null ? storageManager.getStorageVolumes() : null;
        if (storageVolumes != null) {
            for (StorageVolume storageVolume : storageVolumes) {
                if (matchesVolume(storageVolume, str, context) && (volumeDirectory2 = getVolumeDirectory(storageVolume)) != null && volumeDirectory2.isDirectory()) {
                    return volumeDirectory2.getCanonicalFile();
                }
            }
            ArrayList arrayList = new ArrayList();
            for (StorageVolume storageVolume2 : storageVolumes) {
                if (!storageVolume2.isPrimary()) {
                    arrayList.add(storageVolume2);
                }
            }
            if (arrayList.size() == 1 && (volumeDirectory = getVolumeDirectory((StorageVolume) arrayList.get(0))) != null && volumeDirectory.isDirectory()) {
                return volumeDirectory.getCanonicalFile();
            }
        }
        int i = 3;
        ArrayList<File> arrayList2 = new ArrayList(Arrays.asList(new File(str), new File("/storage", str), new File("/storage", strTrim), new File("/mnt/shared", str), new File("/mnt/shared", strTrim), new File("/mnt/shared"), new File("/mnt/shared/MuMuShared"), new File("/mnt/shared_folder"), new File("/mnt/windows"), new File("/mnt/media_rw", str), new File("/mnt/media_rw", strTrim), new File("/mnt", str), new File("/mnt", strTrim), new File(Environment.getExternalStorageDirectory(), str), new File(Environment.getExternalStorageDirectory(), strTrim), new File("/sdcard", str), new File("/sdcard", strTrim), new File("/storage/emulated/0", str), new File("/storage/emulated/0", strTrim)));
        File file = new File("/mnt/media_rw");
        if (file.isDirectory() && (fileArrListFiles = file.listFiles()) != null) {
            Collections.addAll(arrayList2, fileArrListFiles);
        }
        for (File file2 : arrayList2) {
            if (file2.isDirectory()) {
                return file2.getCanonicalFile();
            }
        }
        try {
            BufferedReader bufferedReader = new BufferedReader(new FileReader("/proc/mounts"));
            File file3 = null;
            while (true) {
                try {
                    String line = bufferedReader.readLine();
                    if (line != null) {
                        String[] strArrSplit = line.split("\\s+");
                        if (strArrSplit.length >= i) {
                            String str3 = strArrSplit[0];
                            String str4 = strArrSplit[1];
                            String str5 = strArrSplit[2];
                            if (str4.endsWith("/" + str) || str4.endsWith("/" + strTrim) || str4.equalsIgnoreCase(str)) {
                                File file4 = new File(str4);
                                if (file4.isDirectory()) {
                                    File canonicalFile = file4.getCanonicalFile();
                                    bufferedReader.close();
                                    return canonicalFile;
                                }
                            }
                            if (str5.equals("9p") || str5.equals("vboxsf") || str5.equals("virtiofs") || str3.toLowerCase(Locale.ROOT).contains("shared") || str3.toLowerCase(Locale.ROOT).contains("mumu") || str4.toLowerCase(Locale.ROOT).contains("shared") || str4.toLowerCase(Locale.ROOT).contains("mumu")) {
                                File file5 = new File(str4);
                                if (!file5.isDirectory()) {
                                    continue;
                                } else {
                                    if (str2 != null && !str2.isEmpty() && new File(file5, str2).exists()) {
                                        File canonicalFile2 = file5.getCanonicalFile();
                                        bufferedReader.close();
                                        return canonicalFile2;
                                    }
                                    if (file3 == null) {
                                        file3 = file5;
                                    }
                                }
                            }
                        }
                        i = 3;
                    } else {
                        if (file3 != null) {
                            File canonicalFile3 = file3.getCanonicalFile();
                            bufferedReader.close();
                            return canonicalFile3;
                        }
                        bufferedReader.close();
                    }
                } finally {
                }
            }
        } catch (Throwable unused2) {
        }
        if (str2 != null && !str2.isEmpty()) {
            for (String str6 : volumes(context)) {
                if (new File(str6, str2).exists()) {
                    return new File(str6).getCanonicalFile();
                }
            }
        }
        StringBuilder sb = new StringBuilder("Storage volume '");
        sb.append(str).append("' is not accessible as a local directory.\n\nDetected storage on this device:\n");
        if (storageVolumes != null && !storageVolumes.isEmpty()) {
            for (StorageVolume storageVolume3 : storageVolumes) {
                sb.append("• ").append(storageVolume3.getDescription(context)).append(" [UUID: ").append(storageVolume3.getUuid()).append(", primary: ").append(storageVolume3.isPrimary()).append(", path: ").append(getVolumeDirectory(storageVolume3)).append("]\n");
            }
        } else {
            sb.append("• None reported by StorageManager\n");
        }
        sb.append("\nTip: Use 'Play from Folder' and select one of the detected folders or type the path directly.");
        throw new IOException(sb.toString());
    }

    static List<String> volumes(Context context) {
        ArrayList arrayList = new ArrayList();
        try {
            StorageManager storageManager = (StorageManager) context.getSystemService(StorageManager.class);
            if (storageManager != null) {
                Iterator<StorageVolume> it = storageManager.getStorageVolumes().iterator();
                while (it.hasNext()) {
                    File volumeDirectory = getVolumeDirectory(it.next());
                    if (volumeDirectory != null && volumeDirectory.isDirectory() && !arrayList.contains(volumeDirectory.getPath())) {
                        arrayList.add(volumeDirectory.getPath());
                    }
                }
            }
        } catch (Throwable unused) {
        }
        try {
            BufferedReader bufferedReader = new BufferedReader(new FileReader("/proc/mounts"));
            while (true) {
                try {
                    String line = bufferedReader.readLine();
                    if (line == null) {
                        break;
                    }
                    String[] strArrSplit = line.split("\\s+");
                    if (strArrSplit.length >= 3) {
                        String str = strArrSplit[0];
                        String str2 = strArrSplit[1];
                        String str3 = strArrSplit[2];
                        if (str3.equals("9p") || str3.equals("vboxsf") || str3.equals("virtiofs") || str.toLowerCase(Locale.ROOT).contains("shared") || str.toLowerCase(Locale.ROOT).contains("mumu") || str2.toLowerCase(Locale.ROOT).contains("mumu") || str2.toLowerCase(Locale.ROOT).contains("shared")) {
                            File file = new File(str2);
                            if (file.isDirectory() && !arrayList.contains(file.getPath())) {
                                arrayList.add(file.getPath());
                            }
                        }
                    }
                } finally {
                }
            }
            bufferedReader.close();
        } catch (Throwable unused2) {
        }
        String[] strArr = {new File(Environment.getExternalStorageDirectory(), "$MuMu12Shared").getPath(), new File(Environment.getExternalStorageDirectory(), "MuMu12Shared").getPath(), new File(Environment.getExternalStorageDirectory(), "$MuMuShared").getPath(), new File(Environment.getExternalStorageDirectory(), "srceng").getPath(), new File(Environment.getExternalStorageDirectory(), "Download/srceng").getPath(), "/sdcard/$MuMu12Shared", "/sdcard/MuMu12Shared", "/sdcard/$MuMuShared", "/storage/$MuMu12Shared", "/storage/MuMu12Shared", "/mnt/shared", "/mnt/shared/MuMuShared", "/mnt/shared_folder", "/mnt/windows"};
        for (int i = 0; i < 14; i++) {
            File file2 = new File(strArr[i]);
            if (file2.isDirectory() && !arrayList.contains(file2.getPath())) {
                arrayList.add(file2.getPath());
            }
        }
        return arrayList;
    }
}
