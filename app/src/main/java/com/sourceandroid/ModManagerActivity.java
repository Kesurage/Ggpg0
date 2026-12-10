package com.sourceandroid;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.ToggleButton;
import com.sourceandroid.ModManager;
import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
public final class ModManagerActivity extends Activity {
    private boolean destroyed;
    private String focusedMod;
    private LinearLayout modList;
    private boolean operationInProgress;
    private Button permissionButton;
    private int refreshGeneration;
    private Skin skin;
    private TextView status;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private List<ModManager.GameSection> displayedSections = Collections.emptyList();

    @Override // android.app.Activity
    protected void onCreate(Bundle bundle) {
        super.onCreate(bundle);
        buildViews();
    }

    @Override // android.app.Activity
    protected void onResume() {
        super.onResume();
        refresh(null);
    }

    @Override // android.app.Activity
    protected void onDestroy() {
        this.destroyed = true;
        this.refreshGeneration++;
        this.worker.shutdownNow();
        super.onDestroy();
    }

    private void buildViews() {
        Skin skinOf = Skin.of(this, getIntent().getStringExtra("franchise"));
        this.skin = skinOf;
        LinearLayout linearLayoutScreen = skinOf.screen("Mod manager", "Asset packs in custom/ folders. To play a campaign with its own gameinfo.txt, use Launch a mod in the launcher.");
        Skin skin = this.skin;
        LinearLayout linearLayoutPanel = skin.panel(skin.accent);
        TextView textViewText = this.skin.text("", 14.0f, -1643795);
        this.status = textViewText;
        linearLayoutPanel.addView(textViewText);
        Button buttonPrimary = this.skin.primary("Grant storage access", new Runnable() { // from class: com.sourceandroid.ModManagerActivity$$ExternalSyntheticLambda0
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.requestStorageAccess();
            }
        });
        this.permissionButton = buttonPrimary;
        buttonPrimary.setVisibility(8);
        linearLayoutPanel.addView(this.permissionButton, this.skin.below(12.0f));
        linearLayoutScreen.addView(linearLayoutPanel, this.skin.below(20.0f));
        LinearLayout linearLayout = new LinearLayout(this);
        this.modList = linearLayout;
        linearLayout.setOrientation(1);
        linearLayoutScreen.addView(this.modList);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public void requestStorageAccess() {
        if (Build.VERSION.SDK_INT >= 30) {
            try {
                Intent intent = new Intent("android.settings.MANAGE_APP_ALL_FILES_ACCESS_PERMISSION");
                intent.setData(Uri.parse("package:" + getPackageName()));
                startActivity(intent);
            } catch (Exception unused) {
                startActivity(new Intent("android.settings.MANAGE_ALL_FILES_ACCESS_PERMISSION"));
            }
        }
    }

    private void refresh(final String str) {
        final int i = this.refreshGeneration + 1;
        this.refreshGeneration = i;
        if (!LocalFolder.hasAccess(this)) {
            this.status.setText("Allow storage access to view and manage game mods.");
            this.permissionButton.setVisibility(0);
            this.modList.removeAllViews();
        } else {
            this.permissionButton.setVisibility(8);
            this.status.setText(str != null ? str : "Scanning for custom mods…");
            this.worker.execute(new Runnable() { // from class: com.sourceandroid.ModManagerActivity$$ExternalSyntheticLambda2
                @Override // java.lang.Runnable
                public final void run() {
                    this.f$0.lambda$refresh$2(i, str);
                }
            });
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$refresh$2(final int i, final String str) {
        try {
            File file = new File(Storage.root(this), "user");
            final ArrayList arrayList = new ArrayList();
            for (GameContentProfile gameContentProfile : GameContentProfile.all()) {
                arrayList.addAll(ModManager.scan(Storage.content(this, gameContentProfile), file, Collections.singletonList(gameContentProfile)));
            }
            this.ui.post(new Runnable() { // from class: com.sourceandroid.ModManagerActivity$$ExternalSyntheticLambda6
                @Override // java.lang.Runnable
                public final void run() {
                    this.f$0.lambda$refresh$0(i, arrayList, str);
                }
            });
        } catch (IOException e) {
            this.ui.post(new Runnable() { // from class: com.sourceandroid.ModManagerActivity$$ExternalSyntheticLambda7
                @Override // java.lang.Runnable
                public final void run() {
                    this.f$0.lambda$refresh$1(i, e);
                }
            });
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$refresh$0(int i, List list, String str) {
        if (this.destroyed || i != this.refreshGeneration) {
            return;
        }
        this.displayedSections = list;
        renderSections(list);
        if (str == null) {
            Iterator it = list.iterator();
            int size = 0;
            while (it.hasNext()) {
                size += ((ModManager.GameSection) it.next()).mods.size();
            }
            this.status.setText(size == 0 ? "No custom mods found in custom/ directories." : size + " custom mod(s) found.");
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$refresh$1(int i, IOException iOException) {
        if (this.destroyed || i != this.refreshGeneration) {
            return;
        }
        this.status.setText("Error scanning mods: " + iOException.getMessage());
    }

    private void renderSections(List<ModManager.GameSection> list) {
        String str;
        this.modList.removeAllViews();
        for (final ModManager.GameSection gameSection : list) {
            if (!gameSection.mods.isEmpty()) {
                this.modList.addView(this.skin.section(gameSection.profile.displayName), this.skin.below(28.0f));
                for (final ModManager.ModEntry modEntry : gameSection.mods) {
                    final ToggleButton toggleButton = this.skin.toggle(modEntry.enabled);
                    toggleButton.setEnabled((this.operationInProgress || modEntry.conflict) ? false : true);
                    toggleButton.setContentDescription(modEntry.name);
                    toggleButton.setOnClickListener(new View.OnClickListener() { // from class: com.sourceandroid.ModManagerActivity$$ExternalSyntheticLambda5
                        @Override // android.view.View.OnClickListener
                        public final void onClick(View view) {
                            this.f$0.lambda$renderSections$3(gameSection, modEntry, toggleButton, view);
                        }
                    });
                    LinearLayout linearLayout = new LinearLayout(this);
                    linearLayout.setGravity(16);
                    Skin skin = this.skin;
                    if (modEntry.conflict) {
                        str = "Conflict";
                    } else if (modEntry.kind == ModManager.Kind.FOLDER) {
                        str = "Folder";
                    } else {
                        str = modEntry.kind == ModManager.Kind.VPK ? "VPK" : "Mixed";
                    }
                    linearLayout.addView(skin.tag(str, modEntry.conflict ? -1548209 : -10787217));
                    LinearLayout.LayoutParams layoutParams = new LinearLayout.LayoutParams(this.skin.dp(52.0f), this.skin.dp(30.0f));
                    layoutParams.leftMargin = this.skin.dp(12.0f);
                    linearLayout.addView(toggleButton, layoutParams);
                    this.modList.addView(this.skin.row(modEntry.name, null, linearLayout, null));
                    if ((gameSection.profile.id + "/" + modEntry.name).equals(this.focusedMod)) {
                        toggleButton.requestFocus();
                    }
                }
            }
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$renderSections$3(ModManager.GameSection gameSection, ModManager.ModEntry modEntry, ToggleButton toggleButton, View view) {
        this.focusedMod = gameSection.profile.id + "/" + modEntry.name;
        toggleMod(modEntry, toggleButton.isChecked());
    }

    private void toggleMod(final ModManager.ModEntry modEntry, final boolean z) {
        if (this.operationInProgress) {
            return;
        }
        this.operationInProgress = true;
        this.status.setText((z ? "Enabling " : "Disabling ") + modEntry.name + "…");
        this.worker.execute(new Runnable() { // from class: com.sourceandroid.ModManagerActivity$$ExternalSyntheticLambda1
            @Override // java.lang.Runnable
            public final void run() throws Exception {
                this.f$0.lambda$toggleMod$6(modEntry, z);
            }
        });
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$toggleMod$6(final ModManager.ModEntry modEntry, final boolean z) throws Exception {
        try {
            ModManager.setEnabled(modEntry, z);
            this.ui.post(new Runnable() { // from class: com.sourceandroid.ModManagerActivity$$ExternalSyntheticLambda3
                @Override // java.lang.Runnable
                public final void run() {
                    this.f$0.lambda$toggleMod$4(z, modEntry);
                }
            });
        } catch (IOException e) {
            this.ui.post(new Runnable() { // from class: com.sourceandroid.ModManagerActivity$$ExternalSyntheticLambda4
                @Override // java.lang.Runnable
                public final void run() {
                    this.f$0.lambda$toggleMod$5(modEntry, e);
                }
            });
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$toggleMod$4(boolean z, ModManager.ModEntry modEntry) {
        this.operationInProgress = false;
        refresh((z ? "Enabled " : "Disabled ") + modEntry.name);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$toggleMod$5(ModManager.ModEntry modEntry, IOException iOException) {
        this.operationInProgress = false;
        refresh("Failed to update " + modEntry.name + ": " + iOException.getMessage());
    }
}
