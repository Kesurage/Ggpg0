package com.sourceandroid;

import com.sourceandroid.SteamSession;
import com.sourceandroid.SteamTransfer;
import in.dragonbra.javasteam.enums.EDepotFileFlag;
import in.dragonbra.javasteam.protobufs.steamclient.SteammessagesPublishedfileSteamclient;
import in.dragonbra.javasteam.types.ChunkData;
import in.dragonbra.javasteam.types.DepotManifest;
import in.dragonbra.javasteam.types.FileData;
import in.dragonbra.javasteam.types.KeyValue;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import java.util.function.ToIntFunction;
import kotlinx.io.files.FileSystemKt;
import okhttp3.HttpUrl;
import okhttp3.Request;
import okhttp3.Response;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
final class SteamDownloads {
    private static final long RESERVE = 536870912;
    private long done;
    private final Progress progress;
    private final SteamSession steam;
    private long total;

    interface Progress {
        void update(String str, long j, long j2);
    }

    SteamDownloads(SteamSession steamSession, Progress progress) {
        this.steam = steamSession;
        this.progress = progress;
    }

    static final class Planned {
        final SteamSession.Depot depot;
        final FileData file;
        final String name;

        Planned(SteamSession.Depot depot, FileData fileData, String str) {
            this.depot = depot;
            this.file = fileData;
            this.name = str;
        }
    }

    List<String> game(GameContentProfile gameContentProfile, final String str, File file, File file2) throws Exception {
        int iAppId = SteamCatalog.appId(gameContentProfile);
        this.progress.update("Reading Steam depots for " + gameContentProfile.displayName + "…", 0L, 0L);
        ArrayList arrayList = new ArrayList();
        List<ContentComponent> listStagedDepots = SteamInstallBridge.stagedDepots(gameContentProfile, file2, arrayList);
        LinkedHashMap linkedHashMap = new LinkedHashMap();
        ArrayList<KeyValue> arrayList2 = new ArrayList(this.steam.app(iAppId).get("depots").getChildren());
        arrayList2.sort(Comparator.comparingInt(new ToIntFunction() { // from class: com.sourceandroid.SteamDownloads$$ExternalSyntheticLambda2
            @Override // java.util.function.ToIntFunction
            public final int applyAsInt(Object obj) {
                return SteamDownloads.lambda$game$0(str, (KeyValue) obj);
            }
        }));
        for (KeyValue keyValue : arrayList2) {
            if (keyValue.getName() != null && keyValue.getName().matches("[0-9]+") && SteamCatalog.depotMatches(keyValue, str) && SteamCatalog.proxyWanted(gameContentProfile, keyValue)) {
                int i = Integer.parseInt(keyValue.getName());
                this.progress.update("Reading Steam depot " + i + "…", 0L, 0L);
                SteamSession.Depot depot = this.steam.depot(iAppId, i, 0L);
                if (depot == null) {
                    continue;
                } else {
                    Iterator<FileData> it = this.steam.manifest(depot).getFiles().iterator();
                    while (it.hasNext()) {
                        FileData next = it.next();
                        String strGamePath = SteamCatalog.gamePath(listStagedDepots, next.getFileName());
                        if (strGamePath != null && !next.getFlags().contains(EDepotFileFlag.Directory)) {
                            if (next.getFlags().contains(EDepotFileFlag.Symlink)) {
                                throw new IOException("Steam content contains an unsupported symbolic link");
                            }
                            SteamTransfer.validate(next);
                            linkedHashMap.put(strGamePath.toLowerCase(Locale.ROOT), new Planned(depot, next, strGamePath));
                        }
                    }
                }
            }
        }
        if (linkedHashMap.isEmpty()) {
            throw new IOException("Steam returned no game files for this profile");
        }
        download(linkedHashMap.values(), file);
        prune(file, file, linkedHashMap.keySet());
        return arrayList;
    }

    static /* synthetic */ int lambda$game$0(String str, KeyValue keyValue) {
        return str.equals(SteamCatalog.value(keyValue.get("config").get("language"))) ? 1 : 0;
    }

    private void download(Collection<Planned> collection, File file) throws Exception {
        SteamFiles.mkdir(file);
        long jAddExact = 0;
        this.done = 0L;
        this.total = 0L;
        for (Planned planned : collection) {
            this.total = Math.addExact(this.total, planned.file.getTotalSize());
            File fileInside = SteamFiles.inside(file, planned.name);
            if (!fileInside.isFile() || fileInside.length() != planned.file.getTotalSize()) {
                jAddExact = Math.addExact(jAddExact, planned.file.getTotalSize());
            }
        }
        if (jAddExact > file.getUsableSpace() - RESERVE) {
            throw new IOException("Not enough free storage. The download needs " + (jAddExact / 1048576) + " MiB more, plus 512 MiB free.");
        }
        SteamTransfer steamTransfer = new SteamTransfer();
        try {
            for (final Planned planned2 : collection) {
                this.steam.check();
                steamTransfer.download(file, planned2.name, planned2.file, new SteamTransfer.Source() { // from class: com.sourceandroid.SteamDownloads$$ExternalSyntheticLambda0
                    @Override // com.sourceandroid.SteamTransfer.Source
                    public final byte[] fetch(ChunkData chunkData) {
                        return this.f$0.lambda$download$1(planned2, chunkData);
                    }
                }, new SteamTransfer.Progress() { // from class: com.sourceandroid.SteamDownloads$$ExternalSyntheticLambda1
                    @Override // com.sourceandroid.SteamTransfer.Progress
                    public final void advance(long j, String str) throws Exception {
                        this.f$0.lambda$download$2(j, str);
                    }
                });
            }
            steamTransfer.close();
        } catch (Throwable th) {
            try {
                steamTransfer.close();
            } catch (Throwable th2) {
                th.addSuppressed(th2);
            }
            throw th;
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ byte[] lambda$download$1(Planned planned, ChunkData chunkData) throws Exception {
        return this.steam.chunk(planned.depot, chunkData);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$download$2(long j, String str) throws Exception {
        this.steam.check();
        this.done += j;
        this.progress.update("Downloading " + str, this.done, this.total);
    }

    static final class WorkshopItem {
        final File folder;
        final long id;
        final String title;

        WorkshopItem(long j, String str, File file) {
            this.id = j;
            this.title = str;
            this.folder = file;
        }
    }

    List<WorkshopItem> workshop(GameContentProfile gameContentProfile, long j, File file) throws Exception {
        ArrayList arrayList = new ArrayList();
        collect(gameContentProfile, j, new HashSet(), arrayList, 0);
        if (arrayList.isEmpty()) {
            throw new IOException("This Workshop collection is empty");
        }
        ArrayList arrayList2 = new ArrayList();
        for (SteammessagesPublishedfileSteamclient.PublishedFileDetails publishedFileDetails : arrayList) {
            this.steam.check();
            String unsignedString = Long.toUnsignedString(publishedFileDetails.getPublishedfileid());
            this.progress.update("Downloading Workshop: " + publishedFileDetails.getTitle(), 0L, 0L);
            File fileInside = SteamFiles.inside(file, unsignedString + "/raw");
            SteamFiles.mkdir(fileInside);
            if (!publishedFileDetails.getFileUrl().isEmpty()) {
                String filename = publishedFileDetails.getFilename();
                if (filename.isEmpty()) {
                    filename = "content.bin";
                }
                String strRelative = SteamFiles.relative(filename);
                webFile(publishedFileDetails.getFileUrl(), SteamFiles.inside(fileInside, strRelative), publishedFileDetails.getFileSize());
                prune(fileInside, fileInside, Collections.singleton(strRelative.toLowerCase(Locale.ROOT)));
            } else {
                long hcontentFile = publishedFileDetails.getHcontentFile();
                if (hcontentFile == 0 || hcontentFile == -1) {
                    throw new IOException("Workshop item has no downloadable content");
                }
                int consumerAppid = publishedFileDetails.getConsumerAppid();
                String strValue = SteamCatalog.value(this.steam.app(consumerAppid).get("depots").get("workshopdepot"));
                SteamSession.Depot depot = this.steam.depot(consumerAppid, strValue.isEmpty() ? consumerAppid : Integer.parseInt(strValue), hcontentFile);
                DepotManifest depotManifestManifest = this.steam.manifest(depot);
                LinkedHashMap linkedHashMap = new LinkedHashMap();
                Iterator<FileData> it = depotManifestManifest.getFiles().iterator();
                while (it.hasNext()) {
                    FileData next = it.next();
                    String strRelative2 = SteamFiles.relative(next.getFileName());
                    if (!next.getFlags().contains(EDepotFileFlag.Directory)) {
                        if (next.getFlags().contains(EDepotFileFlag.Symlink)) {
                            throw new IOException("Workshop symbolic links are unsupported");
                        }
                        SteamTransfer.validate(next);
                        if (linkedHashMap.put(strRelative2.toLowerCase(Locale.ROOT), new Planned(depot, next, strRelative2)) != null) {
                            throw new IOException("Duplicate Workshop content path");
                        }
                    }
                }
                if (linkedHashMap.isEmpty()) {
                    throw new IOException("Workshop item has no downloadable files");
                }
                download(linkedHashMap.values(), fileInside);
                prune(fileInside, fileInside, linkedHashMap.keySet());
            }
            this.progress.update("Unpacking Workshop: " + publishedFileDetails.getTitle(), 0L, 0L);
            File fileInside2 = SteamFiles.inside(file, unsignedString + "/prepared");
            SteamFiles.deleteTree(fileInside2);
            new SteamWorkshop().unpack(fileInside, fileInside2);
            arrayList2.add(new WorkshopItem(publishedFileDetails.getPublishedfileid(), publishedFileDetails.getTitle(), fileInside2));
        }
        return arrayList2;
    }

    private void collect(GameContentProfile gameContentProfile, long j, Set<Long> set, List<SteammessagesPublishedfileSteamclient.PublishedFileDetails> list, int i) throws Exception {
        if (i > 12 || set.size() >= 1000) {
            throw new IOException("Workshop collection is too large or nested too deeply");
        }
        if (set.add(Long.valueOf(j))) {
            SteammessagesPublishedfileSteamclient.PublishedFileDetails publishedFileDetailsWorkshop = this.steam.workshop(SteamCatalog.appId(gameContentProfile), j);
            if (!SteamCatalog.workshopApp(gameContentProfile, publishedFileDetailsWorkshop.getConsumerAppid())) {
                throw new IOException("Workshop item belongs to another game (Steam app " + publishedFileDetailsWorkshop.getConsumerAppid() + "). Select its matching game.");
            }
            if (publishedFileDetailsWorkshop.getFileType() == 2) {
                Iterator<SteammessagesPublishedfileSteamclient.PublishedFileDetails.Child> it = publishedFileDetailsWorkshop.getChildrenList().iterator();
                while (it.hasNext()) {
                    collect(gameContentProfile, it.next().getPublishedfileid(), set, list, i + 1);
                }
            } else {
                if (publishedFileDetailsWorkshop.getFileType() == 0 || publishedFileDetailsWorkshop.getFileType() == 15) {
                    list.add(publishedFileDetailsWorkshop);
                    return;
                }
                throw new IOException("This Workshop item type is not downloadable game content");
            }
        }
    }

    private void webFile(String str, File file, long j) throws Exception {
        HttpUrl httpUrl = HttpUrl.get(str);
        String lowerCase = httpUrl.host().toLowerCase(Locale.ROOT);
        if (!httpUrl.isHttps() || !httpUrl.username().isEmpty() || !httpUrl.password().isEmpty() || (!lowerCase.endsWith(".steamusercontent.com") && !lowerCase.endsWith(".steamcontent.com") && !lowerCase.endsWith(".steamstatic.com") && !lowerCase.endsWith(".akamaihd.net"))) {
            throw new IOException("Steam returned an unsupported Workshop download address");
        }
        long j2 = 0;
        if (j <= 0 || j > 107374182400L) {
            throw new IOException("Workshop file has an invalid size");
        }
        SteamFiles.mkdir(file.getParentFile());
        if (j > file.getParentFile().getUsableSpace() - RESERVE) {
            throw new IOException("Not enough storage for the Workshop file");
        }
        File fileInside = SteamFiles.inside(file.getParentFile(), file.getName() + ".part");
        Response responseExecute = this.steam.http.newBuilder().followRedirects(false).callTimeout(0L, TimeUnit.SECONDS).build().newCall(new Request.Builder().url(httpUrl).build()).execute();
        try {
            if (!responseExecute.getIsSuccessful() || responseExecute.body() == null) {
                throw new IOException("Workshop server returned HTTP " + responseExecute.code());
            }
            long jContentLength = responseExecute.body().contentLength();
            if (jContentLength >= 0 && jContentLength != j) {
                throw new IOException("Workshop download size differs from Steam metadata");
            }
            InputStream inputStreamByteStream = responseExecute.body().byteStream();
            try {
                FileOutputStream fileOutputStream = new FileOutputStream(fileInside);
                try {
                    byte[] bArr = new byte[131072];
                    while (true) {
                        int i = inputStreamByteStream.read(bArr);
                        if (i != -1) {
                            this.steam.check();
                            j2 += i;
                            if (j2 > j) {
                                throw new IOException("Workshop download exceeded its expected size");
                            }
                            fileOutputStream.write(bArr, 0, i);
                            this.progress.update("Downloading Workshop file", j2, j);
                        } else {
                            fileOutputStream.getFD().sync();
                            fileOutputStream.close();
                            if (inputStreamByteStream != null) {
                                inputStreamByteStream.close();
                            }
                            if (j2 != j) {
                                throw new IOException("Workshop download was truncated");
                            }
                            if (responseExecute != null) {
                                responseExecute.close();
                            }
                            SteamFiles.move(fileInside, file);
                            return;
                        }
                    }
                } finally {
                }
            } finally {
            }
        } finally {
        }
    }

    private static void prune(File file, File file2, Set<String> set) throws IOException {
        File[] fileArrListFiles = file2.listFiles();
        if (fileArrListFiles == null) {
            throw new IOException("Cannot read Steam staging files");
        }
        for (File file3 : fileArrListFiles) {
            String strReplace = file.toPath().relativize(file3.toPath()).toString().replace(FileSystemKt.WindowsPathSeparator, FileSystemKt.UnixPathSeparator);
            SteamFiles.inside(file, strReplace);
            if (file3.isDirectory()) {
                prune(file, file3, set);
                String[] list = file3.list();
                if (list != null && list.length == 0) {
                    Files.delete(file3.toPath());
                }
            } else if (!set.contains(strReplace.toLowerCase(Locale.ROOT))) {
                Files.delete(file3.toPath());
            }
        }
    }
}
