package com.sourceandroid;

import in.dragonbra.javasteam.enums.EResult;
import in.dragonbra.javasteam.protobufs.steamclient.SteammessagesContentsystemSteamclient;
import in.dragonbra.javasteam.protobufs.steamclient.SteammessagesPublishedfileSteamclient;
import in.dragonbra.javasteam.rpc.service.ContentServerDirectory;
import in.dragonbra.javasteam.rpc.service.PublishedFile;
import in.dragonbra.javasteam.steam.authentication.AuthPollResult;
import in.dragonbra.javasteam.steam.authentication.AuthSessionDetails;
import in.dragonbra.javasteam.steam.authentication.CredentialsAuthSession;
import in.dragonbra.javasteam.steam.authentication.IAuthenticator;
import in.dragonbra.javasteam.steam.cdn.Client;
import in.dragonbra.javasteam.steam.cdn.Server;
import in.dragonbra.javasteam.steam.handlers.steamapps.PICSProductInfo;
import in.dragonbra.javasteam.steam.handlers.steamapps.PICSRequest;
import in.dragonbra.javasteam.steam.handlers.steamapps.SteamApps;
import in.dragonbra.javasteam.steam.handlers.steamapps.callback.DepotKeyCallback;
import in.dragonbra.javasteam.steam.handlers.steamapps.callback.PICSProductInfoCallback;
import in.dragonbra.javasteam.steam.handlers.steamapps.callback.PICSTokensCallback;
import in.dragonbra.javasteam.steam.handlers.steamunifiedmessages.SteamUnifiedMessages;
import in.dragonbra.javasteam.steam.handlers.steamunifiedmessages.callback.ServiceMethodResponse;
import in.dragonbra.javasteam.steam.handlers.steamuser.LogOnDetails;
import in.dragonbra.javasteam.steam.handlers.steamuser.SteamUser;
import in.dragonbra.javasteam.steam.handlers.steamuser.callback.LoggedOffCallback;
import in.dragonbra.javasteam.steam.handlers.steamuser.callback.LoggedOnCallback;
import in.dragonbra.javasteam.steam.steamclient.SteamClient;
import in.dragonbra.javasteam.steam.steamclient.callbackmgr.CallbackManager;
import in.dragonbra.javasteam.steam.steamclient.callbacks.ConnectedCallback;
import in.dragonbra.javasteam.steam.steamclient.callbacks.DisconnectedCallback;
import in.dragonbra.javasteam.steam.steamclient.configuration.ISteamConfigurationBuilder;
import in.dragonbra.javasteam.steam.steamclient.configuration.SteamConfiguration;
import in.dragonbra.javasteam.types.AsyncJobMultiple;
import in.dragonbra.javasteam.types.ChunkData;
import in.dragonbra.javasteam.types.DepotManifest;
import in.dragonbra.javasteam.types.KeyValue;
import in.dragonbra.javasteam.util.compat.Consumer;
import io.ktor.client.utils.CacheControl;
import java.io.Closeable;
import java.io.IOException;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.OkHttpClient;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
final class SteamSession implements AutoCloseable {
    private final Map<Integer, KeyValue> appInfo;
    final SteamApps apps;
    private final Map<String, String> authTokens;
    private final CallbackManager callbacks;
    private final Client cdn;
    final AtomicInteger cdnRetries;
    final SteamClient client;
    private volatile boolean closed;
    private final CompletableFuture<Void> connected;
    private final Set<String> deniedTokens;
    final ContentServerDirectory directory;
    private volatile boolean disconnected;
    final OkHttpClient http = new OkHttpClient.Builder().connectTimeout(20, TimeUnit.SECONDS).readTimeout(45, TimeUnit.SECONDS).callTimeout(75, TimeUnit.SECONDS).followSslRedirects(false).build();
    private final CompletableFuture<EResult> loggedOn;
    final PublishedFile published;
    private final Thread pump;
    private List<Server> servers;
    private final List<Closeable> subscriptions;

    /* JADX INFO: Access modifiers changed from: private */
    interface CdnRequest<T> {
        T run(Server server, String str) throws Exception;
    }

    interface Status {
        void show(String str);
    }

    SteamSession() {
        ArrayList arrayList = new ArrayList();
        this.subscriptions = arrayList;
        this.connected = new CompletableFuture<>();
        this.loggedOn = new CompletableFuture<>();
        this.appInfo = new HashMap();
        this.authTokens = new ConcurrentHashMap();
        this.deniedTokens = ConcurrentHashMap.newKeySet();
        this.cdnRetries = new AtomicInteger();
        SteamClient steamClient = new SteamClient(SteamConfiguration.create(new Consumer() { // from class: com.sourceandroid.SteamSession$$ExternalSyntheticLambda2
            @Override // in.dragonbra.javasteam.util.compat.Consumer
            public final void accept(Object obj) {
                this.f$0.lambda$new$0((ISteamConfigurationBuilder) obj);
            }
        }));
        this.client = steamClient;
        CallbackManager callbackManager = new CallbackManager(steamClient);
        this.callbacks = callbackManager;
        this.apps = (SteamApps) steamClient.getHandler(SteamApps.class);
        SteamUnifiedMessages steamUnifiedMessages = (SteamUnifiedMessages) steamClient.getHandler(SteamUnifiedMessages.class);
        this.directory = (ContentServerDirectory) steamUnifiedMessages.createService(ContentServerDirectory.class);
        this.published = (PublishedFile) steamUnifiedMessages.createService(PublishedFile.class);
        this.cdn = new Client(steamClient);
        arrayList.add(callbackManager.subscribe(ConnectedCallback.class, new Consumer() { // from class: com.sourceandroid.SteamSession$$ExternalSyntheticLambda3
            @Override // in.dragonbra.javasteam.util.compat.Consumer
            public final void accept(Object obj) {
                this.f$0.lambda$new$1((ConnectedCallback) obj);
            }
        }));
        arrayList.add(callbackManager.subscribe(LoggedOnCallback.class, new Consumer() { // from class: com.sourceandroid.SteamSession$$ExternalSyntheticLambda4
            @Override // in.dragonbra.javasteam.util.compat.Consumer
            public final void accept(Object obj) {
                this.f$0.lambda$new$2((LoggedOnCallback) obj);
            }
        }));
        arrayList.add(callbackManager.subscribe(DisconnectedCallback.class, new Consumer() { // from class: com.sourceandroid.SteamSession$$ExternalSyntheticLambda5
            @Override // in.dragonbra.javasteam.util.compat.Consumer
            public final void accept(Object obj) {
                this.f$0.lambda$new$3((DisconnectedCallback) obj);
            }
        }));
        arrayList.add(callbackManager.subscribe(LoggedOffCallback.class, new Consumer() { // from class: com.sourceandroid.SteamSession$$ExternalSyntheticLambda6
            @Override // in.dragonbra.javasteam.util.compat.Consumer
            public final void accept(Object obj) {
                this.f$0.lambda$new$4((LoggedOffCallback) obj);
            }
        }));
        Thread thread = new Thread(new Runnable() { // from class: com.sourceandroid.SteamSession$$ExternalSyntheticLambda7
            @Override // java.lang.Runnable
            public final void run() {
                this.f$0.lambda$new$5();
            }
        }, "Steam callbacks");
        this.pump = thread;
        thread.setDaemon(true);
        thread.start();
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$new$0(ISteamConfigurationBuilder iSteamConfigurationBuilder) {
        iSteamConfigurationBuilder.withHttpClient(this.http);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$new$1(ConnectedCallback connectedCallback) {
        this.connected.complete(null);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$new$2(LoggedOnCallback loggedOnCallback) {
        this.loggedOn.complete(loggedOnCallback.getResult());
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$new$3(DisconnectedCallback disconnectedCallback) {
        this.disconnected = true;
        IOException iOException = new IOException("Steam disconnected. Resume to reconnect.");
        this.connected.completeExceptionally(iOException);
        this.loggedOn.completeExceptionally(iOException);
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$new$4(LoggedOffCallback loggedOffCallback) {
        this.disconnected = true;
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$new$5() {
        while (!this.closed) {
            try {
                this.callbacks.runWaitCallbacks(500L);
            } catch (Exception unused) {
                if (this.closed || Thread.currentThread().isInterrupted()) {
                    return;
                }
            }
        }
    }

    AuthPollResult login(String str, String str2, String str3, boolean z, IAuthenticator iAuthenticator, Status status) throws Exception {
        status.show("Connecting to Steam…");
        this.client.connect();
        await(this.connected, 45);
        AuthPollResult authPollResult = null;
        if (str3 == null || str3.isEmpty()) {
            status.show("Signing in to Steam…");
            AuthSessionDetails authSessionDetails = new AuthSessionDetails();
            authSessionDetails.username = str;
            authSessionDetails.password = str2;
            authSessionDetails.persistentSession = z;
            authSessionDetails.deviceFriendlyName = "SourceAndroid device";
            authSessionDetails.authenticator = iAuthenticator;
            try {
                AuthPollResult authPollResultWaitForCodeOrApproval = waitForCodeOrApproval((CredentialsAuthSession) await(this.client.getAuthentication().beginAuthSessionViaCredentials(authSessionDetails), 60), iAuthenticator, status);
                authSessionDetails.password = null;
                String accountName = authPollResultWaitForCodeOrApproval.getAccountName();
                str3 = authPollResultWaitForCodeOrApproval.getRefreshToken();
                authPollResult = authPollResultWaitForCodeOrApproval;
                str = accountName;
            } catch (Throwable th) {
                authSessionDetails.password = null;
                throw th;
            }
        }
        LogOnDetails logOnDetails = new LogOnDetails();
        logOnDetails.setUsername(str);
        logOnDetails.setAccessToken(str3);
        logOnDetails.setShouldRememberPassword(z);
        logOnDetails.setLoginID(Integer.valueOf(new SecureRandom().nextInt(2147483646) + 1));
        ((SteamUser) this.client.getHandler(SteamUser.class)).logOn(logOnDetails);
        EResult eResult = (EResult) await(this.loggedOn, 60);
        if (eResult != EResult.OK) {
            throw new IOException("Steam sign-in failed: " + eResult + ". Sign out and try again.");
        }
        status.show("Connected to Steam");
        return authPollResult;
    }

    /* JADX WARN: Removed duplicated region for block: B:77:0x0099 A[EXC_TOP_SPLITTER, SYNTHETIC] */
    /* JADX WARN: Removed duplicated region for block: B:85:0x00e6 A[SYNTHETIC] */
    /* JADX WARN: Removed duplicated region for block: B:86:0x00da A[SYNTHETIC] */
    /* JADX WARN: Removed duplicated region for block: B:90:0x0068 A[SYNTHETIC] */
    /*
        Code decompiled incorrectly, please refer to instructions dump.
        To view partially-correct add '--show-bad-code' argument
    */
    private in.dragonbra.javasteam.steam.authentication.AuthPollResult waitForCodeOrApproval(in.dragonbra.javasteam.steam.authentication.CredentialsAuthSession r13, in.dragonbra.javasteam.steam.authentication.IAuthenticator r14, com.sourceandroid.SteamSession.Status r15) throws java.lang.Exception {
        /*
            Method dump skipped, instructions count: 250
            To view this dump add '--comments-level debug' option
        */
        throw new UnsupportedOperationException("Method not decompiled: com.sourceandroid.SteamSession.waitForCodeOrApproval(in.dragonbra.javasteam.steam.authentication.CredentialsAuthSession, in.dragonbra.javasteam.steam.authentication.IAuthenticator, com.sourceandroid.SteamSession$Status):in.dragonbra.javasteam.steam.authentication.AuthPollResult");
    }

    void anonymous() throws Exception {
        this.client.connect();
        await(this.connected, 45);
        ((SteamUser) this.client.getHandler(SteamUser.class)).logOnAnonymous();
        if (await(this.loggedOn, 45) != EResult.OK) {
            throw new IOException("Anonymous Steam connection failed");
        }
    }

    static <T> T await(CompletableFuture<T> completableFuture, int i) throws Exception {
        try {
            return completableFuture.get(i, TimeUnit.SECONDS);
        } catch (InterruptedException | TimeoutException e) {
            completableFuture.cancel(true);
            throw e;
        } catch (ExecutionException e2) {
            Throwable cause = e2.getCause();
            if (cause instanceof Exception) {
                throw ((Exception) cause);
            }
            throw new IOException("Steam operation failed", cause);
        }
    }

    KeyValue app(int i) throws Exception {
        if (this.appInfo.containsKey(Integer.valueOf(i))) {
            return this.appInfo.get(Integer.valueOf(i));
        }
        AsyncJobMultiple.ResultSet resultSet = (AsyncJobMultiple.ResultSet) await(this.apps.picsGetProductInfo(new PICSRequest(i, ((PICSTokensCallback) await(this.apps.picsGetAccessTokens(Integer.valueOf(i), (Integer) null).toFuture(), 45)).getAppTokens().getOrDefault(Integer.valueOf(i), 0L).longValue()), (PICSRequest) null, false).toFuture(), 45);
        if (!resultSet.getComplete() || resultSet.getFailed()) {
            throw new IOException("Steam app metadata was incomplete");
        }
        Iterator it = resultSet.getResults().iterator();
        while (it.hasNext()) {
            PICSProductInfo pICSProductInfo = ((PICSProductInfoCallback) it.next()).getApps().get(Integer.valueOf(i));
            if (pICSProductInfo != null && !pICSProductInfo.getIsMissingToken() && !pICSProductInfo.getKeyValues().getChildren().isEmpty()) {
                this.appInfo.put(Integer.valueOf(i), pICSProductInfo.getKeyValues());
                return pICSProductInfo.getKeyValues();
            }
        }
        throw new IOException("Steam did not return app " + i + ". Check account ownership.");
    }

    static final class Depot {
        final int app;
        final int depot;
        final byte[] key;
        final long manifest;

        Depot(int i, int i2, long j, byte[] bArr) {
            this.app = i;
            this.depot = i2;
            this.manifest = j;
            this.key = bArr;
        }
    }

    Depot depot(int i, int i2, long j) throws Exception {
        KeyValue keyValue = app(i).get("depots").get(Integer.toString(i2));
        HashSet hashSet = new HashSet();
        hashSet.add(Integer.valueOf(i));
        int i3 = i;
        while (j == 0 && SteamCatalog.value(keyValue.get("manifests").get(CacheControl.PUBLIC).get("gid")).isEmpty()) {
            String strValue = SteamCatalog.value(keyValue.get("depotfromapp"));
            if (strValue.isEmpty()) {
                return null;
            }
            i3 = Integer.parseInt(strValue);
            if (!hashSet.add(Integer.valueOf(i3)) || hashSet.size() > 8) {
                throw new IOException("Cyclic shared Steam depot metadata");
            }
            keyValue = app(i3).get("depots").get(Integer.toString(i2));
        }
        if (j == 0) {
            j = Long.parseUnsignedLong(SteamCatalog.value(keyValue.get("manifests").get(CacheControl.PUBLIC).get("gid")));
        }
        long j2 = j;
        DepotKeyCallback depotKeyCallback = (DepotKeyCallback) await(this.apps.getDepotDecryptionKey(i2, i).toFuture(), 45);
        if (depotKeyCallback.getResult() != EResult.OK || depotKeyCallback.getDepotKey().length != 32) {
            throw new IOException("Steam denied depot " + i2 + " (" + depotKeyCallback.getResult() + "). This account needs access to the game.");
        }
        return new Depot(i3, i2, j2, depotKeyCallback.getDepotKey());
    }

    synchronized List<Server> servers(int i) throws Exception {
        if (this.servers == null) {
            ServiceMethodResponse serviceMethodResponse = (ServiceMethodResponse) await(this.directory.getServersForSteamPipe(SteammessagesContentsystemSteamclient.CContentServerDirectory_GetServersForSteamPipe_Request.newBuilder().setCellId(this.client.getCellID() == null ? 0 : this.client.getCellID().intValue()).setMaxServers(32).build()).toFuture(), 45);
            if (serviceMethodResponse.getResult() != EResult.OK) {
                throw new IOException("Steam CDN discovery failed: " + serviceMethodResponse.getResult());
            }
            this.servers = new ArrayList();
            for (SteammessagesContentsystemSteamclient.CContentServerDirectory_ServerInfo cContentServerDirectory_ServerInfo : ((SteammessagesContentsystemSteamclient.CContentServerDirectory_GetServersForSteamPipe_Response.Builder) serviceMethodResponse.getBody()).getServersList()) {
                if (!cContentServerDirectory_ServerInfo.getUseAsProxy() && !cContentServerDirectory_ServerInfo.getSteamChinaOnly() && (cContentServerDirectory_ServerInfo.getType().equals("CDN") || cContentServerDirectory_ServerInfo.getType().equals("SteamCache"))) {
                    if (cContentServerDirectory_ServerInfo.getHttpsSupport().equals("mandatory") || cContentServerDirectory_ServerInfo.getHttpsSupport().equals("optional")) {
                        String host = cContentServerDirectory_ServerInfo.getVhost().isEmpty() ? cContentServerDirectory_ServerInfo.getHost() : cContentServerDirectory_ServerInfo.getVhost();
                        if (!host.isEmpty()) {
                            this.servers.add(Server.fromHostAndPort(host, 443));
                        }
                    }
                }
            }
            if (this.servers.isEmpty()) {
                throw new IOException("Steam returned no HTTPS content servers");
            }
        }
        return this.servers;
    }

    /* JADX WARN: Removed duplicated region for block: B:32:0x009b  */
    /*
        Code decompiled incorrectly, please refer to instructions dump.
        To view partially-correct add '--show-bad-code' argument
    */
    private <T> T fromCdn(com.sourceandroid.SteamSession.Depot r11, com.sourceandroid.SteamSession.CdnRequest<T> r12, java.lang.String r13) throws java.lang.Exception {
        /*
            r10 = this;
            int r0 = r11.app
            java.util.List r0 = r10.servers(r0)
            r1 = 0
            r2 = 0
            r3 = r2
            r4 = r3
        La:
            r5 = 6
            if (r3 >= r5) goto Lb4
            r10.check()
            int r5 = r0.size()
            int r5 = r4 % r5
            java.lang.Object r5 = r0.get(r5)
            in.dragonbra.javasteam.steam.cdn.Server r5 = (in.dragonbra.javasteam.steam.cdn.Server) r5
            java.lang.StringBuilder r6 = new java.lang.StringBuilder
            r6.<init>()
            int r7 = r11.app
            java.lang.StringBuilder r6 = r6.append(r7)
            java.lang.String r7 = ":"
            java.lang.StringBuilder r6 = r6.append(r7)
            int r8 = r11.depot
            java.lang.StringBuilder r6 = r6.append(r8)
            java.lang.StringBuilder r6 = r6.append(r7)
            java.lang.String r7 = r5.getHost()
            java.lang.StringBuilder r6 = r6.append(r7)
            java.lang.String r6 = r6.toString()
            java.util.Map<java.lang.String, java.lang.String> r7 = r10.authTokens
            boolean r7 = r7.containsKey(r6)
            java.util.Map<java.lang.String, java.lang.String> r8 = r10.authTokens     // Catch: java.lang.Exception -> L56 java.lang.InterruptedException -> Lb2
            java.lang.Object r8 = r8.get(r6)     // Catch: java.lang.Exception -> L56 java.lang.InterruptedException -> Lb2
            java.lang.String r8 = (java.lang.String) r8     // Catch: java.lang.Exception -> L56 java.lang.InterruptedException -> Lb2
            java.lang.Object r10 = r12.run(r5, r8)     // Catch: java.lang.Exception -> L56 java.lang.InterruptedException -> Lb2
            return r10
        L56:
            r8 = move-exception
            java.util.concurrent.atomic.AtomicInteger r9 = r10.cdnRetries
            r9.incrementAndGet()
            if (r1 != 0) goto L60
            r1 = r8
            goto L65
        L60:
            if (r8 == r1) goto L65
            r1.addSuppressed(r8)
        L65:
            boolean r9 = r8 instanceof in.dragonbra.javasteam.util.SteamKitWebRequestException
            if (r9 == 0) goto L70
            in.dragonbra.javasteam.util.SteamKitWebRequestException r8 = (in.dragonbra.javasteam.util.SteamKitWebRequestException) r8
            int r8 = r8.getStatusCode()
            goto L71
        L70:
            r8 = r2
        L71:
            r9 = 403(0x193, float:5.65E-43)
            if (r8 != r9) goto L95
            if (r7 != 0) goto L95
            java.util.Set<java.lang.String> r7 = r10.deniedTokens
            boolean r7 = r7.contains(r6)
            if (r7 != 0) goto L95
            java.util.Map<java.lang.String, java.lang.String> r7 = r10.authTokens     // Catch: java.lang.Exception -> L89 java.lang.InterruptedException -> L93
            java.lang.String r5 = r10.token(r11, r5)     // Catch: java.lang.Exception -> L89 java.lang.InterruptedException -> L93
            r7.put(r6, r5)     // Catch: java.lang.Exception -> L89 java.lang.InterruptedException -> L93
            goto Lae
        L89:
            r5 = move-exception
            java.util.Set<java.lang.String> r7 = r10.deniedTokens
            r7.add(r6)
            r1.addSuppressed(r5)
            goto L95
        L93:
            r10 = move-exception
            throw r10
        L95:
            r5 = 401(0x191, float:5.62E-43)
            if (r8 == r5) goto L9b
            if (r8 != r9) goto La0
        L9b:
            java.util.Map<java.lang.String, java.lang.String> r5 = r10.authTokens
            r5.remove(r6)
        La0:
            int r4 = r4 + 1
            r5 = 250(0xfa, double:1.235E-321)
            long r5 = r5 << r3
            r7 = 4000(0xfa0, double:1.9763E-320)
            long r5 = java.lang.Math.min(r7, r5)
            java.lang.Thread.sleep(r5)
        Lae:
            int r3 = r3 + 1
            goto La
        Lb2:
            r10 = move-exception
            throw r10
        Lb4:
            java.io.IOException r10 = new java.io.IOException
            r10.<init>(r13, r1)
            throw r10
        */
        throw new UnsupportedOperationException("Method not decompiled: com.sourceandroid.SteamSession.fromCdn(com.sourceandroid.SteamSession$Depot, com.sourceandroid.SteamSession$CdnRequest, java.lang.String):java.lang.Object");
    }

    private String token(Depot depot, Server server) throws Exception {
        ServiceMethodResponse serviceMethodResponse = (ServiceMethodResponse) await(this.directory.getCDNAuthToken(SteammessagesContentsystemSteamclient.CContentServerDirectory_GetCDNAuthToken_Request.newBuilder().setAppId(depot.app).setDepotId(depot.depot).setHostName(server.getHost()).build()).toFuture(), 30);
        if (serviceMethodResponse.getResult() != EResult.OK) {
            throw new IOException("Steam CDN authorization failed: " + serviceMethodResponse.getResult());
        }
        return ((SteammessagesContentsystemSteamclient.CContentServerDirectory_GetCDNAuthToken_Response.Builder) serviceMethodResponse.getBody()).getToken();
    }

    DepotManifest manifest(final Depot depot) throws Exception {
        ServiceMethodResponse serviceMethodResponse = (ServiceMethodResponse) await(this.directory.getManifestRequestCode(SteammessagesContentsystemSteamclient.CContentServerDirectory_GetManifestRequestCode_Request.newBuilder().setAppId(depot.app).setDepotId(depot.depot).setManifestId(depot.manifest).build()).toFuture(), 45);
        final long manifestRequestCode = ((SteammessagesContentsystemSteamclient.CContentServerDirectory_GetManifestRequestCode_Response.Builder) serviceMethodResponse.getBody()).getManifestRequestCode();
        if (serviceMethodResponse.getResult() != EResult.OK || manifestRequestCode == 0) {
            throw new IOException("Steam denied this content manifest. Check game ownership and try again.");
        }
        return (DepotManifest) fromCdn(depot, new CdnRequest() { // from class: com.sourceandroid.SteamSession$$ExternalSyntheticLambda1
            @Override // com.sourceandroid.SteamSession.CdnRequest
            public final Object run(Server server, String str) {
                return this.f$0.lambda$manifest$6(depot, manifestRequestCode, server, str);
            }
        }, "Could not download the Steam manifest. Check the connection and retry.");
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ DepotManifest lambda$manifest$6(Depot depot, long j, Server server, String str) throws Exception {
        DepotManifest depotManifest = (DepotManifest) await(this.cdn.downloadManifestFuture(depot.depot, depot.manifest, j, server, depot.key, null, str), 80);
        if (!depotManifest.getFilenamesEncrypted() && depotManifest.getDepotID() == depot.depot && depotManifest.getManifestGID() == depot.manifest) {
            return depotManifest;
        }
        throw new IOException("Steam returned the wrong manifest or could not decrypt filenames");
    }

    byte[] chunk(final Depot depot, final ChunkData chunkData) throws Exception {
        return (byte[]) fromCdn(depot, new CdnRequest() { // from class: com.sourceandroid.SteamSession$$ExternalSyntheticLambda0
            @Override // com.sourceandroid.SteamSession.CdnRequest
            public final Object run(Server server, String str) {
                return this.f$0.lambda$chunk$7(chunkData, depot, server, str);
            }
        }, "Steam content servers could not supply a verified chunk. Resume to retry.");
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ byte[] lambda$chunk$7(ChunkData chunkData, Depot depot, Server server, String str) throws Exception {
        byte[] bArr = new byte[Math.max(chunkData.getCompressedLength(), chunkData.getUncompressedLength())];
        int iIntValue = ((Integer) await(this.cdn.downloadDepotChunkFuture(depot.depot, chunkData, server, bArr, depot.key, null, str), 80)).intValue();
        if (iIntValue != chunkData.getUncompressedLength()) {
            throw new IOException("Steam chunk length mismatch");
        }
        return Arrays.copyOf(bArr, iIntValue);
    }

    SteammessagesPublishedfileSteamclient.PublishedFileDetails workshop(int i, long j) throws Exception {
        ServiceMethodResponse serviceMethodResponse = (ServiceMethodResponse) await(this.published.getDetails(SteammessagesPublishedfileSteamclient.CPublishedFile_GetDetails_Request.newBuilder().setAppid(i).addPublishedfileids(j).setIncludechildren(true).build()).toFuture(), 45);
        return workshopDetails(j, serviceMethodResponse.getResult(), ((SteammessagesPublishedfileSteamclient.CPublishedFile_GetDetails_Response.Builder) serviceMethodResponse.getBody()).getPublishedfiledetailsList());
    }

    static SteammessagesPublishedfileSteamclient.PublishedFileDetails workshopDetails(long j, EResult eResult, List<SteammessagesPublishedfileSteamclient.PublishedFileDetails> list) throws IOException {
        String str = "Workshop item " + Long.toUnsignedString(j);
        if (eResult != EResult.OK) {
            throw new IOException(str + " lookup failed (Steam result " + eResult.code() + ": " + eResult + "). Resume to retry.");
        }
        if (list.size() != 1) {
            throw new IOException("Steam returned incomplete details for " + str);
        }
        SteammessagesPublishedfileSteamclient.PublishedFileDetails publishedFileDetails = list.get(0);
        if (publishedFileDetails.getResult() == EResult.FileNotFound.code()) {
            throw new IOException(str + " was not found (Steam result 9: FileNotFound). Check the Workshop link and that the item is visible to this Steam account. Owning the game alone does not guarantee access to an item.");
        }
        if (publishedFileDetails.getResult() != EResult.OK.code()) {
            throw new IOException(str + " lookup failed (Steam result " + publishedFileDetails.getResult() + "). Check the item's availability for this Steam account.");
        }
        if (publishedFileDetails.getPublishedfileid() == j) {
            return publishedFileDetails;
        }
        throw new IOException("Steam returned details for a different Workshop item; expected " + Long.toUnsignedString(j));
    }

    void check() throws Exception {
        if (Thread.currentThread().isInterrupted() || this.closed) {
            throw new InterruptedException();
        }
        if (this.disconnected) {
            throw new IOException("Steam disconnected. Resume to reconnect.");
        }
    }

    @Override // java.lang.AutoCloseable
    public void close() throws IOException {
        this.closed = true;
        this.client.disconnect();
        this.pump.interrupt();
        Iterator<Closeable> it = this.subscriptions.iterator();
        while (it.hasNext()) {
            try {
                it.next().close();
            } catch (IOException unused) {
            }
        }
        this.http.dispatcher().cancelAll();
        this.cdn.close();
    }
}
