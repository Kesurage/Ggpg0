package com.sourceandroid;

import in.dragonbra.javasteam.protobufs.steamclient.Enums;
import io.ktor.http.LinkHeader;
import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.UUID;
import java.util.zip.CRC32;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;
import kotlinx.io.files.FileSystemKt;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
final class SteamWorkshop {
    private static final long MAX_EXPANDED = 107374182400L;
    private static final long RESERVE = 536870912;
    private int archiveDepth;
    private int entries;
    private long expanded;
    private final Set<String> written = new HashSet();

    SteamWorkshop() {
    }

    void unpack(File file, File file2) throws Exception {
        SteamFiles.mkdir(file2);
        if (file.isDirectory()) {
            File[] fileArrListFiles = file.listFiles();
            if (fileArrListFiles == null) {
                throw new IOException("Cannot read Workshop content");
            }
            Arrays.sort(fileArrListFiles);
            for (File file3 : fileArrListFiles) {
                unpackEntry(file, file3, file2);
            }
        } else {
            unpackEntry(file.getParentFile(), file, file2);
        }
        if (this.entries == 0) {
            throw new IOException("This Workshop item contains no supported game content");
        }
    }

    private void unpackEntry(File file, File file2, File file3) throws Exception {
        String strReplace = file.toPath().relativize(file2.toPath()).toString().replace(FileSystemKt.WindowsPathSeparator, FileSystemKt.UnixPathSeparator);
        SteamFiles.inside(file, strReplace);
        if (file2.isDirectory()) {
            File[] fileArrListFiles = file2.listFiles();
            if (fileArrListFiles == null) {
                throw new IOException("Cannot read Workshop folder");
            }
            for (File file4 : fileArrListFiles) {
                unpackEntry(file, file4, file3);
            }
            return;
        }
        if (strReplace.endsWith(".part") || strReplace.matches("(?i).*_[0-9]{3}\\.vpk")) {
            return;
        }
        int iMagic = magic(file2);
        if (iMagic == 1437209140) {
            vpk(file2, file3);
            return;
        }
        if (iMagic == 67324752) {
            zip(file2, file3);
            return;
        }
        if (iMagic == 1347633750 && !strReplace.startsWith("maps/")) {
            String strReplaceAll = file2.getName().replaceAll("[^a-zA-Z0-9_.-]", "_");
            StringBuilder sb = new StringBuilder("maps/");
            if (!strReplaceAll.endsWith(".bsp")) {
                strReplaceAll = strReplaceAll + ".bsp";
            }
            strReplace = sb.append(strReplaceAll).toString();
        }
        String strContentPath = contentPath(strReplace);
        if (strContentPath == null) {
            return;
        }
        FileInputStream fileInputStream = new FileInputStream(file2);
        try {
            write(file3, strContentPath, fileInputStream, file2.length(), null);
            fileInputStream.close();
        } catch (Throwable th) {
            try {
                fileInputStream.close();
            } catch (Throwable th2) {
                th.addSuppressed(th2);
            }
            throw th;
        }
    }

    static String contentPath(String str) throws IOException {
        String strRelative = SteamFiles.relative(str);
        String[] strArrSplit = strRelative.split("/");
        int i = 0;
        HashSet hashSet = new HashSet(Arrays.asList("maps", "models", "materials", "sound", "scripts", "resource", "particles", "scenes", "cfg", LinkHeader.Parameters.Media, "expressions", "shaders", "gfx", "fonts"));
        while (true) {
            if (i >= strArrSplit.length - 1) {
                i = -1;
                break;
            }
            if (hashSet.contains(strArrSplit[i].toLowerCase(Locale.ROOT))) {
                break;
            }
            i++;
        }
        if (i >= 0) {
            String strJoin = String.join("/", (CharSequence[]) Arrays.copyOfRange(strArrSplit, i, strArrSplit.length));
            String lowerCase = strJoin.toLowerCase(Locale.ROOT);
            if (lowerCase.endsWith(".dll") || lowerCase.endsWith(".exe") || lowerCase.endsWith(".so") || lowerCase.endsWith(".dylib")) {
                throw new IOException("Workshop item requires native code, which cannot be loaded");
            }
            return strJoin;
        }
        if (strArrSplit.length == 1 && strRelative.toLowerCase(Locale.ROOT).endsWith(".bsp")) {
            return "maps/" + strRelative;
        }
        return null;
    }

    private void zip(File file, File file2) throws Exception {
        int i = this.archiveDepth + 1;
        this.archiveDepth = i;
        if (i > 3) {
            throw new IOException("Workshop archives are nested too deeply");
        }
        File file3 = new File(file.getParentFile(), ".steam-zip-" + UUID.randomUUID());
        SteamFiles.mkdir(file3);
        try {
            SteamWorkshop steamWorkshop = new SteamWorkshop();
            ZipInputStream zipInputStream = new ZipInputStream(new BufferedInputStream(new FileInputStream(file)));
            while (true) {
                try {
                    ZipEntry nextEntry = zipInputStream.getNextEntry();
                    if (nextEntry == null) {
                        break;
                    }
                    String name = nextEntry.getName();
                    if (nextEntry.isDirectory()) {
                        SteamFiles.relative(name.replaceAll("/+$", ""));
                    } else {
                        steamWorkshop.write(file3, SteamFiles.relative(name), zipInputStream, nextEntry.getSize(), null);
                        zipInputStream.closeEntry();
                    }
                } finally {
                }
            }
            zipInputStream.close();
            long j = this.expanded + steamWorkshop.expanded;
            this.expanded = j;
            if (j > MAX_EXPANDED) {
                throw new IOException("Workshop archive is too large");
            }
            File[] fileArrListFiles = file3.listFiles();
            if (fileArrListFiles == null) {
                throw new IOException("Cannot read unpacked Workshop archive");
            }
            Arrays.sort(fileArrListFiles);
            for (File file4 : fileArrListFiles) {
                unpackEntry(file3, file4, file2);
            }
        } finally {
            this.archiveDepth--;
            SteamFiles.deleteTree(file3);
        }
    }

    private void write(File file, String str, InputStream inputStream, long j, Long l) throws Exception {
        int i = this.entries + 1;
        this.entries = i;
        if (i > 200000 || !this.written.add(str.toLowerCase(Locale.ROOT))) {
            throw new IOException("Workshop archive has too many or conflicting files");
        }
        File fileInside = SteamFiles.inside(file, str);
        SteamFiles.mkdir(fileInside.getParentFile());
        if (j <= MAX_EXPANDED) {
            long j2 = 0;
            if (j <= 0 || fileInside.getParentFile().getUsableSpace() >= j + RESERVE) {
                CRC32 crc32 = new CRC32();
                FileOutputStream fileOutputStream = new FileOutputStream(fileInside);
                try {
                    byte[] bArr = new byte[Enums.EProtoAppType.k_EAppTypeBeta_VALUE];
                    while (true) {
                        int i2 = inputStream.read(bArr);
                        if (i2 != -1) {
                            account(i2);
                            j2 += i2;
                            if (j >= 0 && j2 > j) {
                                throw new IOException("Workshop archive size mismatch");
                            }
                            if (fileInside.getParentFile().getUsableSpace() < RESERVE) {
                                throw new IOException("Not enough space for Workshop content");
                            }
                            fileOutputStream.write(bArr, 0, i2);
                            crc32.update(bArr, 0, i2);
                        } else {
                            fileOutputStream.getFD().sync();
                            fileOutputStream.close();
                            if ((j >= 0 && j2 != j) || (l != null && crc32.getValue() != l.longValue())) {
                                throw new IOException("Workshop archive integrity check failed");
                            }
                            return;
                        }
                    }
                } finally {
                }
            }
        }
        throw new IOException("Not enough free space to unpack the Workshop item");
    }

    private void account(int i) throws Exception {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException();
        }
        long j = this.expanded + i;
        this.expanded = j;
        if (j > MAX_EXPANDED) {
            throw new IOException("Workshop archive is too large");
        }
    }

    static int magic(File file) throws IOException {
        RandomAccessFile randomAccessFile = new RandomAccessFile(file, "r");
        try {
            int iReverseBytes = file.length() < 4 ? 0 : Integer.reverseBytes(randomAccessFile.readInt());
            randomAccessFile.close();
            return iReverseBytes;
        } catch (Throwable th) {
            try {
                randomAccessFile.close();
            } catch (Throwable th2) {
                th.addSuppressed(th2);
            }
            throw th;
        }
    }

    /* JADX WARN: Code restructure failed: missing block: B:66:0x01aa, code lost:
    
        throw new java.io.IOException("Invalid VPK entry");
     */
    /*
        Code decompiled incorrectly, please refer to instructions dump.
        To view partially-correct add '--show-bad-code' argument
    */
    private void vpk(java.io.File r31, java.io.File r32) throws java.lang.Exception {
        /*
            Method dump skipped, instructions count: 495
            To view this dump add '--comments-level debug' option
        */
        throw new UnsupportedOperationException("Method not decompiled: com.sourceandroid.SteamWorkshop.vpk(java.io.File, java.io.File):void");
    }

    private static long u32(RandomAccessFile randomAccessFile) throws IOException {
        return Integer.toUnsignedLong(Integer.reverseBytes(randomAccessFile.readInt()));
    }

    private static int u16(RandomAccessFile randomAccessFile) throws IOException {
        return Short.toUnsignedInt(Short.reverseBytes(randomAccessFile.readShort()));
    }

    private static String string(RandomAccessFile randomAccessFile, long j) throws IOException {
        ByteArrayOutputStream byteArrayOutputStream = new ByteArrayOutputStream();
        while (randomAccessFile.getFilePointer() < j && byteArrayOutputStream.size() < 4096) {
            int unsignedByte = randomAccessFile.readUnsignedByte();
            if (unsignedByte == 0) {
                return byteArrayOutputStream.toString(StandardCharsets.UTF_8.name());
            }
            byteArrayOutputStream.write(unsignedByte);
        }
        throw new IOException("Invalid VPK path string");
    }
}
