package com.sourceandroid;

import android.content.Context;
import android.content.SharedPreferences;
import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.List;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
public final class SteamInstallBridge {
    private static final String PREFS = "steam_content_handoff";

    private SteamInstallBridge() {
    }

    private static SharedPreferences journal(Context context) {
        return context.getSharedPreferences(PREFS, 0);
    }

    public static boolean pending(Context context) {
        return journal(context).contains("token");
    }

    public static String owner(Context context) {
        return journal(context).getString("profile", "");
    }

    public static boolean isDepotInstalled(File file, String str) {
        if (file == null) {
            return false;
        }
        File file2 = new File(file, str);
        if (!file2.isDirectory()) {
            return false;
        }
        for (GameContentProfile gameContentProfile : GameContentProfile.all()) {
            if (gameContentProfile.gameDir.equalsIgnoreCase(str)) {
                return new File(file2, "gameinfo.txt").isFile() || !(gameContentProfile.primary == null || gameContentProfile.primary.coreVpkRelPath == null || !new File(file, gameContentProfile.primary.coreVpkRelPath).isFile());
            }
        }
        return true;
    }

    public static List<ContentComponent> stagedDepots(GameContentProfile gameContentProfile, File file, List<String> list) {
        ArrayList arrayList = new ArrayList();
        for (ContentComponent contentComponent : gameContentProfile.depots) {
            if (contentComponent != gameContentProfile.primary && isDepotInstalled(file, contentComponent.dirName)) {
                list.add(contentComponent.dirName);
            } else {
                arrayList.add(contentComponent);
            }
        }
        return arrayList;
    }

    /* JADX WARN: Removed duplicated region for block: B:22:0x0075  */
    /*
        Code decompiled incorrectly, please refer to instructions dump.
        To view partially-correct add '--show-bad-code' argument
    */
    public static void install(android.content.Context r6, java.io.File r7, java.lang.String r8, java.lang.String r9) throws java.lang.Exception {
        /*
            android.content.SharedPreferences r0 = journal(r6)
            boolean r1 = pending(r6)
            java.lang.String r2 = "token"
            if (r1 == 0) goto L2b
            java.lang.String r1 = ""
            java.lang.String r1 = r0.getString(r2, r1)
            boolean r1 = r9.equals(r1)
            if (r1 == 0) goto L23
            java.lang.String r1 = owner(r6)
            boolean r1 = r8.equals(r1)
            if (r1 == 0) goto L23
            goto L2b
        L23:
            java.io.IOException r6 = new java.io.IOException
            java.lang.String r7 = "Another Steam installation needs recovery"
            r6.<init>(r7)
            throw r6
        L2b:
            com.sourceandroid.GameContentProfile r1 = com.sourceandroid.GameContentProfile.require(r8)
            boolean r3 = r7.isDirectory()
            if (r3 == 0) goto Lc2
            boolean r3 = com.sourceandroid.Storage.usesSharedContent(r6)
            if (r3 == 0) goto L4f
            java.io.File r6 = com.sourceandroid.Storage.sharedRoot()
            java.lang.String r1 = r1.id
            java.lang.String r3 = "portal2"
            boolean r1 = r3.equals(r1)
            if (r1 == 0) goto L5b
            java.io.File r1 = new java.io.File
            r1.<init>(r6, r3)
            goto L5a
        L4f:
            java.io.File r1 = new java.io.File
            java.io.File r6 = com.sourceandroid.Storage.root(r6)
            java.lang.String r3 = "content"
            r1.<init>(r6, r3)
        L5a:
            r6 = r1
        L5b:
            com.sourceandroid.Storage.mkdir(r6)
            android.content.SharedPreferences$Editor r1 = r0.edit()
            android.content.SharedPreferences$Editor r9 = r1.putString(r2, r9)
            java.lang.String r1 = "profile"
            android.content.SharedPreferences$Editor r8 = r9.putString(r1, r8)
            r8.apply()
            java.io.File[] r7 = r7.listFiles()
            if (r7 == 0) goto Laa
            int r8 = r7.length
            r9 = 0
            r1 = r9
        L78:
            if (r1 >= r8) goto Laa
            r2 = r7[r1]
            boolean r3 = r2.isDirectory()
            if (r3 == 0) goto La7
            java.io.File r3 = new java.io.File
            java.lang.String r4 = r2.getName()
            r3.<init>(r6, r4)
            boolean r4 = r3.exists()
            if (r4 == 0) goto L95
            mergeDirectories(r2, r3)
            goto La7
        L95:
            java.nio.file.Path r2 = r2.toPath()
            java.nio.file.Path r3 = r3.toPath()
            r4 = 1
            java.nio.file.CopyOption[] r4 = new java.nio.file.CopyOption[r4]
            java.nio.file.StandardCopyOption r5 = java.nio.file.StandardCopyOption.ATOMIC_MOVE
            r4[r9] = r5
            java.nio.file.Files.move(r2, r3, r4)
        La7:
            int r1 = r1 + 1
            goto L78
        Laa:
            java.io.File r7 = new java.io.File
            java.lang.String r8 = ".sourceandroid-complete"
            r7.<init>(r6, r8)
            java.lang.String r6 = "SourceAndroid Steam install\n"
            com.sourceandroid.Storage.atomicText(r7, r6)
            android.content.SharedPreferences$Editor r6 = r0.edit()
            android.content.SharedPreferences$Editor r6 = r6.clear()
            r6.apply()
            return
        Lc2:
            java.io.IOException r6 = new java.io.IOException
            java.lang.String r7 = "Steam download payload directory is missing; retry the download"
            r6.<init>(r7)
            throw r6
        */
        throw new UnsupportedOperationException("Method not decompiled: com.sourceandroid.SteamInstallBridge.install(android.content.Context, java.io.File, java.lang.String, java.lang.String):void");
    }

    private static void mergeDirectories(File file, File file2) throws IOException {
        Storage.mkdir(file2);
        File[] fileArrListFiles = file.listFiles();
        if (fileArrListFiles == null) {
            return;
        }
        for (File file3 : fileArrListFiles) {
            File file4 = new File(file2, file3.getName());
            if (file3.isDirectory()) {
                mergeDirectories(file3, file4);
            } else {
                Files.move(file3.toPath(), file4.toPath(), StandardCopyOption.REPLACE_EXISTING);
            }
        }
    }

    public static void abandon(Context context, File file) throws Exception {
        SharedPreferences sharedPreferencesJournal = journal(context);
        if (pending(context)) {
            if (file.exists()) {
                Storage.delete(file);
            }
            sharedPreferencesJournal.edit().clear().apply();
        }
    }
}
