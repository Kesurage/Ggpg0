#!/usr/bin/env bash
# Fetch the pure-Java APK rebuild toolchain into work/tools/ (no Android SDK needed).
# Requires: JDK 17+ (java), curl, unzip, python3, zip.
set -euo pipefail
TOOLS="${1:-/home/z/my-project/work/tools}"
mkdir -p "$TOOLS"
cd "$TOOLS"

# apktool 3.0.3 (decode/build; works with the tree layout produced by prepare_build_tree.py)
[ -f apktool.jar ] || curl -sL -o apktool.jar \
  "https://github.com/iBotPeaches/Apktool/releases/download/v3.0.3/apktool_3.0.3.jar"

# Android build-tools r34 (zipalign + apksigner + aapt2)
if [ ! -d android-14 ]; then
  curl -sL -o build-tools.zip "https://dl.google.com/android/repository/build-tools_r34-linux.zip"
  unzip -q -o build-tools.zip
fi
java -jar apktool.jar --version
"$TOOLS/android-14/zipalign" 2>&1 | head -1 || true
echo "Toolchain ready in $TOOLS"
