package org.libsdl.app;

import android.media.AudioRecord;
import android.media.AudioTrack;
import android.os.Build;
import android.os.Process;
import android.util.Log;

/* loaded from: /home/z/my-project/work/extracted/Portal_2_Android_v0.1.9_src/classes3.dex */
public class SDLAudioManager {
    protected static final String TAG = "SDLAudio";
    protected static AudioRecord mAudioRecord;
    protected static AudioTrack mAudioTrack;

    public static native int nativeSetupJNI();

    public static void initialize() {
        mAudioTrack = null;
        mAudioRecord = null;
    }

    protected static String getAudioFormatString(int i) {
        if (i == 2) {
            return "16-bit";
        }
        if (i == 3) {
            return "8-bit";
        }
        if (i == 4) {
            return "float";
        }
        return Integer.toString(i);
    }

    protected static int[] open(boolean z, int i, int i2, int i3, int i4) throws IllegalStateException {
        int i5;
        int i6;
        int minBufferSize;
        int[] iArr;
        String str;
        char c;
        char c2;
        int i7 = i3;
        Log.v(TAG, "Opening " + (z ? "capture" : "playback") + ", requested " + i4 + " frames of " + i7 + " channel " + getAudioFormatString(i2) + " audio at " + i + " Hz");
        int i8 = i2;
        if (i8 == 4) {
            if (Build.VERSION.SDK_INT < (z ? 23 : 21)) {
                i8 = 2;
            }
        }
        if (i8 == 2) {
            i5 = 2;
        } else if (i8 == 3) {
            i5 = 1;
        } else if (i8 != 4) {
            Log.v(TAG, "Requested format " + i8 + ", getting ENCODING_PCM_16BIT");
            i5 = 2;
            i8 = 2;
        } else {
            i5 = 4;
        }
        if (!z) {
            switch (i7) {
                case 1:
                    i6 = 4;
                    break;
                case 2:
                    i6 = 12;
                    break;
                case 3:
                    i6 = 28;
                    break;
                case 4:
                    i6 = 204;
                    break;
                case 5:
                    i6 = 220;
                    break;
                case 6:
                    i6 = 252;
                    break;
                case 7:
                    i6 = 1276;
                    break;
                case 8:
                    i6 = 6396;
                    break;
                default:
                    Log.v(TAG, "Requested " + i7 + " channels, getting stereo");
                    i6 = 12;
                    i7 = 2;
                    break;
            }
        } else if (i7 != 1) {
            if (i7 != 2) {
                Log.v(TAG, "Requested " + i7 + " channels, getting stereo");
                i6 = 12;
                i7 = 2;
            }
            i6 = 12;
        } else {
            i6 = 16;
        }
        int i9 = i5 * i7;
        if (z) {
            minBufferSize = AudioRecord.getMinBufferSize(i, i6, i8);
        } else {
            minBufferSize = AudioTrack.getMinBufferSize(i, i6, i8);
        }
        int iMax = Math.max(i4, ((minBufferSize + i9) - 1) / i9);
        int[] iArr2 = new int[4];
        if (z) {
            if (SDLActivity.getContext().checkSelfPermission("android.permission.RECORD_AUDIO") != 0) {
                return null;
            }
            if (mAudioRecord == null) {
                iArr = iArr2;
                str = "capture";
                c = 1;
                AudioRecord audioRecord = new AudioRecord(0, i, i6, i8, iMax * i9);
                mAudioRecord = audioRecord;
                if (audioRecord.getState() != 1) {
                    Log.e(TAG, "Failed during initialization of AudioRecord");
                    mAudioRecord.release();
                    mAudioRecord = null;
                    return null;
                }
                mAudioRecord.startRecording();
            } else {
                iArr = iArr2;
                str = "capture";
                c = 1;
            }
            iArr[0] = mAudioRecord.getSampleRate();
            iArr[c] = mAudioRecord.getAudioFormat();
            iArr[2] = mAudioRecord.getChannelCount();
            c2 = 3;
        } else {
            iArr = iArr2;
            str = "capture";
            c = 1;
            if (mAudioTrack == null) {
                c2 = 3;
                AudioTrack audioTrack = new AudioTrack(3, i, i6, i8, iMax * i9, 1);
                mAudioTrack = audioTrack;
                if (audioTrack.getState() != 1) {
                    Log.e(TAG, "Failed during initialization of Audio Track");
                    mAudioTrack.release();
                    mAudioTrack = null;
                    return null;
                }
                mAudioTrack.play();
            } else {
                c2 = 3;
            }
            iArr[0] = mAudioTrack.getSampleRate();
            iArr[1] = mAudioTrack.getAudioFormat();
            iArr[2] = mAudioTrack.getChannelCount();
        }
        iArr[c2] = iMax;
        Log.v(TAG, "Opening " + (z ? str : "playback") + ", got " + iArr[c2] + " frames of " + iArr[2] + " channel " + getAudioFormatString(iArr[c]) + " audio at " + iArr[0] + " Hz");
        return iArr;
    }

    public static int[] audioOpen(int i, int i2, int i3, int i4) {
        return open(false, i, i2, i3, i4);
    }

    public static void audioWriteFloatBuffer(float[] fArr) throws InterruptedException {
        if (mAudioTrack == null) {
            Log.e(TAG, "Attempted to make audio call with uninitialized audio!");
            return;
        }
        int i = 0;
        while (i < fArr.length) {
            int iWrite = mAudioTrack.write(fArr, i, fArr.length - i, 0);
            if (iWrite > 0) {
                i += iWrite;
            } else if (iWrite == 0) {
                try {
                    Thread.sleep(1L);
                } catch (InterruptedException unused) {
                }
            } else {
                Log.w(TAG, "SDL audio: error return from write(float)");
                return;
            }
        }
    }

    public static void audioWriteShortBuffer(short[] sArr) throws InterruptedException {
        if (mAudioTrack == null) {
            Log.e(TAG, "Attempted to make audio call with uninitialized audio!");
            return;
        }
        int i = 0;
        while (i < sArr.length) {
            int iWrite = mAudioTrack.write(sArr, i, sArr.length - i);
            if (iWrite > 0) {
                i += iWrite;
            } else if (iWrite == 0) {
                try {
                    Thread.sleep(1L);
                } catch (InterruptedException unused) {
                }
            } else {
                Log.w(TAG, "SDL audio: error return from write(short)");
                return;
            }
        }
    }

    public static void audioWriteByteBuffer(byte[] bArr) throws InterruptedException {
        if (mAudioTrack == null) {
            Log.e(TAG, "Attempted to make audio call with uninitialized audio!");
            return;
        }
        int i = 0;
        while (i < bArr.length) {
            int iWrite = mAudioTrack.write(bArr, i, bArr.length - i);
            if (iWrite > 0) {
                i += iWrite;
            } else if (iWrite == 0) {
                try {
                    Thread.sleep(1L);
                } catch (InterruptedException unused) {
                }
            } else {
                Log.w(TAG, "SDL audio: error return from write(byte)");
                return;
            }
        }
    }

    public static int[] captureOpen(int i, int i2, int i3, int i4) {
        return open(true, i, i2, i3, i4);
    }

    public static int captureReadFloatBuffer(float[] fArr, boolean z) {
        return mAudioRecord.read(fArr, 0, fArr.length, !z ? 1 : 0);
    }

    public static int captureReadShortBuffer(short[] sArr, boolean z) {
        return mAudioRecord.read(sArr, 0, sArr.length, !z ? 1 : 0);
    }

    public static int captureReadByteBuffer(byte[] bArr, boolean z) {
        return mAudioRecord.read(bArr, 0, bArr.length, !z ? 1 : 0);
    }

    public static void audioClose() throws IllegalStateException {
        AudioTrack audioTrack = mAudioTrack;
        if (audioTrack != null) {
            audioTrack.stop();
            mAudioTrack.release();
            mAudioTrack = null;
        }
    }

    public static void captureClose() throws IllegalStateException {
        AudioRecord audioRecord = mAudioRecord;
        if (audioRecord != null) {
            audioRecord.stop();
            mAudioRecord.release();
            mAudioRecord = null;
        }
    }

    public static void audioSetThreadPriority(boolean z, int i) throws SecurityException, IllegalArgumentException {
        try {
            if (z) {
                Thread.currentThread().setName("SDLAudioC" + i);
            } else {
                Thread.currentThread().setName("SDLAudioP" + i);
            }
            Process.setThreadPriority(-16);
        } catch (Exception e) {
            Log.v(TAG, "modify thread properties failed " + e.toString());
        }
    }
}
