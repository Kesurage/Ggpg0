package com.sourceandroid;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.drawable.Icon;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import io.ktor.http.ContentType;
import java.io.File;
import java.io.IOException;
import java.util.Locale;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.function.Consumer;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
public final class SteamDownloadService extends Service {
    private static final String CHANNEL = "steam_downloads";
    private static final int NOTIFICATION = 4202;
    static final String PREFS = "steam_download_v1";
    static final String STAGING_DIR = ".steam-downloads";
    private static Credentials credentials;
    private static volatile boolean discarding;
    private static volatile SteamDownloadService instance;
    private static volatile boolean starting;
    private volatile long completed;
    private volatile CompletableFuture<String> guard;
    private volatile boolean installing;
    private volatile boolean pauseRequested;
    private volatile SteamSession session;
    private volatile long total;
    private PowerManager.WakeLock wakeLock;
    private volatile Thread worker;
    private volatile String challenge = "";
    private volatile String message = "Starting Steam download…";

    @Override // android.app.Service
    public IBinder onBind(Intent intent) {
        return null;
    }

    static final class Credentials {
        String password;
        final boolean remember;
        String username;

        Credentials(String str, String str2, boolean z) {
            this.username = str;
            this.password = str2;
            this.remember = z;
        }
    }

    static SharedPreferences prefs(Context context) {
        return context.getSharedPreferences(PREFS, 0);
    }

    static File staging(Context context, String str) throws IOException {
        if (!str.matches("[a-f0-9-]{36}")) {
            throw new IOException("Invalid saved download request");
        }
        return SteamFiles.inside(new File(Storage.usesSharedContent(context) ? Storage.sharedRoot() : Storage.root(context), STAGING_DIR), str);
    }

    static boolean active() {
        return starting || instance != null;
    }

    static boolean discarding() {
        return discarding;
    }

    private static void removeAbandonedStaging(Context context, String str) {
        File fileSharedRoot = Storage.usesSharedContent(context) ? Storage.sharedRoot() : null;
        if (fileSharedRoot == null) {
            try {
                fileSharedRoot = Storage.root(context);
            } catch (IOException unused) {
                return;
            }
        }
        File[] fileArrListFiles = new File(fileSharedRoot, STAGING_DIR).listFiles();
        if (fileArrListFiles == null) {
            return;
        }
        for (File file : fileArrListFiles) {
            if (!file.getName().equals(str)) {
                try {
                    SteamFiles.deleteTree(file);
                } catch (IOException unused2) {
                }
            }
        }
    }

    static void discard(Context context, final Consumer<String> consumer) {
        synchronized (SteamDownloadService.class) {
            if (!active() && !discarding) {
                discarding = true;
                final Context applicationContext = context.getApplicationContext();
                final String string = prefs(applicationContext).getString("token", "");
                new Thread(new Runnable() { // from class: com.sourceandroid.SteamDownloadService$$ExternalSyntheticLambda0
                    @Override // java.lang.Runnable
                    public final void run() {
                        SteamDownloadService.lambda$discard$1(string, applicationContext, consumer);
                    }
                }, "Steam staging cleanup").start();
            }
        }
    }

    static /* synthetic */ void lambda$discard$1(String str, Context context, final Consumer consumer) {
        final String message;
        try {
            if (!str.isEmpty()) {
                File fileStaging = staging(context, str);
                SteamInstallBridge.abandon(context, SteamFiles.inside(fileStaging, "payload"));
                SteamFiles.deleteTree(fileStaging);
            }
            removeAbandonedStaging(context, "");
        } catch (Throwable th) {
            try {
                message = th.getMessage() != null ? th.getMessage() : "Could not remove download staging.";
            } finally {
                discarding = false;
            }
        }
        if (!prefs(context).edit().clear().commit()) {
            throw new IOException("Could not clear saved download request");
        }
        discarding = false;
        message = null;
        new Handler(Looper.getMainLooper()).post(new Runnable() { // from class: com.sourceandroid.SteamDownloadService$$ExternalSyntheticLambda4
            @Override // java.lang.Runnable
            public final void run() {
                consumer.accept(message);
            }
        });
    }

    static boolean activationPending(Context context) {
        return SteamInstallBridge.pending(context);
    }

    static String challenge() {
        return instance == null ? "" : instance.challenge;
    }

    static boolean canPause() {
        return (!active() || instance == null || instance.installing) ? false : true;
    }

    static void submitCode(String str) {
        SteamDownloadService steamDownloadService = instance;
        if (steamDownloadService == null || steamDownloadService.guard == null || str.trim().isEmpty()) {
            return;
        }
        steamDownloadService.guard.complete(str.trim().toUpperCase(Locale.ROOT));
        steamDownloadService.challenge = "";
    }

    static String status(Context context) {
        if (instance != null && active()) {
            return instance.message;
        }
        String string = prefs(context).getString("state", "idle");
        if (string.equals("running") || string.equals("installing")) {
            return "Download interrupted. Resume to continue.";
        }
        return prefs(context).getString(ContentType.Message.TYPE, "Sign in with the Steam account that owns the game.");
    }

    static long completed(Context context) {
        return (!active() || instance == null) ? prefs(context).getLong("completed", 0L) : instance.completed;
    }

    static long total(Context context) {
        return (!active() || instance == null) ? prefs(context).getLong("total", 0L) : instance.total;
    }

    static synchronized void start(Context context, String str, String str2, String str3, Credentials credentials2, boolean z) throws Exception {
        if (active()) {
            throw new IOException("A Steam download is already running");
        }
        if (discarding) {
            throw new IOException("The previous download is still being removed");
        }
        if (!LocalFolder.hasAccess(context)) {
            throw new IOException("Grant storage access before downloading");
        }
        if (GameContentProfile.forId(str) == null) {
            throw new IOException("Unknown game profile");
        }
        if (!z && activationPending(context)) {
            throw new IOException("Resume the previous Steam activation first");
        }
        SharedPreferences sharedPreferencesPrefs = prefs(context);
        if (z && sharedPreferencesPrefs.getString("token", "").isEmpty()) {
            throw new IOException("There is no download to resume");
        }
        if (!z) {
            if (!str2.isEmpty()) {
                SteamFiles.workshopId(str2);
            }
            if ((sharedPreferencesPrefs.getString("token", "").isEmpty() || "complete".equals(sharedPreferencesPrefs.getString("state", "")) || !str.equals(sharedPreferencesPrefs.getString("profile", "")) || !str2.equals(sharedPreferencesPrefs.getString("workshop", "")) || !str3.equals(sharedPreferencesPrefs.getString("language", ""))) && !sharedPreferencesPrefs.edit().clear().putString("profile", str).putString("workshop", str2).putString("language", str3).putString("token", UUID.randomUUID().toString()).putString("state", "paused").commit()) {
                throw new IOException("Could not save Steam download request");
            }
        }
        credentials = credentials2;
        starting = true;
        try {
            context.startForegroundService(new Intent(context, (Class<?>) SteamDownloadService.class));
        } catch (RuntimeException e) {
            starting = false;
            credentials = null;
            throw e;
        }
    }

    static void pause() {
        SteamDownloadService steamDownloadService = instance;
        if (steamDownloadService == null) {
            return;
        }
        synchronized (steamDownloadService) {
            if (steamDownloadService.installing) {
                return;
            }
            steamDownloadService.pauseRequested = true;
            Thread thread = steamDownloadService.worker;
            if (thread != null) {
                thread.interrupt();
            }
            if (steamDownloadService.guard != null) {
                steamDownloadService.guard.cancel(true);
            }
            SteamSession steamSession = steamDownloadService.session;
            if (steamSession != null) {
                steamSession.http.dispatcher().cancelAll();
            }
        }
    }

    @Override // android.app.Service
    public void onCreate() {
        super.onCreate();
        instance = this;
        ((NotificationManager) getSystemService(NotificationManager.class)).createNotificationChannel(new NotificationChannel(CHANNEL, "Steam downloads", 2));
    }

    @Override // android.app.Service
    public int onStartCommand(Intent intent, int i, int i2) {
        final Credentials credentials2;
        if (intent != null && "pause".equals(intent.getAction())) {
            if (this.worker == null) {
                stopSelf();
            } else {
                pause();
            }
            return 2;
        }
        startForeground(NOTIFICATION, notification());
        if (this.worker != null) {
            return 2;
        }
        synchronized (SteamDownloadService.class) {
            credentials2 = credentials;
            credentials = null;
        }
        if (credentials2 == null) {
            starting = false;
            stopForeground(1);
            stopSelf();
            return 2;
        }
        this.pauseRequested = false;
        this.worker = new Thread(new Runnable() { // from class: com.sourceandroid.SteamDownloadService$$ExternalSyntheticLambda3
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.lambda$onStartCommand$2(credentials2);
            }
        }, "Steam download");
        starting = false;
        this.worker.start();
        return 2;
    }

    /* JADX INFO: Access modifiers changed from: private */
    /* JADX WARN: Removed duplicated region for block: B:131:0x01dc A[EXC_TOP_SPLITTER, SYNTHETIC] */
    /* JADX WARN: Removed duplicated region for block: B:158:? A[Catch: all -> 0x01ee, SYNTHETIC, TryCatch #4 {all -> 0x01ee, blocks: (B:3:0x000b, B:5:0x0023, B:56:0x019f, B:97:0x01e5, B:96:0x01e2, B:98:0x01e6, B:99:0x01ed, B:92:0x01dc), top: B:138:0x000b, inners: #0 }] */
    /* renamed from: runDownload, reason: merged with bridge method [inline-methods] */
    /*
        Code decompiled incorrectly, please refer to instructions dump.
        To view partially-correct add '--show-bad-code' argument
    */
    public void lambda$onStartCommand$2(com.sourceandroid.SteamDownloadService.Credentials r25) {
        /*
            Method dump skipped, instructions count: 588
            To view this dump add '--comments-level debug' option
        */
        throw new UnsupportedOperationException("Method not decompiled: com.sourceandroid.SteamDownloadService.lambda$onStartCommand$2(com.sourceandroid.SteamDownloadService$Credentials):void");
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$runDownload$3(String str) {
        update(str, 0L, 0L);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public CompletableFuture<String> code(String str) {
        this.challenge = str;
        this.guard = new CompletableFuture<>();
        return this.guard;
    }

    private void beginInstall(String str) {
        this.installing = true;
        update(str, 0L, 0L);
        persist("installing", str);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public void update(String str, long j, long j2) {
        this.message = str;
        this.completed = j;
        this.total = j2;
        NotificationManager notificationManager = (NotificationManager) getSystemService(NotificationManager.class);
        if (notificationManager != null) {
            notificationManager.notify(NOTIFICATION, notification());
        }
    }

    private void persist(String str, String str2) {
        prefs(this).edit().putString("state", str).putString(ContentType.Message.TYPE, str2).putLong("completed", this.completed).putLong("total", this.total).apply();
    }

    private Notification notification() {
        PendingIntent service = PendingIntent.getService(this, 2, new Intent(this, (Class<?>) SteamDownloadService.class).setAction("pause"), 67108864);
        Notification.Builder ongoing = new Notification.Builder(this, CHANNEL).setSmallIcon(android.R.drawable.stat_sys_download).setContentTitle("Steam Download").setContentText(this.message).setContentIntent(PendingIntent.getActivity(this, 0, new Intent(this, (Class<?>) SteamDownloadActivity.class), 67108864)).setOngoing(true);
        if (this.total > 0) {
            ongoing.setProgress(1000, (int) Math.min(1000L, (this.completed * 1000) / this.total), false);
        } else {
            ongoing.setProgress(1000, 0, true);
        }
        if (canPause()) {
            ongoing.addAction(new Notification.Action.Builder((Icon) null, "Pause", service).build());
        }
        return ongoing.build();
    }
}
