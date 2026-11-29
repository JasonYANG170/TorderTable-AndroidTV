#!/usr/bin/env bash
set -euo pipefail

if (( $# != 2 )); then
    echo "Usage: $0 AOSP_BUILD_ROOT OUTPUT_APK" >&2
    exit 2
fi

src="$(cd "$(dirname "$0")" && pwd)"
aosp="$(realpath "$1")"
output="$(realpath -m "$2")"
host="$aosp/out/host/linux-x86"
sdk="$aosp/prebuilts/sdk/34/public/android.jar"
jdk="$aosp/prebuilts/jdk/jdk17/linux-x86/bin"
keys="$aosp/build/make/target/product/security"
framework_dir="$aosp/out/soong/.intermediates/frameworks/base/framework-minus-apex/android_common"
mapfile -t frameworks < <(find "$framework_dir" -path '*/turbine-combined/framework.jar')
if (( ${#frameworks[@]} != 1 )); then
    echo "Expected one Android 14 framework header JAR in the completed AOSP build" >&2
    exit 1
fi

tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p "$tmp/classes" "$(dirname "$output")"
export PATH="$jdk:$host/bin:$PATH"

aapt2 compile --dir "$src/res" -o "$tmp/resources.zip"
aapt2 link -I "$sdk" --manifest "$src/AndroidManifest.xml" --java "$tmp" \
    -o "$tmp/unsigned.apk" "$tmp/resources.zip"
javac -encoding UTF-8 --release 8 -classpath "${frameworks[0]}:$sdk" -d "$tmp/classes" \
    "$tmp/cn/r10d/tabletpad/R.java" "$src"/*.java
jar cf "$tmp/classes.jar" -C "$tmp/classes" .
d8 --min-api 34 --lib "$sdk" --output "$tmp" "$tmp/classes.jar"
python3 - "$tmp" <<'PY'
import pathlib
import sys
import zipfile

tmp = pathlib.Path(sys.argv[1])
with zipfile.ZipFile(tmp / "unsigned.apk", "a", compression=zipfile.ZIP_DEFLATED) as apk:
    apk.write(tmp / "classes.dex", "classes.dex")
PY
signapk "-J-Djava.library.path=$host/lib64" \
    "$keys/platform.x509.pem" "$keys/platform.pk8" "$tmp/unsigned.apk" "$tmp/signed.apk"
cp "$tmp/signed.apk" "$output"
echo "$output"
