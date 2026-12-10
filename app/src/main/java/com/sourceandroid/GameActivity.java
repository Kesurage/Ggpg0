package com.sourceandroid;

import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Point;
import android.os.Bundle;
import android.os.Process;
import android.system.ErrnoException;
import android.system.Os;
import android.util.Log;
import android.view.KeyEvent;
import com.sourceandroid.Storage;
import java.io.File;
import java.io.IOException;
import org.libsdl.app.SDLActivity;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
public final class GameActivity extends SDLActivity {
    private static final String TAG = "SourceAndroid";
    private String[] arguments;
    private Storage.Lease lease;

    @Override // org.libsdl.app.SDLActivity
    protected String[] getLibraries() {
        return new String[]{"SDL2", "launcher"};
    }

    @Override // org.libsdl.app.SDLActivity
    protected String getMainFunction() {
        return "LauncherMainAndroid";
    }

    @Override // org.libsdl.app.SDLActivity
    protected String[] getArguments() {
        return this.arguments;
    }

    @Override // org.libsdl.app.SDLActivity, android.app.Activity
    protected void onCreate(Bundle bundle) throws IOException, ErrnoException {
        String stringExtra = getIntent().getStringExtra("profile");
        GameContentProfile gameContentProfileForId = stringExtra != null ? GameContentProfile.forId(stringExtra) : GameContentProfile.PORTAL2;
        if (gameContentProfileForId == null) {
            gameContentProfileForId = GameContentProfile.PORTAL2;
        }
        GameContentProfile gameContentProfile = gameContentProfileForId;
        try {
            this.lease = Storage.lock(this);
            Storage.recoverContent(this);
            String stringExtra2 = getIntent().getStringExtra("mod_path");
            GameMod gameMod = stringExtra2 == null ? null : GameMod.read(new File(stringExtra2));
            RuntimeAssets.prepare(this, gameContentProfile, gameMod);
            File fileUser = gameMod == null ? Storage.user(this, gameContentProfile) : gameMod.userDirectory(Storage.root(this), gameContentProfile);
            Storage.recoverUser(fileUser);
            if (Storage.customContent(this, gameContentProfile.id) != null) {
                GameFolder.check(gameContentProfile, Storage.content(this, gameContentProfile));
            }
            if (!Storage.ready(this, gameContentProfile)) {
                throw new IOException("Install or import " + gameContentProfile.displayName + " from the launcher first.");
            }
            File parentFile = fileUser.getParentFile();
            String str = getApplicationInfo().nativeLibraryDir;
            File fileEngineContent = Storage.engineContent(this, gameContentProfile);
            File fileRuntime = RuntimeAssets.runtime(this);
            Os.setenv("APP_DATA_PATH", parentFile.getAbsolutePath(), true);
            Os.setenv("VALVE_GAME_PATH", parentFile.getAbsolutePath(), true);
            Os.setenv("APP_LIB_PATH", str, true);
            Os.setenv("APP_MOD_LIB", str, true);
            Os.setenv("SOURCEVR_GAME", gameContentProfile.gameDir, true);
            Os.setenv("SOURCE_GAME", gameContentProfile.gameDir, true);
            Os.setenv("SOURCEVR_SHARED_CONTENT_PATH", fileEngineContent.getAbsolutePath(), true);
            Os.setenv("SOURCEVR_WRITE_GAME_PATH", fileUser.getAbsolutePath(), true);
            Os.setenv("EXTRAS_VPK_PATH", fileRuntime.getAbsolutePath(), true);
            Os.setenv("LANG", "en_US.UTF-8", true);
            Os.setenv("SDL_ANDROID_TRAP_BACK_BUTTON", "1", true);
            File file = new File(fileEngineContent, "hl2");
            if (!file.isDirectory()) {
                file = new File(Storage.sharedCommonRoot(), "hl2");
            }
            if (AnniversaryShaderOverride.isRequired(file)) {
                Os.setenv("ANNIVERSARY_SHADER_OVERRIDE", "1", true);
                File file2 = new File(fileRuntime, AnniversaryShaderOverride.OVERLAY_SUBDIR);
                if (file2.isDirectory()) {
                    Os.setenv("ANNIVERSARY_SHADER_PATH", file2.getAbsolutePath(), true);
                }
            }
            SharedPreferences sharedPreferences = getSharedPreferences("settings", 0);
            Point point = new Point();
            getWindowManager().getDefaultDisplay().getRealSize(point);
            int iMax = Math.max(point.x, point.y);
            int iMax2 = Math.max(1, Math.min(point.x, point.y));
            int iMin = Math.min(iMax2, sharedPreferences.getInt("height", 720));
            this.arguments = LaunchArguments.build(gameContentProfile, Math.max(640, (((iMax * iMin) / iMax2) / 2) * 2), iMin, getIntent().getStringExtra("action"), getIntent().getStringExtra("target"), sharedPreferences.getString(gameMod == null ? "launch_args" : "mod_launch_args_" + gameContentProfile.id + "_" + gameMod.id, ""), new File(fileUser, "videoconfig_android.cfg").isFile());
            getWindow().addFlags(128);
            super.onCreate(bundle);
        } catch (Exception e) {
            Log.e(TAG, "Startup failed", e);
            Intent intent = new Intent(this, (Class<?>) LauncherActivity.class);
            intent.putExtra("error", e.getMessage());
            intent.addFlags(67108864);
            startActivity(intent);
            Storage.Lease lease = this.lease;
            if (lease != null) {
                try {
                    lease.close();
                } catch (IOException unused) {
                }
            }
            finish();
            Process.killProcess(Process.myPid());
        }
    }

    // R8 inlined the key code constant (111 = KeyEvent.KEYCODE_ESCAPE) and jadx
    // re-attributed it to an unrelated protobuf field number of the same value.
    // Restored to the framework constant for readability.
    private void sendEscape(boolean z) {
        if (SDLActivity.mBrokenLibraries || isFinishing()) {
            return;
        }
        if (z) {
            SDLActivity.onNativeKeyDown(KeyEvent.KEYCODE_ESCAPE);
        } else {
            SDLActivity.onNativeKeyUp(KeyEvent.KEYCODE_ESCAPE);
        }
    }

    @Override // org.libsdl.app.SDLActivity, android.app.Activity, android.view.Window.Callback
    public boolean dispatchKeyEvent(KeyEvent keyEvent) {
        if (keyEvent.getKeyCode() == 4 && (keyEvent.getSource() & 8194) != 8194) {
            if (keyEvent.getAction() == 0 && keyEvent.getRepeatCount() == 0) {
                sendEscape(true);
            } else if (keyEvent.getAction() == 1) {
                sendEscape(false);
            }
            return true;
        }
        return super.dispatchKeyEvent(keyEvent);
    }

    @Override // org.libsdl.app.SDLActivity, android.app.Activity
    public void onBackPressed() {
        sendEscape(true);
        sendEscape(false);
    }

    @Override // org.libsdl.app.SDLActivity, android.app.Activity
    protected void onDestroy() throws InterruptedException {
        super.onDestroy();
        Storage.Lease lease = this.lease;
        if (lease != null) {
            try {
                lease.close();
            } catch (IOException unused) {
            }
        }
        Process.killProcess(Process.myPid());
    }
}
