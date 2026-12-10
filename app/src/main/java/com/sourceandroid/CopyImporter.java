package com.sourceandroid;

import com.sourceandroid.MoveImporter;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
final class CopyImporter {
    private long completed;
    private final ArrayList<Item> items;
    private long lastUpdate;
    private final GameContentProfile profile;
    private final MoveImporter.Progress progress;
    private final Source source;
    private long total;
    private boolean unknown;

    interface Source {
        String identity();

        List<Entry> list(String str) throws IOException;

        InputStream open(String str) throws IOException;

        String root();
    }

    static final class Entry {
        final boolean directory;
        final String id;
        final long modified;
        final String name;
        final long size;

        Entry(String str, String str2, boolean z, long j, long j2) {
            this.id = str;
            this.name = str2;
            this.directory = z;
            this.size = j;
            this.modified = j2;
        }
    }

    private static final class Item {
        final Entry entry;
        final String path;

        Item(Entry entry, String str) {
            this.entry = entry;
            this.path = str;
        }

        String stamp() {
            return CopyImporter.encode(this.path) + " " + CopyImporter.encode(this.entry.id) + " " + this.entry.size + " " + this.entry.modified;
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public static String encode(String str) {
        return Base64.getEncoder().encodeToString(str.getBytes(StandardCharsets.UTF_8));
    }

    static File staging(File file) {
        return new File(file.getParentFile(), ".sourceandroid-copy-" + file.getName());
    }

    CopyImporter(Source source, MoveImporter.Progress progress) {
        this(GameContentProfile.PORTAL2, source, progress);
    }

    CopyImporter(GameContentProfile gameContentProfile, Source source, MoveImporter.Progress progress) {
        this.items = new ArrayList<>();
        this.profile = gameContentProfile == null ? GameContentProfile.PORTAL2 : gameContentProfile;
        this.source = source;
        this.progress = progress;
    }

    private void report(String str, int i, boolean z) throws IOException {
        long jNanoTime = System.nanoTime();
        if (z || jNanoTime - this.lastUpdate > 250000000) {
            this.lastUpdate = jNanoTime;
            this.progress.update(str, i);
        }
    }

    private List<Entry> children(String str) throws IOException {
        List<Entry> list = this.source.list(str);
        HashSet hashSet = new HashSet();
        for (Entry entry : list) {
            if (entry.name == null || entry.name.isEmpty() || entry.name.equals(".") || entry.name.equals("..") || entry.name.contains("/") || entry.name.contains("\\") || entry.name.indexOf(0) >= 0 || !hashSet.add(entry.name)) {
                throw new IOException("Invalid or duplicate filename in selected folder.");
            }
        }
        return list;
    }

    private Map<String, Entry> gameFolders() throws IOException {
        HashMap map = new HashMap();
        Source source = this.source;
        for (Entry entry : source.list(source.root())) {
            if (entry.directory && entry.name != null && GameFolder.destination(entry.name) != null && map.put(entry.name, entry) != null) {
                throw new IOException("Duplicate game folder in selected folder: " + entry.name);
            }
        }
        TreeMap treeMap = new TreeMap();
        for (String str : GameFolder.select(map.keySet())) {
            treeMap.put(GameFolder.destination(str), (Entry) map.get(str));
        }
        return treeMap;
    }

    private void scan(String str, String str2, int i) throws IOException {
        if (i > 32) {
            throw new IOException("Selected folders are nested too deeply.");
        }
        report("Scanning files · " + this.items.size() + " found…", -1, false);
        for (Entry entry : children(str)) {
            String str3 = str2 + "/" + entry.name;
            if (entry.directory) {
                scan(entry.id, str3, 1 + i);
            } else {
                if (this.items.size() >= 200000) {
                    throw new IOException("Too many files in selected folder.");
                }
                this.items.add(new Item(entry, str3));
                if (entry.size < 0) {
                    this.unknown = true;
                } else {
                    this.total = Math.addExact(this.total, entry.size);
                }
            }
        }
    }

    /* JADX WARN: Code restructure failed: missing block: B:63:0x01b0, code lost:
    
        r10 = r20;
        r6 = r21;
     */
    /* JADX WARN: Removed duplicated region for block: B:148:0x040c A[Catch: all -> 0x04c2, TryCatch #0 {all -> 0x04c2, blocks: (B:145:0x0401, B:146:0x0403, B:148:0x040c, B:153:0x045d, B:152:0x043f), top: B:209:0x0401, outer: #5 }] */
    /* JADX WARN: Removed duplicated region for block: B:158:0x047a A[Catch: all -> 0x04ee, TRY_ENTER, TryCatch #6 {all -> 0x04ee, blocks: (B:125:0x035e, B:126:0x0364, B:128:0x036a, B:130:0x0386, B:132:0x0398, B:134:0x039e, B:136:0x03a6, B:140:0x03bb, B:142:0x03cd, B:158:0x047a, B:159:0x047d, B:177:0x04db, B:176:0x04d8, B:172:0x04d2, B:143:0x03fa, B:156:0x0475, B:168:0x04cd, B:167:0x04ca, B:145:0x0401, B:146:0x0403, B:148:0x040c, B:153:0x045d, B:152:0x043f, B:163:0x04c4), top: B:221:0x035e, inners: #2, #5 }] */
    /* JADX WARN: Removed duplicated region for block: B:253:0x046e A[EDGE_INSN: B:253:0x046e->B:155:0x046e BREAK  A[LOOP:8: B:146:0x0403->B:154:0x0460], SYNTHETIC] */
    /* JADX WARN: Removed duplicated region for block: B:260:0x0261 A[SYNTHETIC] */
    /* JADX WARN: Removed duplicated region for block: B:262:0x0278 A[SYNTHETIC] */
    /*
        Code decompiled incorrectly, please refer to instructions dump.
        To view partially-correct add '--show-bad-code' argument
    */
    void copy(java.io.File r29) throws java.io.IOException, java.lang.NumberFormatException {
        /*
            Method dump skipped, instructions count: 1465
            To view this dump add '--comments-level debug' option
        */
        throw new UnsupportedOperationException("Method not decompiled: com.sourceandroid.CopyImporter.copy(java.io.File):void");
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$copy$0(String str, int i) throws IOException {
        this.progress.update(str, (i / 10) + 90);
    }
}
