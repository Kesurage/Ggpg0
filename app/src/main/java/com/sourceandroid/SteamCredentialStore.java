package com.sourceandroid;

import android.content.Context;
import android.security.keystore.KeyGenParameterSpec;
import android.util.Base64;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import org.json.JSONObject;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
final class SteamCredentialStore {
    private static final String ALIAS = "sourceandroid_steam_session_v1";
    private final Context context;

    SteamCredentialStore(Context context) {
        this.context = context;
    }

    String username() {
        return this.context.getSharedPreferences(ALIAS, 0).getString("account", "");
    }

    String token(String str) throws Exception {
        String string;
        if (!str.equals(username()) || (string = this.context.getSharedPreferences(ALIAS, 0).getString("sealed", null)) == null) {
            return null;
        }
        try {
            JSONObject jSONObject = new JSONObject(string);
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(2, key(), new GCMParameterSpec(128, Base64.decode(jSONObject.getString("iv"), 2)));
            cipher.updateAAD(str.getBytes(StandardCharsets.UTF_8));
            return new String(cipher.doFinal(Base64.decode(jSONObject.getString("token"), 2)), StandardCharsets.UTF_8);
        } catch (Exception unused) {
            clear();
            throw new IOException("Saved Steam session expired or became unreadable. Enter your password again.");
        }
    }

    void save(String str, String str2) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(1, key());
        cipher.updateAAD(str.getBytes(StandardCharsets.UTF_8));
        if (!this.context.getSharedPreferences(ALIAS, 0).edit().putString("account", str).putString("sealed", new JSONObject().put("iv", Base64.encodeToString(cipher.getIV(), 2)).put("token", Base64.encodeToString(cipher.doFinal(str2.getBytes(StandardCharsets.UTF_8)), 2)).toString()).commit()) {
            throw new IOException("Could not save Steam session");
        }
    }

    void clear() {
        this.context.getSharedPreferences(ALIAS, 0).edit().clear().commit();
    }

    private SecretKey key() throws Exception {
        KeyStore keyStore = KeyStore.getInstance("AndroidKeyStore");
        keyStore.load(null);
        if (!keyStore.containsAlias(ALIAS)) {
            KeyGenerator keyGenerator = KeyGenerator.getInstance("AES", "AndroidKeyStore");
            keyGenerator.init(new KeyGenParameterSpec.Builder(ALIAS, 3).setBlockModes("GCM").setEncryptionPaddings("NoPadding").build());
            keyGenerator.generateKey();
        }
        return (SecretKey) keyStore.getKey(ALIAS, null);
    }
}
