#!/bin/bash
# Build the only external codec used by the Portal 2 Android target.
#
# The input is an official, hash-pinned FFmpeg release.  The configuration is
# deliberately decoder-only and LGPL-only: no GPL, version-3-only, or nonfree
# component is enabled.  Output is published atomically only after architecture,
# dependency, component, SONAME, and 16 KiB PT_LOAD checks pass.
set -euo pipefail

QUEST=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ -x "$QUEST/../waf" ]; then
    ENGINE=$(CDPATH= cd -- "$QUEST/.." && pwd)
else
    ENGINE=$(CDPATH= cd -- "$QUEST/../source-engine" && pwd)
fi

FFMPEG_VERSION=7.1.5
FFMPEG_ARCHIVE=ffmpeg-$FFMPEG_VERSION.tar.xz
FFMPEG_URL=https://ffmpeg.org/releases/$FFMPEG_ARCHIVE
FFMPEG_SHA256=de668509caf9e35e3cd162473441fdb29538c6d96ed080292b3cf9e6fc5d558f
ANDROID_API=29
OUTPUT_PARENT=$ENGINE/build/portal2_ffmpeg
SOURCE_CACHE=$OUTPUT_PARENT/sources
SOURCE_ARCHIVE=$SOURCE_CACHE/$FFMPEG_ARCHIVE
FINAL_PREFIX=$OUTPUT_PARENT/arm64-v8a

NDK=${ANDROID_NDK_HOME:-${ANDROID_SDK_ROOT:-$HOME/Library/Android/sdk}/ndk/27.2.12479018}
TOOLCHAIN=${ANDROID_NDK_PREBUILT:-$(find "$NDK/toolchains/llvm/prebuilt" \
    -mindepth 1 -maxdepth 1 -type d | head -1)}
BIN=$TOOLCHAIN/bin
SYSROOT=$TOOLCHAIN/sysroot
CC=$BIN/aarch64-linux-android${ANDROID_API}-clang
CXX=$BIN/aarch64-linux-android${ANDROID_API}-clang++
AR=$BIN/llvm-ar
RANLIB=$BIN/llvm-ranlib
NM=$BIN/llvm-nm
STRIP=$BIN/llvm-strip
READELF=$BIN/llvm-readelf

for TOOL in "$CC" "$CXX" "$AR" "$RANLIB" "$NM" "$STRIP" "$READELF"; do
    [ -x "$TOOL" ] || {
        echo "build_portal2_ffmpeg: required NDK tool is missing: $TOOL" >&2
        exit 1
    }
done

sha256_file() {
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" | awk '{print $1}'
    else
        shasum -a 256 "$1" | awk '{print $1}'
    fi
}

mkdir -p "$SOURCE_CACHE"
if [ -f "$SOURCE_ARCHIVE" ]; then
    GOT_SHA=$(sha256_file "$SOURCE_ARCHIVE")
    if [ "$GOT_SHA" != "$FFMPEG_SHA256" ]; then
        echo "build_portal2_ffmpeg: cached source hash mismatch: $SOURCE_ARCHIVE" >&2
        echo "  expected: $FFMPEG_SHA256" >&2
        echo "  actual  : $GOT_SHA" >&2
        exit 1
    fi
else
    DOWNLOAD=$SOURCE_CACHE/.$FFMPEG_ARCHIVE.download.$$
    trap 'rm -f "$DOWNLOAD"' EXIT
    curl --fail --location --retry 3 --output "$DOWNLOAD" "$FFMPEG_URL"
    GOT_SHA=$(sha256_file "$DOWNLOAD")
    if [ "$GOT_SHA" != "$FFMPEG_SHA256" ]; then
        echo "build_portal2_ffmpeg: downloaded source hash mismatch" >&2
        echo "  expected: $FFMPEG_SHA256" >&2
        echo "  actual  : $GOT_SHA" >&2
        exit 1
    fi
    mv "$DOWNLOAD" "$SOURCE_ARCHIVE"
    trap - EXIT
fi

WORK=$(mktemp -d "$OUTPUT_PARENT/.work.XXXXXX")
PENDING=$(mktemp -d "$OUTPUT_PARENT/.arm64-v8a.pending.XXXXXX")
cleanup() {
    rm -rf "$WORK" "$PENDING"
}
trap cleanup EXIT
tar -xf "$SOURCE_ARCHIVE" -C "$WORK"
SOURCE_DIR=$WORK/ffmpeg-$FFMPEG_VERSION
BUILD_DIR=$WORK/build-arm64-v8a
mkdir -p "$BUILD_DIR"

cd "$BUILD_DIR"
"$SOURCE_DIR/configure" \
    --prefix="$PENDING" \
    --target-os=android \
    --arch=aarch64 \
    --cpu=armv8-a \
    --enable-cross-compile \
    --cc="$CC" \
    --cxx="$CXX" \
    --ar="$AR" \
    --ranlib="$RANLIB" \
    --nm="$NM" \
    --strip="$STRIP" \
    --sysroot="$SYSROOT" \
    --disable-everything \
    --disable-programs \
    --disable-doc \
    --disable-network \
    --disable-autodetect \
    --enable-avcodec \
    --enable-avformat \
    --enable-avutil \
    --enable-swscale \
    --enable-swresample \
    --disable-avdevice \
    --disable-avfilter \
    --disable-postproc \
    --enable-demuxer=bink \
    --enable-decoder=bink,binkaudio_dct,binkaudio_rdft \
    --enable-protocol=file \
    --enable-shared \
    --disable-static \
    --enable-pic \
    --disable-symver \
    --disable-stripping \
    --enable-small \
    --disable-gpl \
    --disable-version3 \
    --disable-nonfree \
    --extra-cflags='-fPIC -O2 -g' \
    --extra-ldflags='-Wl,-z,max-page-size=16384'

JOBS=${SOURCEVR_FFMPEG_JOBS:-}
if [ -z "$JOBS" ]; then
    JOBS=$(getconf _NPROCESSORS_ONLN 2>/dev/null || true)
fi
if [ -z "$JOBS" ]; then
    JOBS=$(sysctl -n hw.ncpu 2>/dev/null || echo 4)
fi
make -j"$JOBS"
make install

EXPECTED_LIBS='libavformat.so libavcodec.so libavutil.so libswscale.so libswresample.so'
for LIB in $EXPECTED_LIBS; do
    FILE=$PENDING/lib/$LIB
    [ -f "$FILE" ] || {
        echo "build_portal2_ffmpeg: install omitted $LIB" >&2
        exit 1
    }
    ARCH=$("$READELF" -h "$FILE" | awk -F: '/Machine/{print $2}')
    case "$ARCH" in
        *AArch64*) ;;
        *) echo "build_portal2_ffmpeg: $LIB is not AArch64 ($ARCH)" >&2; exit 1 ;;
    esac
    SONAME=$("$READELF" -d "$FILE" | awk -F'[][]' '/\(SONAME\)/{print $2}')
    [ "$SONAME" = "$LIB" ] || {
        echo "build_portal2_ffmpeg: unexpected SONAME in $LIB: $SONAME" >&2
        exit 1
    }
    ALIGNMENTS=$("$READELF" -lW "$FILE" | awk '/ LOAD /{print $NF}' | sort -u)
    [ -n "$ALIGNMENTS" ] || {
        echo "build_portal2_ffmpeg: no PT_LOAD records in $LIB" >&2
        exit 1
    }
    for ALIGNMENT in $ALIGNMENTS; do
        if [ "$((ALIGNMENT))" -lt "$((0x4000))" ]; then
            echo "build_portal2_ffmpeg: $LIB LOAD alignment $ALIGNMENT is below 16 KiB" >&2
            exit 1
        fi
    done
    for NEEDED in $("$READELF" -d "$FILE" | awk -F'[][]' '/\(NEEDED\)/{print $2}'); do
        case "$NEEDED" in
            libavformat.so|libavcodec.so|libavutil.so|libswscale.so|libswresample.so|libc.so|libm.so) ;;
            *) echo "build_portal2_ffmpeg: unexpected dependency: $LIB -> $NEEDED" >&2; exit 1 ;;
        esac
    done
done

for COMPONENT in BINK_DEMUXER BINK_DECODER BINKAUDIO_DCT_DECODER \
                 BINKAUDIO_RDFT_DECODER FILE_PROTOCOL; do
    grep -q "#define CONFIG_${COMPONENT} 1" config_components.h || {
        echo "build_portal2_ffmpeg: required component is disabled: $COMPONENT" >&2
        exit 1
    }
done
for FEATURE in GPL VERSION3 NONFREE; do
    grep -q "#define CONFIG_${FEATURE} 0" config.h || {
        echo "build_portal2_ffmpeg: forbidden license feature enabled: $FEATURE" >&2
        exit 1
    }
done

LEGAL=$PENDING/legal
mkdir -p "$LEGAL"
cp "$SOURCE_DIR/COPYING.LGPLv2.1" "$LEGAL/FFMPEG-COPYING-LGPLv2.1.txt"
cp "$SOURCE_DIR/LICENSE.md" "$LEGAL/FFMPEG-LICENSE.md"
cp "$SOURCE_ARCHIVE" "$LEGAL/$FFMPEG_ARCHIVE"
cp "$BUILD_DIR/ffbuild/config.log" "$LEGAL/ffmpeg-config.log"
cp "$BUILD_DIR/config.h" "$LEGAL/ffmpeg-config.h"
cp "$BUILD_DIR/config_components.h" "$LEGAL/ffmpeg-config-components.h"
cp "$QUEST/build_portal2_ffmpeg.sh" "$LEGAL/sourcevr-build-portal2-ffmpeg.sh"

{
    printf 'FFmpeg version: %s\n' "$FFMPEG_VERSION"
    printf 'Official source: %s\n' "$FFMPEG_URL"
    printf 'Source SHA-256: %s\n' "$FFMPEG_SHA256"
    printf 'Target: Android API %s, AArch64/armv8-a\n' "$ANDROID_API"
    printf 'License posture: LGPL; GPL=0, VERSION3=0, NONFREE=0\n'
    printf 'Enabled demuxer: bink\n'
    printf 'Enabled decoders: bink, binkaudio_dct, binkaudio_rdft\n'
    printf 'Enabled protocol: file\n'
    printf 'Link posture: shared, PIC, unversioned SONAMEs, max-page-size=16384\n'
    printf 'NDK source.properties:\n'
    sed 's/^/  /' "$NDK/source.properties"
    printf 'Compiler:\n'
    "$CC" --version | sed 's/^/  /'
} > "$LEGAL/BUILD-MANIFEST.txt"

{
    for LIB in $EXPECTED_LIBS; do
        printf '%s  lib/%s\n' "$(sha256_file "$PENDING/lib/$LIB")" "$LIB"
    done
    printf '%s  legal/%s\n' "$(sha256_file "$LEGAL/$FFMPEG_ARCHIVE")" "$FFMPEG_ARCHIVE"
} > "$LEGAL/SHA256SUMS"

# This is a generated dependency prefix, and the target is exact and validated.
# Replacing it is safe; no source or user media lives below this directory.
rm -rf "$FINAL_PREFIX"
mv "$PENDING" "$FINAL_PREFIX"
trap - EXIT
rm -rf "$WORK"

echo "build_portal2_ffmpeg: verified FFmpeg $FFMPEG_VERSION -> $FINAL_PREFIX"
echo "build_portal2_ffmpeg: source $FFMPEG_SHA256 ($FFMPEG_URL)"
