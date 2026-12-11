package com.sourceandroid;

import android.content.Context;
import android.content.SharedPreferences;
import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.CopyOption;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Locale;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;
import kotlin.UByte;
import org.apache.commons.lang3.StringUtils;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
final class RuntimeAssets {
    private static final String PORTAL2_GAMEINFO = "\"GameInfo\"\n{\n game \"PORTAL 2\"\n title \"PORTAL 2\"\n gamelogo 0\n SupportsDX8 0\n SupportsXbox360 0\n FileSystem\n {\n  SteamAppId 620\n  ToolsAppId 211\n  SearchPaths\n  {\n   Mod+Mod_Write+Default_Write_Path |gameinfo_path|.\n   Game update\n   Game portal2_dlc2/pak01.vpk\n   Game portal2_dlc2\n   Game portal2_dlc1/pak01.vpk\n   Game portal2_dlc1\n   Game portal2/pak01.vpk\n   Game portal2\n   Game+Platform portal2_platform\n   Game+Platform platform\n  }\n }\n}\n";

    RuntimeAssets() {
    }

    static File runtime(Context context) {
        return new File(context.getFilesDir(), "runtime");
    }

    static String assetText(Context context, String str) throws IOException {
        InputStream inputStreamOpen = context.getAssets().open(str);
        try {
            ByteArrayOutputStream byteArrayOutputStream = new ByteArrayOutputStream();
            try {
                Storage.copy(inputStreamOpen, byteArrayOutputStream, 1048576L);
                String string = byteArrayOutputStream.toString(StandardCharsets.UTF_8.name());
                byteArrayOutputStream.close();
                if (inputStreamOpen != null) {
                    inputStreamOpen.close();
                }
                return string;
            } finally {
            }
        } catch (Throwable th) {
            if (inputStreamOpen != null) {
                try {
                    inputStreamOpen.close();
                } catch (Throwable th2) {
                    th.addSuppressed(th2);
                }
            }
            throw th;
        }
    }

    static void prepare(Context context, GameContentProfile gameContentProfile) throws NoSuchAlgorithmException, IOException {
        prepare(context, gameContentProfile, null);
    }

    static void prepare(Context context, GameContentProfile gameContentProfile, GameMod gameMod) throws NoSuchAlgorithmException, IOException {
        String str;
        Storage.recoverContent(context);
        File fileRuntime = runtime(context);
        Storage.recover(fileRuntime);
        try {
            InputStream inputStreamOpen = context.getAssets().open("runtime.sha256");
            if (inputStreamOpen != null) {
                try {
                    inputStreamOpen.close();
                } catch (IOException unused) {
                }
            }
            String strTrim = assetText(context, "runtime.sha256").trim();
            File file = new File(fileRuntime, ".identity");
            if (!file.isFile() || !new String(Files.readAllBytes(file.toPath()), StandardCharsets.UTF_8).equals(strTrim)) {
                try {
                    MessageDigest messageDigest = MessageDigest.getInstance("SHA-256");
                    InputStream inputStreamOpen2 = context.getAssets().open("runtime.zip");
                    try {
                        byte[] bArr = new byte[262144];
                        while (true) {
                            int i = inputStreamOpen2.read(bArr);
                            if (i == -1) {
                                break;
                            } else {
                                messageDigest.update(bArr, 0, i);
                            }
                        }
                        if (inputStreamOpen2 != null) {
                            inputStreamOpen2.close();
                        }
                        StringBuilder sb = new StringBuilder();
                        for (byte b : messageDigest.digest()) {
                            sb.append(String.format(Locale.ROOT, "%02x", Integer.valueOf(b & UByte.MAX_VALUE)));
                        }
                        if (!sb.toString().equals(strTrim)) {
                            throw new IOException("Runtime package checksum failed. Reinstall the APK.");
                        }
                        File file2 = new File(context.getFilesDir(), "runtime.pending");
                        if (file2.exists()) {
                            Storage.delete(file2);
                        }
                        Storage.mkdir(file2);
                        ZipInputStream zipInputStream = new ZipInputStream(new BufferedInputStream(context.getAssets().open("runtime.zip")));
                        long jCopy = 1073741824;
                        while (true) {
                            try {
                                ZipEntry nextEntry = zipInputStream.getNextEntry();
                                if (nextEntry == null) {
                                    break;
                                }
                                File fileChild = Storage.child(file2, nextEntry.getName());
                                if (nextEntry.isDirectory()) {
                                    Storage.mkdir(fileChild);
                                } else {
                                    Storage.mkdir(fileChild.getParentFile());
                                    FileOutputStream fileOutputStream = new FileOutputStream(fileChild);
                                    try {
                                        jCopy -= Storage.copy(zipInputStream, fileOutputStream, jCopy);
                                        fileOutputStream.close();
                                    } finally {
                                    }
                                }
                                zipInputStream.closeEntry();
                            } catch (Throwable th) {
                                try {
                                    zipInputStream.close();
                                } catch (Throwable th2) {
                                    th.addSuppressed(th2);
                                }
                                throw th;
                            }
                        }
                        zipInputStream.close();
                        Storage.atomicText(new File(file2, ".identity"), strTrim);
                        Storage.publish(file2, fileRuntime);
                    } finally {
                    }
                } catch (NoSuchAlgorithmException e) {
                    throw new IOException(e);
                }
            }
        } catch (IOException unused2) {
        }
        File fileUser = gameMod == null ? Storage.user(context, gameContentProfile) : gameMod.userDirectory(Storage.root(context), gameContentProfile);
        Storage.mkdir(fileUser);
        Storage.recoverUser(fileUser);
        Storage.mkdir(new File(fileUser, "cfg"));
        Storage.mkdir(new File(fileUser, "save"));
        if (gameMod != null) {
            Storage.atomicText(new File(fileUser, "gameinfo.txt"), gameMod.runtimeGameInfo(Storage.content(context, gameContentProfile), fileUser, gameContentProfile));
        } else if ("portal2".equals(gameContentProfile.id)) {
            Storage.atomicText(new File(fileUser, "gameinfo.txt"), PORTAL2_GAMEINFO);
        }
        File file3 = new File(fileUser, "cfg/config.cfg");
        File file4 = new File(fileRuntime, "cfg/android_first_run.cfg");
        if (!file3.exists() && file4.exists()) {
            Files.copy(file4.toPath(), file3.toPath(), new CopyOption[0]);
        }
        SharedPreferences sharedPreferences = context.getSharedPreferences("settings", 0);
        StringBuilder sbAppend = new StringBuilder("// Generated from the SourceAndroid launcher settings.\necho SOURCE_ANDROID_APK flavor=portal2 version=0.1.9-fs9 code=19\n+jlook\nfps_max ").append(sharedPreferences.getInt("fps", 60)).append("\ntouch_enable ").append(sharedPreferences.getBoolean("touch", true) ? 1 : 0).append("\ntouch_sensitivity ").append(sharedPreferences.getInt("sensitivity", 30) / 10.0f).append("\ntouch_pitch ").append(sharedPreferences.getBoolean("invert", false) ? -90 : 90).append("\np2_android_autoexposure ").append(sharedPreferences.getBoolean("autoexposure", false) ? 1 : 0).append("\np2_android_brightness ").append(Math.max(75, Math.min(175, sharedPreferences.getInt("brightness", 100))) / 100.0f).append(StringUtils.LF);
        if (gameContentProfile == GameContentProfile.PORTAL2) {
            str = "vr_portal2_light_flicker " + (sharedPreferences.getBoolean("reduce_light_flicker", true) ? "0.05" : "1") + StringUtils.LF;
        } else {
            str = "";
        }
        Storage.atomicText(new File(fileUser, "cfg/android_settings.cfg"), sbAppend.append(str).append("mat_queue_mode 0\n"      // Mali queue-2 corruption fix (fs1)
        + "mat_vsync 1\n"             // flicker fix (fs1)
        + "mat_antialias 0\n"         // (fs1)
        + "mat_autosave_glshaders 1\n" // persist compiled GL shaders (fs4)
        + "mat_autoload_glshaders 1\n" // reload them next launch (fs4)
        + "snd_mix_async 1\n"          // (fs4)
        + "mod_load_mesh_async 1\n"    // (fs4)
        + "mod_load_vcollide_async 1\n"// (fs4)
        + "mod_load_anims_async 1\n"    // (fs4)
        + "r_threaded_client_shadow_manager 1\n" // fs6: client threading (queue stays 0)
        + "r_threaded_particles 1\n"             // fs6
        + "r_threaded_renderables 1\n"           // fs6
        + "mat_picmip 0\n"           // full-res textures
        + "mat_mipmaptextures 1\n"   // mipmaps on
        + "cl_showfps 2\n"           // fs6: FPS counter in corner
        // fs7: REMOVED mat_filterlightmaps/trilinear/forceaniso — lightmap-atlas
        // bleed on the GLES port (lighting seams); fs1-confirmed-good never set them.
        // fs9: REMOVED mat_hdr_level 0 / mat_dynamic_tonemapping 0 — the "pin LDR"
        // theory was wrong: engine default is mat_hdr_level 2 (HDR float lightmaps,
        // RGBA16161616F pages). Pinning LDR downgraded pages to 8-bit RGBA8888 -> banding.
        + "mat_bloom_scalefactor_scalar 0.6\n" // fs7: P2ASW bloom tuning (portal bloom too hot)
        + "mat_reducefillrate 1\n"             // fs7: cheaper fill on Mali-G57
        + "r_shadowrendertotexture 0\n"        // fs7: drop per-light shadow RTT pass
        ).toString();; // fs5: no vr_mainmenu lines - dead convar, sourcevr.so not shipped
    }

    static void prepare(Context context) throws NoSuchAlgorithmException, IOException {
        prepare(context, GameContentProfile.PORTAL2);
    }
}
