#!/usr/bin/env bash
set -euo pipefail

project="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(dirname -- "$project")"
manifest=https://android.googlesource.com/platform/manifest
tag=android-14.0.0_r75
target=gsi_tv_arm64-ap2a-userdebug
work="${R10D_TV14_SOURCE:-$HOME/torder-source/aosp-tv14}"
out="${R10D_TV14_OUT:-$HOME/torder-output/aosp-tv14-$(date +%Y%m%d-%H%M%S)}"
inputs="${R10D_TV14_INPUTS:-$root/build/local-inputs}"
launcher="${R10D_REPO:-repo}"
sync_jobs="${R10D_SYNC_JOBS:-8}"
build_jobs="${R10D_BUILD_JOBS:-8}"
mode="${1:---build}"

case "$mode" in
    --plan)
        printf 'Manifest: %s (%s)\nTarget: %s\nSource: %s\nDevice inputs: %s\nOutput: %s\n' \
            "$manifest" "$tag" "$target" "$work" "$inputs" "$out"
        exit 0
        ;;
    --sync-only|--build) ;;
    *) echo 'Usage: bash build.sh [--plan|--sync-only|--build]' >&2; exit 2 ;;
esac

if [[ $EUID -eq 0 ]]; then
    echo 'Run this script as a normal Linux user.' >&2
    exit 1
fi
if ! command -v "$launcher" >/dev/null; then
    echo 'Install the Android repo launcher or set R10D_REPO to its absolute path.' >&2
    exit 1
fi
if [[ "$mode" == --build ]]; then
    test -f "$inputs/device.json"
    if [[ -e "$out" ]]; then
        echo "Output already exists: $out" >&2
        exit 1
    fi
fi

mkdir -p -- "$work"
cd -- "$work"
if [[ $(stat -f -c %T .) == 9p || $(pwd -P) == /mnt/[a-z]/* ]]; then
    echo 'Use a WSL Linux filesystem path for AOSP sources.' >&2
    exit 1
fi
if [[ -e .repo && ! -f .r10d-tv14-source ]]; then
    echo 'Choose a dedicated source directory for this project.' >&2
    exit 1
fi
if [[ -f .r10d-tv14-source ]]; then
    [[ $(cat .r10d-tv14-source) == "$tag" ]]
elif [[ -n "$(ls -A)" ]]; then
    echo 'Choose an empty source directory for the first sync.' >&2
    exit 1
else
    printf '%s\n' "$tag" > .r10d-tv14-source
fi

# Repo may request author details on first initialization. Keep defaults local
# to this invocation and let the existing Git identity take precedence.
export GIT_AUTHOR_NAME="${GIT_AUTHOR_NAME:-$(git config user.name || echo 'Local Android Builder')}"
export GIT_AUTHOR_EMAIL="${GIT_AUTHOR_EMAIL:-$(git config user.email || echo builder@localhost)}"
export GIT_COMMITTER_NAME="${GIT_COMMITTER_NAME:-$GIT_AUTHOR_NAME}"
export GIT_COMMITTER_EMAIL="${GIT_COMMITTER_EMAIL:-$GIT_AUTHOR_EMAIL}"

exec 9>.r10d-tv14-build.lock
flock -n 9 || { echo 'A TV 14 build is already using this checkout.' >&2; exit 1; }

if [[ ! -f .repo/manifest.xml ]]; then
    "$launcher" init -u "$manifest" -b "refs/tags/$tag" --depth=1 --no-clone-bundle \
        --no-use-superproject
fi
if [[ ! -f .r10d-tv14-sync-complete ]]; then
    "$launcher" sync -c -j"$sync_jobs" --no-tags --no-clone-bundle --fail-fast
    "$launcher" manifest -r -o .r10d-tv14-manifest.xml
    touch .r10d-tv14-sync-complete
fi
if [[ "$mode" == --sync-only ]]; then
    exit 0
fi

# AOSP envsetup expects unset optional variables and probes configurations.
set +eu
source build/envsetup.sh || exit $?
lunch "$target" || exit $?
set -e
[[ $(get_build_var TARGET_PRODUCT) == gsi_tv_arm64 ]]
if [[ $(get_build_var PLATFORM_SDK_VERSION) != 34 || $(get_build_var PLATFORM_VERSION_CODENAME) != REL ]]; then
    echo 'Expected the stable Android 14 platform (SDK 34).' >&2
    exit 1
fi
m -j"$build_jobs" systemimage
system="$(get_abs_build_var PRODUCT_OUT)/system.img"
set -u
test -s "$system"
python3 "$root/build/package.py" --rom aosp-tv14 --variant vanilla \
    --custom-system --system "$system" --inputs "$inputs" --out "$out"
cp -- .r10d-tv14-manifest.xml "$out/resolved-manifest.xml"
