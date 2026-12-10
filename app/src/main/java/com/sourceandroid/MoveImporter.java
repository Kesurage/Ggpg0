package com.sourceandroid;

import java.io.File;
import java.io.IOException;
import java.io.Serializable;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.FileAttribute;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.UUID;
import java.util.function.Predicate;
import org.apache.commons.lang3.StringUtils;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
final class MoveImporter {
    static final String COMPLETE = ".sourceandroid-complete";
    private static final String JOURNAL = ".plan";
    static final String LEGACY_PORTAL2_COMPLETE = ".portal2android-complete";
    private static final String ORIGIN = ".sourceandroid-source";
    static final String PENDING = ".sourceandroid-move";

    interface Progress {
        void update(String str, int i) throws IOException;
    }

    MoveImporter() {
    }

    static final class MoveUnavailable extends IOException {
        MoveUnavailable(IOException iOException) {
            super(iOException.getMessage(), iOException);
        }
    }

    private static String destination(String str) {
        return GameFolder.destination(str);
    }

    private static void core(File file, String str) throws IOException {
        GameFolder.core(file, str);
    }

    static void move(File file, File file2, Progress progress) throws IOException {
        move(file, file2, GameContentProfile.PORTAL2, progress);
    }

    static void move(File file, File file2, GameContentProfile gameContentProfile, Progress progress) throws IOException {
        String str;
        String str2;
        String str3;
        List<String> listSelect;
        String string;
        boolean zEquals;
        String[] list;
        File file3;
        File file4;
        String str4;
        int i;
        progress.update("Checking core game files…", 0);
        File canonicalFile = file.getCanonicalFile();
        File canonicalFile2 = file2.getCanonicalFile();
        if (!canonicalFile.isDirectory() || canonicalFile.getPath().contains(StringUtils.LF) || canonicalFile.getPath().contains(StringUtils.CR)) {
            throw new IOException("Select a local game folder with a valid name.");
        }
        File file5 = new File(canonicalFile2, PENDING);
        File file6 = new File(file5, JOURNAL);
        File file7 = new File(file5, ".prepared");
        File file8 = new File(canonicalFile2, ORIGIN);
        if (new File(file5, ".done").isFile()) {
            clearFinishedStage(file5);
        }
        if (file5.isDirectory() && file5.list() != null && file5.list().length == 0) {
            Files.delete(file5.toPath());
        }
        boolean zExists = file5.exists();
        String str5 = "SourceAndroid content v1\n";
        String str6 = COMPLETE;
        if (!zExists && (canonicalFile.equals(canonicalFile2) || (file8.isFile() && new String(Files.readAllBytes(file8.toPath()), StandardCharsets.UTF_8).equals(canonicalFile.getPath()) && !GameFolder.complete(gameContentProfile, GameFolder.select(canonicalFile))))) {
            GameFolder.check(gameContentProfile, canonicalFile2);
            Storage.atomicText(file8, canonicalFile.getPath());
            Storage.atomicText(new File(canonicalFile2, COMPLETE), "SourceAndroid content v1\n");
            progress.update("Game files are ready.", 100);
            return;
        }
        if (canonicalFile.toPath().startsWith(canonicalFile2.toPath())) {
            throw new IOException("Select a separate game parent folder, or select srceng itself to use existing files.");
        }
        if (file6.isFile()) {
            List<String> allLines = Files.readAllLines(file6.toPath(), StandardCharsets.UTF_8);
            str3 = "Game files are ready.";
            if (allLines.size() < 8 || !allLines.get(0).equals(canonicalFile.getPath())) {
                StringBuilder sb = new StringBuilder("Finish the interrupted move by selecting its original parent folder: ");
                Object obj = file5;
                if (!allLines.isEmpty()) {
                    obj = (Serializable) allLines.get(0);
                }
                throw new IOException(sb.append(obj).toString());
            }
            string = allLines.get(1);
            str = "owned";
            zEquals = allLines.get(2).equals("owned");
            str2 = ".done";
            listSelect = new ArrayList(allLines.subList(3, allLines.size()));
            if (!string.matches("[a-f0-9-]{36}")) {
                throw new IOException("Invalid pending move record; files were preserved.");
            }
        } else {
            str = "owned";
            str2 = ".done";
            str3 = "Game files are ready.";
            if (file5.exists() && ((list = file5.list()) == null || Arrays.stream(list).anyMatch(new Predicate() { // from class: com.sourceandroid.MoveImporter$$ExternalSyntheticLambda0
                @Override // java.util.function.Predicate
                public final boolean test(Object obj2) {
                    return MoveImporter.lambda$move$0((String) obj2);
                }
            }))) {
                throw new IOException("Unrecognized pending move; files were preserved at " + file5);
            }
            listSelect = GameFolder.select(canonicalFile);
            Iterator it = listSelect.iterator();
            while (it.hasNext()) {
                if (canonicalFile2.toPath().startsWith(new File(canonicalFile, (String) it.next()).toPath())) {
                    throw new IOException("Select a separate game parent folder, or select the destination itself to use existing files.");
                }
            }
            string = UUID.randomUUID().toString();
            zEquals = new File(canonicalFile2, COMPLETE).isFile() || new File(canonicalFile2, LEGACY_PORTAL2_COMPLETE).isFile();
        }
        boolean z = zEquals;
        HashSet hashSet = new HashSet();
        Iterator it2 = listSelect.iterator();
        while (it2.hasNext()) {
            Iterator it3 = it2;
            String str7 = (String) it2.next();
            String str8 = str5;
            String strDestination = destination(str7);
            if (strDestination == null || !hashSet.add(strDestination)) {
                throw new IOException("Duplicate or invalid game folder: " + str7);
            }
            str5 = str8;
            it2 = it3;
        }
        String str9 = str5;
        if (!GameFolder.complete(gameContentProfile, hashSet)) {
            throw new IOException("Missing required game folders for " + gameContentProfile.displayName);
        }
        File file9 = new File(canonicalFile2, ".sourceandroid-previous-" + string);
        if (file7.isFile()) {
            file3 = file9;
            file4 = file8;
            str4 = COMPLETE;
            i = 0;
        } else {
            Iterator it4 = listSelect.iterator();
            while (it4.hasNext()) {
                Iterator it5 = it4;
                String str10 = (String) it4.next();
                String str11 = str6;
                File file10 = new File(canonicalFile, str10);
                File file11 = file8;
                File file12 = file9;
                File file13 = new File(file5, destination(str10));
                if (file10.exists() && file13.exists()) {
                    throw new IOException("Both source and staged folders exist: " + str10 + ". Neither was overwritten.");
                }
                if (!file10.exists()) {
                    file10 = file13;
                }
                core(file10, str10);
                it4 = it5;
                str6 = str11;
                file8 = file11;
                file9 = file12;
            }
            file3 = file9;
            file4 = file8;
            str4 = str6;
            progress.update("Preparing direct move…", 10);
            Storage.mkdir(file5);
            try {
                i = 0;
                File file14 = Files.createTempDirectory(canonicalFile.toPath(), ".sourceandroid-move-", new FileAttribute[0]).toFile();
                File file15 = new File(file5, file14.getName());
                try {
                    rename(file14, file15);
                    rename(file15, file14);
                    if (!file6.isFile()) {
                        Storage.atomicText(file6, canonicalFile.getPath() + StringUtils.LF + string + StringUtils.LF + (z ? str : "preserve") + StringUtils.LF + String.join(StringUtils.LF, listSelect) + StringUtils.LF);
                    }
                    int i2 = 0;
                    for (String str12 : listSelect) {
                        int i3 = i2 + 1;
                        progress.update("Moving folder " + i3 + " of " + listSelect.size() + " · " + str12, ((i2 * 50) / listSelect.size()) + 10);
                        File file16 = new File(canonicalFile, str12);
                        File file17 = new File(file5, destination(str12));
                        if (!file17.exists()) {
                            rename(file16, file17);
                        }
                        i2 = i3;
                    }
                    Storage.atomicText(file7, "ready\n");
                } finally {
                    Files.deleteIfExists(file14.toPath());
                    Files.deleteIfExists(file15.toPath());
                }
            } catch (IOException e) {
                if (!file6.isFile()) {
                    throw new MoveUnavailable(e);
                }
                throw e;
            }
        }
        Iterator it6 = listSelect.iterator();
        int i4 = i;
        while (it6.hasNext()) {
            String str13 = (String) it6.next();
            String strDestination2 = destination(str13);
            File file18 = new File(file5, strDestination2);
            File file19 = new File(canonicalFile2, strDestination2);
            File file20 = file3;
            File file21 = new File(file20, strDestination2);
            Iterator it7 = it6;
            int i5 = i4 + 1;
            progress.update("Activating folder " + i5 + " of " + listSelect.size() + " · " + str13, ((i4 * 25) / listSelect.size()) + 60);
            core(file18.exists() ? file18 : file19, str13);
            if (file18.exists()) {
                if (file19.exists()) {
                    Storage.mkdir(file20);
                    rename(file19, file21);
                }
                rename(file18, file19);
            }
            it6 = it7;
            i4 = i5;
            file3 = file20;
        }
        File file22 = file3;
        Storage.atomicText(file4, canonicalFile.getPath());
        Storage.atomicText(new File(canonicalFile2, str4), str9);
        progress.update("Finishing · clearing previous installation…", 90);
        if (z && file22.exists()) {
            Storage.delete(file22);
        }
        Storage.atomicText(new File(file5, str2), "complete\n");
        clearFinishedStage(file5);
        progress.update(str3, 100);
    }

    static /* synthetic */ boolean lambda$move$0(String str) {
        return !str.equals(".plan.tmp");
    }

    private static void clearFinishedStage(File file) throws IOException {
        String[] list = file.list();
        if (list != null) {
            for (String str : list) {
                Storage.delete(new File(file, str));
            }
        }
        Files.delete(file.toPath());
    }

    private static void rename(File file, File file2) throws IOException {
        Storage.mkdir(file2.getParentFile());
        Files.move(file.toPath(), file2.toPath(), StandardCopyOption.ATOMIC_MOVE);
    }
}
