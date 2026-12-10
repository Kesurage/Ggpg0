package com.sourceandroid;

import in.dragonbra.javasteam.types.ChunkData;
import in.dragonbra.javasteam.types.FileData;
import in.dragonbra.javasteam.util.Adler32;
import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Iterator;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
final class SteamTransfer implements AutoCloseable {
    private final ExecutorService chunks = Executors.newFixedThreadPool(4);

    interface Progress {
        void advance(long j, String str) throws Exception;
    }

    interface Source {
        byte[] fetch(ChunkData chunkData) throws Exception;
    }

    SteamTransfer() {
    }

    void download(File file, String str, FileData fileData, final Source source, Progress progress) throws Exception {
        validate(fileData);
        File fileInside = SteamFiles.inside(file, str);
        SteamFiles.mkdir(fileInside.getParentFile());
        if (SteamFiles.matches(fileInside, fileData.getTotalSize(), fileData.getFileHash())) {
            progress.advance(fileData.getTotalSize(), str);
            return;
        }
        File fileInside2 = SteamFiles.inside(file, str + ".steam-" + SteamFiles.hex(fileData.getFileHash()) + ".part");
        ArrayList arrayList = new ArrayList();
        try {
            RandomAccessFile randomAccessFile = new RandomAccessFile(fileInside2, "rw");
            try {
                randomAccessFile.setLength(fileData.getTotalSize());
                ArrayList arrayList2 = new ArrayList(fileData.getChunks());
                arrayList2.sort(Comparator.comparingLong(new SteamTransfer$$ExternalSyntheticLambda0()));
                int i = 0;
                while (i < arrayList2.size()) {
                    arrayList.clear();
                    int i2 = i + 4;
                    int iMin = Math.min(i2, arrayList2.size());
                    for (int i3 = i; i3 < iMin; i3++) {
                        final ChunkData chunkData = (ChunkData) arrayList2.get(i3);
                        byte[] bArr = new byte[chunkData.getUncompressedLength()];
                        randomAccessFile.seek(chunkData.getOffset());
                        randomAccessFile.readFully(bArr);
                        if (Adler32.calculate(bArr) == chunkData.getChecksum()) {
                            arrayList.add(CompletableFuture.completedFuture(bArr));
                        } else {
                            arrayList.add(this.chunks.submit(new Callable() { // from class: com.sourceandroid.SteamTransfer$$ExternalSyntheticLambda1
                                @Override // java.util.concurrent.Callable
                                public final Object call() {
                                    return source.fetch(chunkData);
                                }
                            }));
                        }
                    }
                    int i4 = i;
                    while (i4 < iMin) {
                        if (Thread.currentThread().isInterrupted()) {
                            throw new InterruptedException();
                        }
                        ChunkData chunkData2 = (ChunkData) arrayList2.get(i4);
                        ArrayList arrayList3 = arrayList2;
                        int i5 = i;
                        byte[] bArr2 = (byte[]) ((Future) arrayList.get(i4 - i)).get(15L, TimeUnit.MINUTES);
                        if (bArr2.length != chunkData2.getUncompressedLength() || Adler32.calculate(bArr2) != chunkData2.getChecksum()) {
                            throw new IOException("Steam chunk failed integrity verification");
                        }
                        randomAccessFile.seek(chunkData2.getOffset());
                        randomAccessFile.write(bArr2);
                        progress.advance(bArr2.length, str);
                        i4++;
                        arrayList2 = arrayList3;
                        i = i5;
                    }
                    ArrayList arrayList4 = arrayList2;
                    randomAccessFile.getFD().sync();
                    i = i2;
                    arrayList2 = arrayList4;
                }
                randomAccessFile.close();
                if (!SteamFiles.matches(fileInside2, fileData.getTotalSize(), fileData.getFileHash())) {
                    Files.deleteIfExists(fileInside2.toPath());
                    throw new IOException("Steam file failed SHA-1 verification; retry the download");
                }
                SteamFiles.move(fileInside2, fileInside);
            } finally {
            }
        } finally {
            Iterator it = arrayList.iterator();
            while (it.hasNext()) {
                ((Future) it.next()).cancel(true);
            }
        }
    }

    static void validate(FileData fileData) throws IOException {
        long jAddExact = 0;
        if (fileData.getTotalSize() < 0 || fileData.getFileHash().length != 20) {
            throw new IOException("Invalid Steam file metadata");
        }
        ArrayList<ChunkData> arrayList = new ArrayList(fileData.getChunks());
        arrayList.sort(Comparator.comparingLong(new SteamTransfer$$ExternalSyntheticLambda0()));
        for (ChunkData chunkData : arrayList) {
            if (chunkData.getOffset() != jAddExact || chunkData.getUncompressedLength() <= 0 || chunkData.getUncompressedLength() > 16777216 || chunkData.getCompressedLength() <= 0 || chunkData.getCompressedLength() > 16777216 || chunkData.getChunkID() == null || chunkData.getChunkID().length != 20) {
                throw new IOException("Invalid Steam chunk layout");
            }
            jAddExact = Math.addExact(jAddExact, chunkData.getUncompressedLength());
        }
        if (jAddExact != fileData.getTotalSize()) {
            throw new IOException("Steam chunks do not cover the file");
        }
    }

    @Override // java.lang.AutoCloseable
    public void close() {
        this.chunks.shutdownNow();
    }
}
