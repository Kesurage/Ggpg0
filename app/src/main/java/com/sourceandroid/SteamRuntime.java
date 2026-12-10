package com.sourceandroid;

import android.content.Context;
import java.security.Security;
import okhttp3.OkHttp;
import org.bouncycastle.jce.provider.BouncyCastleProvider;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
final class SteamRuntime {
    private static boolean prepared;

    private SteamRuntime() {
    }

    static synchronized void prepare(Context context) {
        if (prepared) {
            return;
        }
        crypto();
        OkHttp.INSTANCE.initialize(context.getApplicationContext());
        prepared = true;
    }

    static void crypto() {
        if (Security.getProvider(BouncyCastleProvider.PROVIDER_NAME) instanceof BouncyCastleProvider) {
            return;
        }
        Security.removeProvider(BouncyCastleProvider.PROVIDER_NAME);
        Security.addProvider(new BouncyCastleProvider());
    }
}
