package com.sourceandroid;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.res.Configuration;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.widget.ArrayAdapter;
import android.widget.AutoCompleteTextView;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.TextView;
import android.widget.Toast;
import com.sourceandroid.Skin;
import com.sourceandroid.Storage;
import com.sourceandroid.WorkshopMaps;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.Date;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Predicate;
import org.apache.commons.lang3.StringUtils;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
public final class LauncherActivity extends Activity {
    private static final int EXPORT = 2;
    private static final int FOLDER = 4;
    private static final int GAME_ACCESS = 5;
    private static final int IMPORT = 1;
    private static final int MOD_FOLDER = 6;
    private static final int RESTORE = 3;
    private boolean busy;
    private List<LauncherFranchise> franchises;
    private ProgressBar importProgress;
    private Button play;
    private LauncherFranchise selectedFranchise;
    private GameMod selectedMod;
    private GameContentProfile selectedProfile;
    private Skin skin;
    private TextView status;
    private TextView statusLabel;
    private LinearLayout statusPanel;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final Runnable refresh = new Runnable() { // from class: com.sourceandroid.LauncherActivity.1
        @Override // java.lang.Runnable
        public void run() {
            LauncherActivity.this.updateStatus();
            LauncherActivity.this.handler.postDelayed(this, 1000L);
        }
    };

    /* JADX INFO: Access modifiers changed from: private */
    interface Work {
        void run() throws Exception;
    }

    @Override // android.app.Activity
    public void onCreate(Bundle bundle) {
        String str;
        super.onCreate(bundle);
        List<LauncherFranchise> listDefaultFranchises = LauncherFranchise.defaultFranchises();
        this.franchises = listDefaultFranchises;
        LauncherFranchise launcherFranchise = listDefaultFranchises.get(0);
        this.selectedFranchise = launcherFranchise;
        this.selectedProfile = launcherFranchise.profiles.get(0);
        String string = getSharedPreferences("mods", 0).getString("selected_" + this.selectedProfile.id, "");
        if (string.isEmpty()) {
            str = null;
        } else {
            try {
                this.selectedMod = GameMod.read(new File(string));
                str = null;
            } catch (IOException e) {
                str = "Previously selected mod is unavailable: " + e.getMessage();
            }
        }
        try {
            Storage.Lease leaseLock = Storage.lock(this);
            try {
                Storage.recoverUser(Storage.user(this, this.selectedProfile));
                Storage.recoverContent(this);
                if (leaseLock != null) {
                    leaseLock.close();
                }
            } finally {
            }
        } catch (IOException unused) {
        }
        render();
        if (str != null) {
            showError(str);
        }
        String stringExtra = getIntent().getStringExtra("error");
        if (stringExtra != null) {
            showError(stringExtra);
        }
    }

    @Override // android.app.Activity
    public void onResume() {
        super.onResume();
        this.handler.post(this.refresh);
    }

    @Override // android.app.Activity
    public void onPause() {
        this.handler.removeCallbacks(this.refresh);
        super.onPause();
    }

    @Override // android.app.Activity
    public void onDestroy() {
        this.handler.removeCallbacks(this.refresh);
        this.worker.shutdown();
        super.onDestroy();
    }

    private int dp(float f) {
        return (int) ((f * getResources().getDisplayMetrics().density) + 0.5f);
    }

    @Override // android.app.Activity, android.content.ComponentCallbacks
    public void onConfigurationChanged(Configuration configuration) {
        super.onConfigurationChanged(configuration);
        render();
    }

    private View inset(View view) {
        FrameLayout frameLayout = new FrameLayout(this);
        frameLayout.setPadding(dp(24.0f), dp(8.0f), dp(24.0f), 0);
        frameLayout.addView(view);
        return frameLayout;
    }

    private void render() {
        LinearLayout column;
        LinearLayout linearLayoutPane;
        this.skin = Skin.of(this, this.selectedFranchise.id);
        boolean z = getResources().getConfiguration().screenWidthDp >= 640;
        LinearLayout linearLayout = new LinearLayout(this);
        linearLayout.setOrientation(1);
        linearLayout.setBackgroundColor(-16052720);
        Skin.fitSystemBars(linearLayout);
        setContentView(linearLayout);
        if (z) {
            LinearLayout linearLayout2 = new LinearLayout(this);
            linearLayout2.setGravity(80);
            linearLayout2.setPadding(dp(24.0f), dp(12.0f), dp(24.0f), 0);
            LinearLayout.LayoutParams layoutParams = new LinearLayout.LayoutParams(0, -2, 1.0f);
            layoutParams.bottomMargin = dp(10.0f);
            linearLayout2.addView(header(24.0f), layoutParams);
            linearLayout.addView(linearLayout2);
            linearLayout.addView(this.skin.rule(), this.skin.hairline(0.0f));
            LinearLayout linearLayout3 = new LinearLayout(this);
            linearLayout.addView(linearLayout3, new LinearLayout.LayoutParams(-1, 0, 1.0f));
            column = pane(linearLayout3);
            linearLayout3.addView(this.skin.rule(), new LinearLayout.LayoutParams(dp(1.0f), -1));
            linearLayoutPane = pane(linearLayout3);
        } else {
            ScrollView scrollViewScroller = Skin.scroller(this);
            linearLayout.addView(scrollViewScroller, new LinearLayout.LayoutParams(-1, 0, 1.0f));
            column = new Skin.Column(this, dp(640.0f));
            column.setPadding(dp(20.0f), dp(20.0f), dp(20.0f), dp(28.0f));
            scrollViewScroller.addView(column, new FrameLayout.LayoutParams(-1, -2, 1));
            column.addView(header(30.0f));
            column.addView(this.skin.rule(), this.skin.hairline(16.0f));
            column.addView(new View(this), new LinearLayout.LayoutParams(-1, dp(16.0f)));
            linearLayoutPane = column;
        }
        renderSession(column);
        linearLayoutPane.addView(new View(this), new LinearLayout.LayoutParams(-1, dp(z ? 0.0f : 28.0f)));
        renderTools(linearLayoutPane);
        updateStatus();
    }

    private LinearLayout pane(LinearLayout linearLayout) {
        ScrollView scrollViewScroller = Skin.scroller(this);
        LinearLayout linearLayout2 = new LinearLayout(this);
        linearLayout2.setOrientation(1);
        linearLayout2.setPadding(dp(24.0f), dp(18.0f), dp(24.0f), dp(24.0f));
        scrollViewScroller.addView(linearLayout2);
        linearLayout.addView(scrollViewScroller, new LinearLayout.LayoutParams(0, -1, 1.0f));
        return linearLayout2;
    }

    private View header(float f) {
        LinearLayout linearLayout = new LinearLayout(this);
        linearLayout.setOrientation(1);
        linearLayout.addView(this.skin.heading(getString(R.string.app_name), f));
        Skin skin = this.skin;
        linearLayout.addView(skin.label("Portal 2 // flatscreen runtime", skin.accent), this.skin.below(2.0f));
        return linearLayout;
    }

    private LinearLayout franchiseTabs() {
        LinearLayout linearLayout = new LinearLayout(this);
        linearLayout.setLayoutParams(new LinearLayout.LayoutParams(-2, dp(44.0f)));
        Iterator<LauncherFranchise> it = this.franchises.iterator();
        while (it.hasNext()) {
            final LauncherFranchise next = it.next();
            linearLayout.addView(this.skin.tab(next.displayName, next == this.selectedFranchise, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda9
                @Override // java.lang.Runnable
                public final void run() {
                    this.f$0.lambda$franchiseTabs$0(next);
                }
            }), new LinearLayout.LayoutParams(-2, -1));
        }
        return linearLayout;
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$franchiseTabs$0(LauncherFranchise launcherFranchise) {
        if (this.busy || launcherFranchise == this.selectedFranchise) {
            return;
        }
        this.selectedFranchise = launcherFranchise;
        this.selectedProfile = launcherFranchise.profiles.get(0);
        this.selectedMod = null;
        render();
    }

    private View gamePicker() {
        LinearLayout linearLayout = new LinearLayout(this);
        for (final GameContentProfile gameContentProfile : this.selectedFranchise.profiles) {
            boolean z = false;
            LinearLayout.LayoutParams layoutParams = new LinearLayout.LayoutParams(0, dp(38.0f), 1.0f);
            if (linearLayout.getChildCount() > 0) {
                layoutParams.leftMargin = dp(6.0f);
            }
            Skin skin = this.skin;
            String strReplace = gameContentProfile.displayName.replace("Half-Life 2: ", "").replace("Half-Life 2", "HL2");
            if (gameContentProfile == this.selectedProfile) {
                z = true;
            }
            linearLayout.addView(skin.segment(strReplace, z, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda20
                @Override // java.lang.Runnable
                public final void run() {
                    this.f$0.lambda$gamePicker$1(gameContentProfile);
                }
            }), layoutParams);
        }
        return linearLayout;
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$gamePicker$1(GameContentProfile gameContentProfile) {
        if (this.busy || gameContentProfile == this.selectedProfile) {
            return;
        }
        this.selectedProfile = gameContentProfile;
        this.selectedMod = null;
        render();
    }

    private void renderSession(LinearLayout linearLayout) {
        this.statusPanel = this.skin.panel(-10787217);
        TextView textViewLabel = this.skin.label("", -10787217);
        this.statusLabel = textViewLabel;
        this.statusPanel.addView(textViewLabel);
        TextView textViewText = this.skin.text("Checking game files…", 14.0f, -1643795);
        this.status = textViewText;
        this.statusPanel.addView(textViewText, this.skin.below(4.0f));
        ProgressBar progressBarProgress = this.skin.progress();
        this.importProgress = progressBarProgress;
        progressBarProgress.setMax(100);
        this.importProgress.setVisibility(8);
        LinearLayout.LayoutParams layoutParamsBelow = this.skin.below(10.0f);
        layoutParamsBelow.height = dp(3.0f);
        this.statusPanel.addView(this.importProgress, layoutParamsBelow);
        linearLayout.addView(this.statusPanel, this.skin.below(0.0f));
        Skin skin = this.skin;
        GameMod gameMod = this.selectedMod;
        linearLayout.addView(skin.row("Campaign", null, skin.tag(gameMod == null ? "Base game" : gameMod.title, -7497309), new LauncherActivity$$ExternalSyntheticLambda55(this)), this.skin.below(4.0f));
        Button buttonPrimary = this.skin.primary("Play", new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda21
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.lambda$renderSession$2();
            }
        });
        this.play = buttonPrimary;
        linearLayout.addView(buttonPrimary, this.skin.below(16.0f));
        LinearLayout linearLayout2 = new LinearLayout(this);
        linearLayout2.addView(this.skin.secondary("New game", new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda23
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.lambda$renderSession$4();
            }
        }), new LinearLayout.LayoutParams(0, -2, 1.0f));
        LinearLayout.LayoutParams layoutParams = new LinearLayout.LayoutParams(0, -2, 1.0f);
        layoutParams.leftMargin = dp(8.0f);
        linearLayout2.addView(this.skin.secondary("Load a save", new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda24
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.chooseSave();
            }
        }), layoutParams);
        linearLayout.addView(linearLayout2, this.skin.below(8.0f));
        if (this.selectedMod == null && "portal2".equals(this.selectedProfile.id)) {
            linearLayout.addView(this.skin.secondary("LAN co-op · Experimental", new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda25
                @Override // java.lang.Runnable
                public final void run() {
                    this.f$0.coop();
                }
            }), this.skin.below(8.0f));
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$renderSession$2() {
        launch("continue", null);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$renderSession$4() {
        new AlertDialog.Builder(this).setTitle("Start a new game?").setMessage("Your manual saves remain available. Autosaves will be replaced as you play.").setPositiveButton("Start", new DialogInterface.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda6
            @Override // android.content.DialogInterface.OnClickListener
            public final void onClick(DialogInterface dialogInterface, int i) {
                this.f$0.lambda$renderSession$3(dialogInterface, i);
            }
        }).setNegativeButton("Cancel", (DialogInterface.OnClickListener) null).show();
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$renderSession$3(DialogInterface dialogInterface, int i) {
        launch("new", null);
    }

    private void renderTools(LinearLayout linearLayout) {
        linearLayout.addView(this.skin.section("Downloads & mods"));
        linearLayout.addView(this.skin.row("Download from Steam", null, null, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda11
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.lambda$renderTools$5();
            }
        }));
        linearLayout.addView(this.skin.row("Mod manager", null, null, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda53
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.lambda$renderTools$6();
            }
        }));
        linearLayout.addView(this.skin.row("Play Workshop map…", "Choose a map from enabled Workshop downloads.", null, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda54
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.chooseWorkshopMap();
            }
        }));
        linearLayout.addView(this.skin.row("Launch a mod…", null, null, new LauncherActivity$$ExternalSyntheticLambda55(this)));
        linearLayout.addView(this.skin.section("Local game files"), this.skin.below(28.0f));
        linearLayout.addView(this.skin.row("Import game files", "Fast move from local storage, USB, or SD card into /storage/emulated/0/srceng.", null, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda56
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.lambda$renderTools$7();
            }
        }));
        Skin skin = this.skin;
        linearLayout.addView(skin.row("Copy game files", null, skin.tag("Keep source", -10787217), new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda57
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.lambda$renderTools$8();
            }
        }));
        Skin skin2 = this.skin;
        linearLayout.addView(skin2.row("Play from a folder", "Plays directly from internal storage, SD card, or USB drive.", skin2.tag("No copy", -10787217), new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda1
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.chooseFolder();
            }
        }));
        linearLayout.addView(this.skin.section("Settings & tools"), this.skin.below(28.0f));
        linearLayout.addView(this.skin.row("Display & controls", null, null, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda2
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.settings();
            }
        }));
        linearLayout.addView(this.skin.row("Launch arguments", null, null, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda3
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.launchArguments();
            }
        }));
        linearLayout.addView(this.skin.row("Send logs", "Share logs and device details to report a problem.", null, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda4
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.sendLogs();
            }
        }));
        linearLayout.addView(this.skin.row("Back up saves", null, null, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda22
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.lambda$renderTools$9();
            }
        }));
        linearLayout.addView(this.skin.row("Restore a backup", null, null, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda33
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.lambda$renderTools$10();
            }
        }));
        linearLayout.addView(this.skin.row("Help & credits", null, null, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda44
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.lambda$renderTools$11();
            }
        }));
        linearLayout.addView(this.skin.label("Source engine flatscreen android · v0.1.9", -10787217), this.skin.below(24.0f));
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$renderTools$5() {
        Intent intent = new Intent(this, (Class<?>) SteamDownloadActivity.class);
        intent.putExtra("profile", this.selectedProfile.id);
        intent.putExtra("franchise", this.selectedFranchise.id);
        startActivity(intent);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$renderTools$6() {
        startActivity(new Intent(this, (Class<?>) ModManagerActivity.class).putExtra("franchise", this.selectedFranchise.id));
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$renderTools$7() {
        chooseImport(false);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$renderTools$8() {
        chooseImport(true);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$renderTools$9() {
        Intent intentAddCategory = new Intent("android.intent.action.CREATE_DOCUMENT").setType("application/zip").addCategory("android.intent.category.OPENABLE");
        intentAddCategory.putExtra("android.intent.extra.TITLE", this.selectedProfile.id + (this.selectedMod == null ? "" : "-" + this.selectedMod.id) + "-saves-" + new SimpleDateFormat("yyyyMMdd-HHmm", Locale.ROOT).format(new Date()) + ".zip");
        startActivityForResult(intentAddCategory, 2);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$renderTools$10() {
        startActivityForResult(new Intent("android.intent.action.OPEN_DOCUMENT").setType("application/zip").addCategory("android.intent.category.OPENABLE"), 3);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$renderTools$11() {
        new AlertDialog.Builder(this).setTitle(R.string.app_name).setMessage("Portal 2 for Android.\n\nControls: Left screen moves, right screen looks. On-screen touch buttons provide actions, jump, crouch, pause, flashlight, and weapon slots. Bluetooth controllers, keyboards, and mice are also supported.\n\nGame data is user-supplied or downloaded via Steam.\n\nPorted from SourceVRPort and Portal2Android with nillerusr engine enhancements.").setPositiveButton("Close", (DialogInterface.OnClickListener) null).show();
    }

    /* JADX INFO: Access modifiers changed from: private */
    public void sendLogs() {
        final String str = this.selectedProfile.displayName + (this.selectedMod == null ? "" : " / " + this.selectedMod.title);
        final File[] fileArr = new File[1];
        work("Preparing logs…", new Work() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda45
            @Override // com.sourceandroid.LauncherActivity.Work
            public final void run() throws Exception {
                this.f$0.lambda$sendLogs$12(fileArr, str);
            }
        }, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda46
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.lambda$sendLogs$13(fileArr);
            }
        });
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$sendLogs$12(File[] fileArr, String str) throws Exception {
        fileArr[0] = LogBundle.create(this, str);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$sendLogs$13(File[] fileArr) {
        Uri uriBuild = new Uri.Builder().scheme("content").authority(getPackageName() + ".logs").appendPath(fileArr[0].getName()).build();
        Intent intentAddFlags = new Intent("android.intent.action.SEND").setType("application/zip").putExtra("android.intent.extra.STREAM", uriBuild).putExtra("android.intent.extra.SUBJECT", getString(R.string.app_name) + " logs").putExtra("android.intent.extra.TEXT", "Please describe what happened and how to reproduce it.").addFlags(1);
        intentAddFlags.setClipData(ClipData.newRawUri("Logs", uriBuild));
        try {
            startActivity(Intent.createChooser(intentAddFlags, "Send logs"));
        } catch (ActivityNotFoundException unused) {
            showError("No app is available to send ZIP files.");
        }
    }

    private boolean gameRunning() {
        List<ActivityManager.RunningAppProcessInfo> runningAppProcesses = ((ActivityManager) getSystemService(ActivityManager.class)).getRunningAppProcesses();
        if (runningAppProcesses == null) {
            return false;
        }
        Iterator<ActivityManager.RunningAppProcessInfo> it = runningAppProcesses.iterator();
        while (it.hasNext()) {
            if (it.next().processName.equals(getPackageName() + ":game")) {
                return true;
            }
        }
        return false;
    }

    /* JADX INFO: Access modifiers changed from: private */
    public void updateStatus() {
        int i;
        String str;
        StringBuilder sb;
        if (this.status == null || this.busy) {
            return;
        }
        boolean yVar = Storage.ready(this, this.selectedProfile);
        boolean z = Storage.usesSharedContent(this) && !LocalFolder.hasAccess(this);
        String string = getSharedPreferences("import", 0).getString("status", "");
        SharedPreferences sharedPreferences = getSharedPreferences("import", 0);
        int i2 = sharedPreferences.getInt("progress", 0);
        boolean z2 = sharedPreferences.getBoolean("error", false);
        String strCustomContent = Storage.customContent(this, this.selectedProfile.id);
        if (z) {
            str = "Access needed";
            i = this.skin.accent;
            string = "Allow file access to read game files.";
        } else if (ImportService.running) {
            string = string + (i2 >= 0 ? " · " + i2 + "%" : "");
            i = this.skin.accent;
            str = "Importing";
        } else {
            i = -7943825;
            if (strCustomContent != null) {
                if (yVar) {
                    sb = new StringBuilder("Ready to play from ");
                } else {
                    sb = new StringBuilder("Folder missing files for ");
                    strCustomContent = this.selectedProfile.displayName;
                }
                string = sb.append(strCustomContent).toString();
                str = yVar ? "Ready · external folder" : "Files missing";
                if (!yVar) {
                    i = -1548209;
                }
            } else if (z2) {
                str = "Import failed";
                i = -1548209;
            } else if (yVar) {
                string = "Ready to play (" + sessionTitle() + ")";
                str = "Ready";
            } else {
                if (string.isEmpty()) {
                    string = "Download via Steam or import game files for " + this.selectedProfile.displayName;
                }
                str = "Not installed";
                i = -10787217;
            }
        }
        if (this.selectedMod != null && yVar && !ImportService.running && !z2 && !z) {
            string = sessionTitle() + StringUtils.LF + this.selectedMod.directory;
        }
        this.status.setText(string);
        this.statusLabel.setText(str);
        this.statusLabel.setTextColor(i);
        Skin.mark(this.statusPanel, i);
        this.importProgress.setVisibility(ImportService.running ? 0 : 8);
        this.importProgress.setIndeterminate(i2 < 0);
        this.importProgress.setProgress(Math.max(0, i2));
        this.play.setEnabled((yVar || z) && !ImportService.running);
        this.play.setText(z ? "Allow game file access" : gameRunning() ? "Return to game" : "Play " + sessionTitle());
    }

    private void showError(String str) {
        if (isFinishing() || isDestroyed()) {
            return;
        }
        new AlertDialog.Builder(this).setTitle(R.string.app_name).setMessage(str).setPositiveButton("OK", (DialogInterface.OnClickListener) null).show();
    }

    private void work(String str, final Work work, final Runnable runnable) {
        if (this.busy || ImportService.running) {
            showError("Wait for the current operation to finish.");
            return;
        }
        this.busy = true;
        this.status.setText(str);
        this.play.setEnabled(false);
        this.statusLabel.setText("Working");
        this.statusLabel.setTextColor(this.skin.accent);
        Skin.mark(this.statusPanel, this.skin.accent);
        this.worker.execute(new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda41
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.lambda$work$15(work, runnable);
            }
        });
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$work$15(Work work, final Runnable runnable) {
        try {
            work.run();
            e = null;
        } catch (Exception e) {
            e = e;
        }
        this.handler.post(new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda5
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.lambda$work$14(e, runnable);
            }
        });
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$work$14(Exception exc, Runnable runnable) {
        this.busy = false;
        if (isFinishing() || isDestroyed()) {
            return;
        }
        updateStatus();
        if (exc != null) {
            showError(exc.getMessage());
        } else if (runnable != null) {
            runnable.run();
        }
    }

    private void launch(final String str, final String str2) {
        if (Storage.usesSharedContent(this) && !LocalFolder.hasAccess(this)) {
            requestFileAccess(5);
            return;
        }
        if (gameRunning()) {
            startActivity(new Intent(this, (Class<?>) GameActivity.class).addFlags(131072));
            return;
        }
        if (!Storage.ready(this, this.selectedProfile)) {
            showError("Install or import game files for " + this.selectedProfile.displayName + " first.");
            return;
        }
        if (this.selectedMod != null && ("new".equals(str) || ("continue".equals(str) && saves().isEmpty()))) {
            chooseModMap();
            return;
        }
        final GameContentProfile gameContentProfile = this.selectedProfile;
        final GameMod gameMod = this.selectedMod;
        work("Preparing " + sessionTitle() + "…", new Work() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda35
            @Override // com.sourceandroid.LauncherActivity.Work
            public final void run() throws Exception {
                this.f$0.lambda$launch$17(str, gameContentProfile, str2, gameMod);
            }
        }, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda36
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.lambda$launch$18(str, str2, gameContentProfile, gameMod);
            }
        });
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$launch$17(String str, GameContentProfile gameContentProfile, final String str2, GameMod gameMod) throws Exception {
        Storage.Lease leaseLock = Storage.lock(this);
        try {
            if ("workshop".equals(str) && WorkshopMaps.scan(Storage.content(this, gameContentProfile), Storage.user(this, gameContentProfile), gameContentProfile).stream().noneMatch(new Predicate() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda51
                @Override // java.util.function.Predicate
                public final boolean test(Object obj) {
                    return ((WorkshopMaps.Entry) obj).map.equals(str2);
                }
            })) {
                throw new IOException("This Workshop map is no longer available. Check that it is enabled in Mod manager.");
            }
            RuntimeAssets.prepare(this, gameContentProfile, gameMod == null ? null : GameMod.read(gameMod.directory));
            if (leaseLock != null) {
                leaseLock.close();
            }
        } catch (Throwable th) {
            if (leaseLock != null) {
                try {
                    leaseLock.close();
                } catch (Throwable th2) {
                    th.addSuppressed(th2);
                }
            }
            throw th;
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$launch$18(String str, String str2, GameContentProfile gameContentProfile, GameMod gameMod) {
        if ("continue".equals(str)) {
            List<File> listSaves = saves();
            if (listSaves.isEmpty()) {
                str = "new";
            } else {
                str2 = saveName(listSaves.get(0));
                str = "load";
            }
        }
        startActivity(new Intent(this, (Class<?>) GameActivity.class).putExtra("profile", gameContentProfile.id).putExtra("mod_path", gameMod == null ? null : gameMod.directory.getPath()).putExtra("action", str).putExtra("target", str2));
    }

    private List<File> saves() {
        ArrayList arrayList = new ArrayList();
        try {
            File[] fileArrListFiles = new File(sessionUser(), "save").listFiles();
            if (fileArrListFiles != null) {
                for (File file : fileArrListFiles) {
                    if (file.isFile() && file.getName().matches("[A-Za-z0-9_-]+\\.sav")) {
                        arrayList.add(file);
                    }
                }
            }
        } catch (IOException unused) {
        }
        arrayList.sort(new Comparator() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda8
            @Override // java.util.Comparator
            public final int compare(Object obj, Object obj2) {
                return Long.compare(((File) obj2).lastModified(), ((File) obj).lastModified());
            }
        });
        return arrayList;
    }

    private String saveName(File file) {
        return file.getName().substring(0, file.getName().length() - 4);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public void chooseSave() {
        final List<File> listSaves = saves();
        if (listSaves.isEmpty()) {
            showError("No saves yet. Start a new game to create one.");
            return;
        }
        int size = listSaves.size();
        String[] strArr = new String[size];
        for (int i = 0; i < size; i++) {
            strArr[i] = saveName(listSaves.get(i)) + " · " + new SimpleDateFormat("MMM d, HH:mm", Locale.getDefault()).format(new Date(listSaves.get(i).lastModified()));
        }
        new AlertDialog.Builder(this).setTitle("Load a save").setItems(strArr, new DialogInterface.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda50
            @Override // android.content.DialogInterface.OnClickListener
            public final void onClick(DialogInterface dialogInterface, int i2) {
                this.f$0.lambda$chooseSave$20(listSaves, dialogInterface, i2);
            }
        }).setNegativeButton("Cancel", (DialogInterface.OnClickListener) null).show();
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$chooseSave$20(List list, DialogInterface dialogInterface, int i) {
        launch("load", saveName((File) list.get(i)));
    }

    private String sessionTitle() {
        GameMod gameMod = this.selectedMod;
        return gameMod == null ? this.selectedProfile.displayName : gameMod.title;
    }

    private File sessionUser() throws IOException {
        GameMod gameMod = this.selectedMod;
        return gameMod == null ? Storage.user(this, this.selectedProfile) : gameMod.userDirectory(Storage.root(this), this.selectedProfile);
    }

    private String argumentKey() {
        return this.selectedMod == null ? "launch_args" : "mod_launch_args_" + this.selectedProfile.id + "_" + this.selectedMod.id;
    }

    private void selectMod(GameMod gameMod) {
        this.selectedMod = gameMod;
        SharedPreferences sharedPreferences = getSharedPreferences("mods", 0);
        HashSet hashSet = new HashSet(sharedPreferences.getStringSet("folders_" + this.selectedProfile.id, Collections.emptySet()));
        if (gameMod != null) {
            hashSet.add(gameMod.directory.getPath());
        }
        sharedPreferences.edit().putString("selected_" + this.selectedProfile.id, gameMod == null ? "" : gameMod.directory.getPath()).putStringSet("folders_" + this.selectedProfile.id, hashSet).apply();
        render();
    }

    /* JADX INFO: Access modifiers changed from: private */
    public void chooseMod() {
        if (this.busy) {
            return;
        }
        if (gameRunning()) {
            showError("Quit the running game before switching campaigns.");
        } else if (!LocalFolder.hasAccess(this)) {
            requestFileAccess(5);
        } else {
            final ArrayList arrayList = new ArrayList();
            work("Finding installed mods…", new Work() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda37
                @Override // com.sourceandroid.LauncherActivity.Work
                public final void run() throws Exception {
                    this.f$0.lambda$chooseMod$22(arrayList);
                }
            }, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda38
                @Override // java.lang.Runnable
                public final void run() {
                    this.f$0.lambda$chooseMod$26(arrayList);
                }
            });
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$chooseMod$22(List list) throws Exception {
        list.addAll(GameMod.discover(Storage.content(this, this.selectedProfile), this.selectedProfile));
        Iterator<String> it = getSharedPreferences("mods", 0).getStringSet("folders_" + this.selectedProfile.id, Collections.emptySet()).iterator();
        while (it.hasNext()) {
            try {
                final GameMod gameMod = GameMod.read(new File(it.next()));
                if (list.stream().noneMatch(new Predicate() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda0
                    @Override // java.util.function.Predicate
                    public final boolean test(Object obj) {
                        return ((GameMod) obj).id.equals(gameMod.id);
                    }
                })) {
                    list.add(gameMod);
                }
            } catch (IOException unused) {
            }
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ boolean lambda$chooseMod$23(GameMod gameMod) {
        return gameMod.id.equals(this.selectedMod.id);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$chooseMod$26(final List list) {
        if (this.selectedMod != null && list.stream().noneMatch(new Predicate() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda10
            @Override // java.util.function.Predicate
            public final boolean test(Object obj) {
                return this.f$0.lambda$chooseMod$23((GameMod) obj);
            }
        })) {
            list.add(this.selectedMod);
        }
        String[] strArr = new String[list.size() + 1];
        int i = 0;
        strArr[0] = this.selectedProfile.displayName + " · Base game";
        while (i < list.size()) {
            int i2 = i + 1;
            strArr[i2] = ((GameMod) list.get(i)).title + StringUtils.LF + ((GameMod) list.get(i)).directory;
            i = i2;
        }
        new AlertDialog.Builder(this).setTitle("Choose a campaign").setItems(strArr, new DialogInterface.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda12
            @Override // android.content.DialogInterface.OnClickListener
            public final void onClick(DialogInterface dialogInterface, int i3) {
                this.f$0.lambda$chooseMod$24(list, dialogInterface, i3);
            }
        }).setPositiveButton("Choose mod folder…", new DialogInterface.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda13
            @Override // android.content.DialogInterface.OnClickListener
            public final void onClick(DialogInterface dialogInterface, int i3) {
                this.f$0.lambda$chooseMod$25(dialogInterface, i3);
            }
        }).setNegativeButton("Cancel", (DialogInterface.OnClickListener) null).show();
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$chooseMod$24(List list, DialogInterface dialogInterface, int i) {
        selectMod(i == 0 ? null : (GameMod) list.get(i - 1));
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$chooseMod$25(DialogInterface dialogInterface, int i) {
        chooseModFolder();
    }

    /* JADX INFO: Access modifiers changed from: private */
    public void chooseWorkshopMap() {
        if (this.busy) {
            return;
        }
        if (gameRunning()) {
            showError("Quit the running game before launching a Workshop map.");
            return;
        }
        if (Storage.usesSharedContent(this) && !LocalFolder.hasAccess(this)) {
            requestFileAccess(5);
            return;
        }
        final GameContentProfile gameContentProfile = this.selectedProfile;
        final ArrayList arrayList = new ArrayList();
        work("Finding Workshop maps…", new Work() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda18
            @Override // com.sourceandroid.LauncherActivity.Work
            public final void run() throws Exception {
                this.f$0.lambda$chooseWorkshopMap$27(arrayList, gameContentProfile);
            }
        }, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda19
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.lambda$chooseWorkshopMap$30(arrayList, gameContentProfile);
            }
        });
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$chooseWorkshopMap$27(List list, GameContentProfile gameContentProfile) throws Exception {
        Storage.Lease leaseLock = Storage.lock(this);
        try {
            list.addAll(WorkshopMaps.scan(Storage.content(this, gameContentProfile), Storage.user(this, gameContentProfile), gameContentProfile));
            if (leaseLock != null) {
                leaseLock.close();
            }
        } catch (Throwable th) {
            if (leaseLock != null) {
                try {
                    leaseLock.close();
                } catch (Throwable th2) {
                    th.addSuppressed(th2);
                }
            }
            throw th;
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$chooseWorkshopMap$30(final List list, final GameContentProfile gameContentProfile) {
        if (list.isEmpty()) {
            new AlertDialog.Builder(this).setTitle("No enabled Workshop maps").setMessage("Download a map through Download from Steam and enable it in Mod manager. Asset-only mods apply automatically and do not have a map to launch.").setPositiveButton("OK", (DialogInterface.OnClickListener) null).show();
            return;
        }
        String[] strArr = new String[list.size()];
        for (int i = 0; i < list.size(); i++) {
            strArr[i] = ((WorkshopMaps.Entry) list.get(i)).title + StringUtils.LF + ((WorkshopMaps.Entry) list.get(i)).map;
        }
        new AlertDialog.Builder(this).setTitle("Workshop maps · " + gameContentProfile.displayName).setItems(strArr, new DialogInterface.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda49
            @Override // android.content.DialogInterface.OnClickListener
            public final void onClick(DialogInterface dialogInterface, int i2) {
                this.f$0.lambda$chooseWorkshopMap$29(list, gameContentProfile, dialogInterface, i2);
            }
        }).setNegativeButton("Cancel", (DialogInterface.OnClickListener) null).show();
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$chooseWorkshopMap$29(List list, GameContentProfile gameContentProfile, DialogInterface dialogInterface, int i) {
        final WorkshopMaps.Entry entry = (WorkshopMaps.Entry) list.get(i);
        new AlertDialog.Builder(this).setTitle("Start " + entry.title + "?").setMessage("Map: " + entry.map + "\nUses " + gameContentProfile.displayName + " and its enabled mods. Autosaves may be replaced; manual saves remain available.").setPositiveButton("Play", new DialogInterface.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda48
            @Override // android.content.DialogInterface.OnClickListener
            public final void onClick(DialogInterface dialogInterface2, int i2) {
                this.f$0.lambda$chooseWorkshopMap$28(entry, dialogInterface2, i2);
            }
        }).setNegativeButton("Cancel", (DialogInterface.OnClickListener) null).show();
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$chooseWorkshopMap$28(WorkshopMaps.Entry entry, DialogInterface dialogInterface, int i) {
        selectMod(null);
        launch("workshop", entry.map);
    }

    private void chooseModFolder() {
        final EditText editTextInput = this.skin.input("/storage/…/portal_stories", 1);
        final AlertDialog alertDialogCreate = new AlertDialog.Builder(this).setTitle("Mod folder").setMessage("Choose the folder containing the mod's gameinfo.txt. The mod uses " + this.selectedProfile.displayName + " as its base game. Saves stay separate. Mods requiring custom PC binaries need an Android port.").setView(inset(editTextInput)).setPositiveButton("Use folder", (DialogInterface.OnClickListener) null).setNeutralButton("Browse", new DialogInterface.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda26
            @Override // android.content.DialogInterface.OnClickListener
            public final void onClick(DialogInterface dialogInterface, int i) {
                this.f$0.lambda$chooseModFolder$31(dialogInterface, i);
            }
        }).setNegativeButton("Cancel", (DialogInterface.OnClickListener) null).create();
        alertDialogCreate.setOnShowListener(new DialogInterface.OnShowListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda27
            @Override // android.content.DialogInterface.OnShowListener
            public final void onShow(DialogInterface dialogInterface) {
                this.f$0.lambda$chooseModFolder$33(alertDialogCreate, editTextInput, dialogInterface);
            }
        });
        alertDialogCreate.show();
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$chooseModFolder$31(DialogInterface dialogInterface, int i) {
        startActivityForResult(new Intent("android.intent.action.OPEN_DOCUMENT_TREE").putExtra("android.content.extra.SHOW_ADVANCED", true), 6);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$chooseModFolder$33(final AlertDialog alertDialog, final EditText editText, DialogInterface dialogInterface) {
        alertDialog.getButton(-1).setOnClickListener(new View.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda52
            @Override // android.view.View.OnClickListener
            public final void onClick(View view) {
                this.f$0.lambda$chooseModFolder$32(editText, alertDialog, view);
            }
        });
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$chooseModFolder$32(EditText editText, AlertDialog alertDialog, View view) {
        try {
            selectMod(GameMod.read(new File(editText.getText().toString().trim())));
            alertDialog.dismiss();
        } catch (IOException e) {
            editText.setError(e.getMessage());
        }
    }

    private void chooseModMap() {
        try {
            GameMod gameMod = GameMod.read(this.selectedMod.directory);
            final String str = "start_" + this.selectedProfile.id + "_" + gameMod.id;
            final AutoCompleteTextView autoCompleteTextView = (AutoCompleteTextView) this.skin.input(new AutoCompleteTextView(this), "Starting map (without .bsp)", 1);
            autoCompleteTextView.setThreshold(0);
            autoCompleteTextView.setAdapter(new ArrayAdapter(this, android.R.layout.simple_dropdown_item_1line, gameMod.maps()));
            autoCompleteTextView.setText(getSharedPreferences("mods", 0).getString(str, gameMod.suggestedMap()));
            autoCompleteTextView.setOnClickListener(new View.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda39
                @Override // android.view.View.OnClickListener
                public final void onClick(View view) {
                    autoCompleteTextView.showDropDown();
                }
            });
            final AlertDialog alertDialogCreate = new AlertDialog.Builder(this).setTitle("Start " + gameMod.title).setMessage("Choose or enter the starting map. This choice is remembered for this mod.").setView(inset(autoCompleteTextView)).setPositiveButton("Start", (DialogInterface.OnClickListener) null).setNegativeButton("Cancel", (DialogInterface.OnClickListener) null).create();
            alertDialogCreate.setOnShowListener(new DialogInterface.OnShowListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda40
                @Override // android.content.DialogInterface.OnShowListener
                public final void onShow(DialogInterface dialogInterface) {
                    this.f$0.lambda$chooseModMap$36(alertDialogCreate, autoCompleteTextView, str, dialogInterface);
                }
            });
            alertDialogCreate.show();
        } catch (IOException e) {
            showError(e.getMessage());
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$chooseModMap$36(final AlertDialog alertDialog, final AutoCompleteTextView autoCompleteTextView, final String str, DialogInterface dialogInterface) {
        alertDialog.getButton(-1).setOnClickListener(new View.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda47
            @Override // android.view.View.OnClickListener
            public final void onClick(View view) {
                this.f$0.lambda$chooseModMap$35(autoCompleteTextView, str, alertDialog, view);
            }
        });
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$chooseModMap$35(AutoCompleteTextView autoCompleteTextView, String str, AlertDialog alertDialog, View view) {
        String strTrim = autoCompleteTextView.getText().toString().trim();
        if (!GameMod.validMap(strTrim)) {
            autoCompleteTextView.setError("Enter a map name without .bsp.");
            return;
        }
        getSharedPreferences("mods", 0).edit().putString(str, strTrim).apply();
        alertDialog.dismiss();
        launch("map", strTrim);
    }

    private void chooseImport(boolean z) {
        if (LocalFolder.hasAccess(this)) {
            startActivityForResult(new Intent("android.intent.action.OPEN_DOCUMENT_TREE").putExtra("android.content.extra.SHOW_ADVANCED", true), 1);
        } else {
            requestFileAccess(1);
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public void chooseFolder() {
        boolean z;
        if (!LocalFolder.hasAccess(this)) {
            requestFileAccess(4);
            return;
        }
        AlertDialog.Builder builder = new AlertDialog.Builder(this);
        builder.setTitle("Play from Folder · " + this.selectedProfile.displayName);
        LinearLayout linearLayout = new LinearLayout(this);
        boolean z2 = true;
        linearLayout.setOrientation(1);
        linearLayout.setPadding(dp(24.0f), dp(10.0f), dp(24.0f), dp(10.0f));
        TextView textView = new TextView(this);
        textView.setText("Choose your game folder to play without copying.\n\n• Tap 'Browse System Picker' to select the folder directly.\n• Or select a detected shared folder below and tap 'Use Path'.");
        textView.setTextColor(-7497309);
        textView.setTextSize(13.0f);
        textView.setPadding(0, 0, 0, dp(12.0f));
        linearLayout.addView(textView);
        String strCustomContent = Storage.customContent(this, this.selectedProfile.id);
        ArrayList<String> arrayList = new ArrayList();
        for (String str : LocalFolder.volumes(this)) {
            arrayList.add(str);
            arrayList.add(new File(str, "srceng").getPath());
            arrayList.add(new File(str, "Download/srceng").getPath());
            arrayList.add(new File(str, this.selectedProfile.gameDir).getPath());
        }
        String[] strArr = {new File(Environment.getExternalStorageDirectory(), "srceng").getPath(), new File(Environment.getExternalStorageDirectory(), "Download/srceng").getPath(), "/sdcard/srceng", "/sdcard/Download/srceng", "/storage/emulated/0/srceng", "/storage/emulated/0/Download/srceng", new File(Environment.getExternalStorageDirectory(), "$MuMu12Shared/srceng").getPath(), new File(Environment.getExternalStorageDirectory(), "$MuMu12Shared").getPath(), "/sdcard/$MuMu12Shared/srceng", "/sdcard/$MuMu12Shared", "/mnt/shared/srceng", "/mnt/shared"};
        for (int i = 0; i < 12; i++) {
            String str2 = strArr[i];
            if (!arrayList.contains(str2)) {
                arrayList.add(str2);
            }
        }
        ArrayList<String> arrayList2 = new ArrayList();
        String path = null;
        for (String str3 : arrayList) {
            File file = new File(str3);
            if (file.isDirectory() && !arrayList2.contains(str3)) {
                arrayList2.add(str3);
                if (path == null) {
                    try {
                        GameFolder.locate(this.selectedProfile, file);
                        path = str3;
                    } catch (IOException unused) {
                    }
                }
            }
        }
        if (strCustomContent != null && !strCustomContent.isEmpty()) {
            path = strCustomContent;
        } else if (path == null) {
            path = !arrayList2.isEmpty() ? (String) arrayList2.get(0) : new File(Environment.getExternalStorageDirectory(), "srceng").getPath();
        }
        final EditText editTextInput = this.skin.input("", 1);
        editTextInput.setText(path);
        editTextInput.setSelection(editTextInput.getText().length());
        linearLayout.addView(editTextInput);
        if (!arrayList2.isEmpty()) {
            TextView textViewLabel = this.skin.label("Detected folders · tap to use", -7497309);
            textViewLabel.setPadding(0, dp(16.0f), 0, dp(4.0f));
            linearLayout.addView(textViewLabel);
            for (final String str4 : arrayList2) {
                try {
                    GameFolder.locate(this.selectedProfile, new File(str4));
                    z = z2;
                } catch (IOException unused2) {
                    z = false;
                }
                TextView textViewText = this.skin.text(z ? "READY  " + str4 : str4, 12.0f, z ? -7943825 : -1643795);
                textViewText.setTypeface(Skin.MONO);
                textViewText.setPadding(0, dp(6.0f), 0, dp(6.0f));
                textViewText.setOnClickListener(new View.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda14
                    @Override // android.view.View.OnClickListener
                    public final void onClick(View view) {
                        editTextInput.setText(str4);
                    }
                });
                linearLayout.addView(textViewText);
                z2 = true;
            }
        }
        builder.setView(linearLayout);
        builder.setPositiveButton("Use Path", new DialogInterface.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda15
            @Override // android.content.DialogInterface.OnClickListener
            public final void onClick(DialogInterface dialogInterface, int i2) throws IOException {
                this.f$0.lambda$chooseFolder$38(editTextInput, dialogInterface, i2);
            }
        });
        builder.setNeutralButton("Browse System Picker", new DialogInterface.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda16
            @Override // android.content.DialogInterface.OnClickListener
            public final void onClick(DialogInterface dialogInterface, int i2) {
                this.f$0.lambda$chooseFolder$39(dialogInterface, i2);
            }
        });
        builder.setNegativeButton("Cancel", (DialogInterface.OnClickListener) null);
        final AlertDialog alertDialogCreate = builder.create();
        if (strCustomContent != null) {
            TextView textViewLabel2 = this.skin.label("↺ Reset to default storage path", -7497309);
            textViewLabel2.setPadding(0, dp(16.0f), 0, dp(4.0f));
            textViewLabel2.setOnClickListener(new View.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda17
                @Override // android.view.View.OnClickListener
                public final void onClick(View view) {
                    this.f$0.lambda$chooseFolder$40(alertDialogCreate, view);
                }
            });
            linearLayout.addView(textViewLabel2);
        }
        alertDialogCreate.show();
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$chooseFolder$38(EditText editText, DialogInterface dialogInterface, int i) throws IOException {
        String strTrim = editText.getText().toString().trim();
        if (strTrim.isEmpty()) {
            return;
        }
        try {
            File file = new File(strTrim);
            if (!file.exists()) {
                for (String str : LocalFolder.volumes(this)) {
                    String strReplace = strTrim.replace("/sdcard/", "").replace("/storage/emulated/0/", "");
                    if (strReplace.startsWith("/")) {
                        strReplace = strReplace.substring(1);
                    }
                    File file2 = new File(str, strReplace);
                    if (!file2.exists()) {
                        file2 = new File(str, strTrim.contains("/") ? strTrim.substring(strTrim.lastIndexOf(47) + 1) : strTrim);
                        if (file2.exists()) {
                        }
                    }
                    file = file2;
                }
                file = null;
                if (file == null) {
                    throw new IOException("Folder does not exist on this device:\n" + strTrim + "\n\nTip: Tap 'Browse System Picker' to choose the folder directly, or tap a detected folder above.");
                }
            }
            File fileLocate = GameFolder.locate(this.selectedProfile, file);
            getSharedPreferences("storage", 0).edit().putString("custom_content_" + this.selectedProfile.id, fileLocate.getAbsolutePath()).apply();
            Toast.makeText(this, "Using " + fileLocate.getAbsolutePath(), 0).show();
            render();
        } catch (IOException e) {
            showError(e.getMessage());
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$chooseFolder$39(DialogInterface dialogInterface, int i) {
        startActivityForResult(new Intent("android.intent.action.OPEN_DOCUMENT_TREE").putExtra("android.content.extra.SHOW_ADVANCED", true), 4);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$chooseFolder$40(AlertDialog alertDialog, View view) {
        getSharedPreferences("storage", 0).edit().remove("custom_content_" + this.selectedProfile.id).apply();
        alertDialog.dismiss();
        Toast.makeText(this, "Reset to default storage", 0).show();
        render();
    }

    private void requestFileAccess(int i) {
        if (Build.VERSION.SDK_INT >= 30) {
            try {
                Intent intent = new Intent("android.settings.MANAGE_APP_ALL_FILES_ACCESS_PERMISSION");
                intent.setData(Uri.parse("package:" + getPackageName()));
                startActivityForResult(intent, i);
                return;
            } catch (Exception unused) {
                startActivityForResult(new Intent("android.settings.MANAGE_ALL_FILES_ACCESS_PERMISSION"), i);
                return;
            }
        }
        requestPermissions(new String[]{"android.permission.WRITE_EXTERNAL_STORAGE"}, i);
    }

    @Override // android.app.Activity
    protected void onActivityResult(int i, int i2, Intent intent) {
        if (i2 != -1 || intent == null) {
            return;
        }
        final Uri data = intent.getData();
        if (i == 1) {
            startForegroundService(new Intent(this, (Class<?>) ImportService.class).setData(data).putExtra("profile", this.selectedProfile.id));
            return;
        }
        if (i == 6 && data != null) {
            try {
                selectMod(GameMod.read(LocalFolder.path(this, data)));
                return;
            } catch (IOException e) {
                showError(e.getMessage());
                return;
            }
        }
        if (i == 4 && data != null) {
            try {
                getSharedPreferences("storage", 0).edit().putString("custom_content_" + this.selectedProfile.id, GameFolder.locate(this.selectedProfile, LocalFolder.path(this, data)).getAbsolutePath()).apply();
                render();
                return;
            } catch (IOException e2) {
                showError(e2.getMessage());
                return;
            }
        }
        if (i == 2 && data != null) {
            work("Backing up saves…", new Work() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda28
                @Override // com.sourceandroid.LauncherActivity.Work
                public final void run() throws Exception {
                    this.f$0.lambda$onActivityResult$41(data);
                }
            }, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda29
                @Override // java.lang.Runnable
                public final void run() {
                    this.f$0.lambda$onActivityResult$42();
                }
            });
        } else {
            if (i != 3 || data == null) {
                return;
            }
            work("Restoring saves…", new Work() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda30
                @Override // com.sourceandroid.LauncherActivity.Work
                public final void run() throws Exception {
                    this.f$0.lambda$onActivityResult$43(data);
                }
            }, new Runnable() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda31
                @Override // java.lang.Runnable
                public final void run() {
                    this.f$0.lambda$onActivityResult$44();
                }
            });
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$onActivityResult$41(Uri uri) throws Exception {
        OutputStream outputStreamOpenOutputStream = getContentResolver().openOutputStream(uri);
        try {
            Storage.exportSaves(sessionUser(), outputStreamOpenOutputStream);
            if (outputStreamOpenOutputStream != null) {
                outputStreamOpenOutputStream.close();
            }
        } catch (Throwable th) {
            if (outputStreamOpenOutputStream != null) {
                try {
                    outputStreamOpenOutputStream.close();
                } catch (Throwable th2) {
                    th.addSuppressed(th2);
                }
            }
            throw th;
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$onActivityResult$42() {
        Toast.makeText(this, "Saves exported successfully", 0).show();
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$onActivityResult$43(Uri uri) throws Exception {
        InputStream inputStreamOpenInputStream = getContentResolver().openInputStream(uri);
        try {
            Storage.restoreSaves(sessionUser(), inputStreamOpenInputStream);
            if (inputStreamOpenInputStream != null) {
                inputStreamOpenInputStream.close();
            }
        } catch (Throwable th) {
            if (inputStreamOpenInputStream != null) {
                try {
                    inputStreamOpenInputStream.close();
                } catch (Throwable th2) {
                    th.addSuppressed(th2);
                }
            }
            throw th;
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$onActivityResult$44() {
        Toast.makeText(this, "Saves restored successfully", 0).show();
    }

    /* JADX INFO: Access modifiers changed from: private */
    public void coop() {
        new AlertDialog.Builder(this).setTitle("Portal 2 Co-op").setMessage("Host a co-op game or connect to another player on your Wi-Fi network.").setPositiveButton("Host Game", new DialogInterface.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda32
            @Override // android.content.DialogInterface.OnClickListener
            public final void onClick(DialogInterface dialogInterface, int i) {
                this.f$0.lambda$coop$45(dialogInterface, i);
            }
        }).setNeutralButton("Connect to IP", new DialogInterface.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda34
            @Override // android.content.DialogInterface.OnClickListener
            public final void onClick(DialogInterface dialogInterface, int i) {
                this.f$0.lambda$coop$47(dialogInterface, i);
            }
        }).setNegativeButton("Cancel", (DialogInterface.OnClickListener) null).show();
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$coop$45(DialogInterface dialogInterface, int i) {
        launch("host", null);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$coop$47(DialogInterface dialogInterface, int i) {
        final EditText editTextInput = this.skin.input("192.168.1.xxx", 1);
        new AlertDialog.Builder(this).setTitle("Connect to Partner").setView(inset(editTextInput)).setPositiveButton("Connect", new DialogInterface.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda42
            @Override // android.content.DialogInterface.OnClickListener
            public final void onClick(DialogInterface dialogInterface2, int i2) {
                this.f$0.lambda$coop$46(editTextInput, dialogInterface2, i2);
            }
        }).setNegativeButton("Cancel", (DialogInterface.OnClickListener) null).show();
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$coop$46(EditText editText, DialogInterface dialogInterface, int i) {
        launch("connect", editText.getText().toString().trim());
    }

    /* JADX INFO: Access modifiers changed from: private */
    public void settings() {
        final SharedPreferences sharedPreferences = getSharedPreferences("settings", 0);
        LinearLayout linearLayout = new LinearLayout(this);
        linearLayout.setOrientation(1);
        linearLayout.setPadding(dp(20.0f), dp(10.0f), dp(20.0f), dp(10.0f));
        final CheckBox checkBoxCheck = this.skin.check("Enable Touch Controls");
        checkBoxCheck.setChecked(sharedPreferences.getBoolean("touch", true));
        linearLayout.addView(checkBoxCheck);
        final CheckBox checkBoxCheck2 = this.skin.check("Invert Y-Axis (Pitch)");
        checkBoxCheck2.setChecked(sharedPreferences.getBoolean("invert", false));
        linearLayout.addView(checkBoxCheck2);
        final CheckBox checkBoxCheck3 = this.skin.check("Auto-Exposure Correction");
        checkBoxCheck3.setChecked(sharedPreferences./* fs4: this checkbox now defaults to OFF (replaces the fs3 annotation). Same change, but the fs3 smali build placed a const between invoke and move-result (invalid bytecode; ART VerifyError -> launcher crash before engine start). The fs4 build fixes the ordering; see docs/build/FS4_CHANGES.md */ getBoolean("autoexposure", true));
        linearLayout.addView(checkBoxCheck3);
        final CheckBox checkBoxCheck4 = this.skin.check("Reduce Light Flicker");
        checkBoxCheck4.setChecked(sharedPreferences.getBoolean("reduce_light_flicker", true));
        if ("portal2".equals("portal2")) {
            linearLayout.addView(checkBoxCheck4);
        }
        final TextView textViewLabel = this.skin.label("Framerate Limit: " + sharedPreferences.getInt("fps", 60) + " FPS", -7497309);
        textViewLabel.setPadding(dp(6.0f), dp(16.0f), 0, dp(4.0f));
        linearLayout.addView(textViewLabel);
        final SeekBar seekBar = new SeekBar(this);
        GradientDrawable gradientDrawable = new GradientDrawable();
        gradientDrawable.setColor(this.skin.accent);
        gradientDrawable.setSize(dp(8.0f), dp(20.0f));
        seekBar.setThumb(gradientDrawable);
        seekBar.setMax(3);
        int i = sharedPreferences.getInt("fps", 60);
        seekBar.setProgress(i != 30 ? i == 60 ? 1 : i == 90 ? 2 : 3 : 0);
        final int[] iArr = {30, 60, 90, 120};
        seekBar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() { // from class: com.sourceandroid.LauncherActivity.2
            @Override // android.widget.SeekBar.OnSeekBarChangeListener
            public void onStartTrackingTouch(SeekBar seekBar2) {
            }

            @Override // android.widget.SeekBar.OnSeekBarChangeListener
            public void onStopTrackingTouch(SeekBar seekBar2) {
            }

            @Override // android.widget.SeekBar.OnSeekBarChangeListener
            public void onProgressChanged(SeekBar seekBar2, int i2, boolean z) {
                textViewLabel.setText("Framerate Limit: " + iArr[i2] + " FPS");
            }
        });
        linearLayout.addView(seekBar);
        new AlertDialog.Builder(this).setTitle("Display & Controls").setView(linearLayout).setPositiveButton("Save", new DialogInterface.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda7
            @Override // android.content.DialogInterface.OnClickListener
            public final void onClick(DialogInterface dialogInterface, int i2) {
                sharedPreferences.edit().putBoolean("touch", checkBoxCheck.isChecked()).putBoolean("invert", checkBoxCheck2.isChecked()).putBoolean("autoexposure", checkBoxCheck3.isChecked()).putBoolean("reduce_light_flicker", checkBoxCheck4.isChecked()).putInt("fps", iArr[seekBar.getProgress()]).apply();
            }
        }).setNegativeButton("Cancel", (DialogInterface.OnClickListener) null).show();
    }

    /* JADX INFO: Access modifiers changed from: private */
    public void launchArguments() {
        final SharedPreferences sharedPreferences = getSharedPreferences("settings", 0);
        final EditText editTextInput = this.skin.input("-novid -console +sv_cheats 1", 1);
        editTextInput.setSingleLine(false);
        final String strArgumentKey = argumentKey();
        editTextInput.setText(sharedPreferences.getString(strArgumentKey, ""));
        new AlertDialog.Builder(this).setTitle("Launch arguments · " + sessionTitle()).setMessage("Add custom Source engine command-line flags or cvars:").setView(inset(editTextInput)).setPositiveButton("Save", new DialogInterface.OnClickListener() { // from class: com.sourceandroid.LauncherActivity$$ExternalSyntheticLambda43
            @Override // android.content.DialogInterface.OnClickListener
            public final void onClick(DialogInterface dialogInterface, int i) {
                sharedPreferences.edit().putString(strArgumentKey, editTextInput.getText().toString().trim()).apply();
            }
        }).setNegativeButton("Cancel", (DialogInterface.OnClickListener) null).show();
    }
}
