package com.sourceandroid;

import java.util.Arrays;
import java.util.List;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes.dex */
final class LaunchArguments {
    LaunchArguments() {
    }

    /* JADX WARN: Removed duplicated region for block: B:19:0x0038  */
    /*
        Code decompiled incorrectly, please refer to instructions dump.
        To view partially-correct add '--show-bad-code' argument
    */
    static java.util.List<java.lang.String> parse(java.lang.String r10) {
        /*
            java.util.ArrayList r0 = new java.util.ArrayList
            r0.<init>()
            java.lang.StringBuilder r1 = new java.lang.StringBuilder
            r1.<init>()
            r2 = 0
            r3 = r2
            r4 = r3
            r5 = r4
        Le:
            int r6 = r10.length()
            r7 = 34
            if (r3 >= r6) goto L5d
            char r6 = r10.charAt(r3)
            if (r6 == 0) goto L55
            boolean r8 = java.lang.Character.isISOControl(r6)
            if (r8 == 0) goto L28
            boolean r8 = java.lang.Character.isWhitespace(r6)
            if (r8 == 0) goto L55
        L28:
            r8 = 39
            r9 = 1
            if (r6 == r8) goto L2f
            if (r6 != r7) goto L38
        L2f:
            if (r4 != 0) goto L34
            r4 = r6
        L32:
            r5 = r9
            goto L52
        L34:
            if (r4 != r6) goto L38
            r4 = r2
            goto L52
        L38:
            if (r4 != 0) goto L4e
            boolean r7 = java.lang.Character.isWhitespace(r6)
            if (r7 == 0) goto L4e
            if (r5 == 0) goto L52
            java.lang.String r5 = r1.toString()
            r0.add(r5)
            r1.setLength(r2)
            r5 = r2
            goto L52
        L4e:
            r1.append(r6)
            goto L32
        L52:
            int r3 = r3 + 1
            goto Le
        L55:
            java.lang.IllegalArgumentException r10 = new java.lang.IllegalArgumentException
            java.lang.String r0 = "Remove control characters from the launch arguments."
            r10.<init>(r0)
            throw r10
        L5d:
            if (r4 != 0) goto La6
            if (r5 == 0) goto L68
            java.lang.String r10 = r1.toString()
            r0.add(r10)
        L68:
            java.util.Iterator r10 = r0.iterator()
        L6c:
            boolean r1 = r10.hasNext()
            if (r1 == 0) goto L91
            java.lang.Object r1 = r10.next()
            java.lang.String r1 = (java.lang.String) r1
            int r3 = r1.indexOf(r7)
            if (r3 >= 0) goto L89
            java.nio.charset.Charset r3 = java.nio.charset.StandardCharsets.UTF_8
            byte[] r1 = r1.getBytes(r3)
            int r1 = r1.length
            int r1 = r1 + 3
            int r2 = r2 + r1
            goto L6c
        L89:
            java.lang.IllegalArgumentException r10 = new java.lang.IllegalArgumentException
            java.lang.String r0 = "Double quotes can group words, but cannot appear inside an argument."
            r10.<init>(r0)
            throw r10
        L91:
            r10 = 1200(0x4b0, float:1.682E-42)
            if (r2 > r10) goto L9e
            int r10 = r0.size()
            r1 = 96
            if (r10 > r1) goto L9e
            return r0
        L9e:
            java.lang.IllegalArgumentException r10 = new java.lang.IllegalArgumentException
            java.lang.String r0 = "Use fewer launch arguments (up to 1,200 bytes / 96 words)."
            r10.<init>(r0)
            throw r10
        La6:
            java.lang.IllegalArgumentException r10 = new java.lang.IllegalArgumentException
            java.lang.String r0 = "Close the quotation mark before saving."
            r10.<init>(r0)
            throw r10
        */
        throw new UnsupportedOperationException("Method not decompiled: com.sourceandroid.LaunchArguments.parse(java.lang.String):java.util.List");
    }

    /* JADX WARN: Can't fix incorrect switch cases order, some code will duplicate */
    /* JADX WARN: Failed to restore switch over string. Please report as a decompilation issue */
    /* JADX WARN: Removed duplicated region for block: B:30:0x005a  */
    /*
        Code decompiled incorrectly, please refer to instructions dump.
        To view partially-correct add '--show-bad-code' argument
    */
    /*
     * fs5: fs1 behavior restored. The fs2 'menu-boot' experiment removed the
     * '+map' default for non-host actions, expecting an in-engine main menu;
     * this engine family ships no sourcevr.so and has NO in-engine menu
     * (sibling log: 'Can't find module - sourcevr.so'), so a bare boot just
     * rendered black. Play continues to load the latest save (remapped to
     * +load in LauncherActivity); 'new' boots chapter 1; host injects
     * mp_coop_start. See docs/build/FS5_CHANGES.md.
     */
    static java.lang.String defaultMap(com.sourceandroid.GameContentProfile r5, java.lang.String r6) {
        /*
            java.lang.String r0 = "host"
            boolean r6 = r0.equals(r6)
            if (r6 == 0) goto Lb
            java.lang.String r5 = "mp_coop_start"
            return r5
        Lb:
            java.lang.String r6 = "sp_a1_intro1"
            if (r5 != 0) goto L10
            return r6
        L10:
            java.lang.String r5 = r5.id
            int r0 = r5.hashCode()
            r1 = 4
            r2 = 3
            r3 = 2
            r4 = 1
            switch(r0) {
                case -982480788: goto L50;
                case -392133306: goto L46;
                case 100582: goto L3c;
                case 100583: goto L32;
                case 103342: goto L28;
                case 646387186: goto L1e;
                default: goto L1d;
            }
        L1d:
            goto L5a
        L1e:
            java.lang.String r0 = "lostcoast"
            boolean r5 = r5.equals(r0)
            if (r5 == 0) goto L5a
            r5 = r2
            goto L5b
        L28:
            java.lang.String r0 = "hl2"
            boolean r5 = r5.equals(r0)
            if (r5 == 0) goto L5a
            r5 = 0
            goto L5b
        L32:
            java.lang.String r0 = "ep2"
            boolean r5 = r5.equals(r0)
            if (r5 == 0) goto L5a
            r5 = r3
            goto L5b
        L3c:
            java.lang.String r0 = "ep1"
            boolean r5 = r5.equals(r0)
            if (r5 == 0) goto L5a
            r5 = r4
            goto L5b
        L46:
            java.lang.String r0 = "portal2"
            boolean r5 = r5.equals(r0)
            if (r5 == 0) goto L5a
            r5 = 5
            goto L5b
        L50:
            java.lang.String r0 = "portal"
            boolean r5 = r5.equals(r0)
            if (r5 == 0) goto L5a
            r5 = r1
            goto L5b
        L5a:
            r5 = -1
        L5b:
            if (r5 == 0) goto L72
            if (r5 == r4) goto L6f
            if (r5 == r3) goto L6c
            if (r5 == r2) goto L69
            if (r5 == r1) goto L66
            return r6
        L66:
            java.lang.String r5 = "testchmb_a_00"
            return r5
        L69:
            java.lang.String r5 = "d2_lostcoast"
            return r5
        L6c:
            java.lang.String r5 = "ep2_outland_01"
            return r5
        L6f:
            java.lang.String r5 = "ep1_citadel_00"
            return r5
        L72:
            java.lang.String r5 = "d1_trainstation_01"
            return r5
        */
        throw new UnsupportedOperationException("Method not decompiled: com.sourceandroid.LaunchArguments.defaultMap(com.sourceandroid.GameContentProfile, java.lang.String):java.lang.String");
    }

    static String[] build(GameContentProfile gameContentProfile, int i, int i2, String str, String str2, String str3) {
        return build(gameContentProfile, i, i2, str, str2, str3, false);
    }

    /* JADX WARN: Code restructure failed: missing block: B:38:0x00bf, code lost:
    
        throw new java.lang.IllegalArgumentException("This build supports -game portal2 only.");
     */
    /*
        Code decompiled incorrectly, please refer to instructions dump.
        To view partially-correct add '--show-bad-code' argument
    */
    static java.lang.String[] build(com.sourceandroid.GameContentProfile r16, int r17, int r18, java.lang.String r19, java.lang.String r20, java.lang.String r21, boolean r22) {
        /*
            Method dump skipped, instructions count: 537
            To view this dump add '--comments-level debug' option
        */
        throw new UnsupportedOperationException("Method not decompiled: com.sourceandroid.LaunchArguments.build(com.sourceandroid.GameContentProfile, int, int, java.lang.String, java.lang.String, java.lang.String, boolean):java.lang.String[]");
    }

    static String[] build(int i, int i2, String str, String str2, String str3) {
        return build(GameContentProfile.PORTAL2, i, i2, str, str2, str3);
    }

    private static void defaults(List<String> list, List<String> list2, String... strArr) {
        if (list2.contains(strArr[0])) {
            return;
        }
        list.addAll(Arrays.asList(strArr));
    }
}
