#!/usr/bin/env bash
set -euo pipefail

project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
revision=efd472c3cd95e9a438ab8fda3264595cb6c3e9ca
repository=https://github.com/rockchip-linux/kernel.git
variant=r10d-android-kernel-4.19
case "${1:-}" in
    '') ;;
    --uwe5621) variant=r10d-android-kernel-uwe5621 ;;
    *) echo "Usage: $0 [--uwe5621]" >&2; exit 2 ;;
esac
source_dir=${R10D_KERNEL_SOURCE:-"$HOME/torder-source/$variant"}
work=${R10D_KERNEL_WORK:-"$HOME/torder-output/$variant"}
toolchains=${R10D_ANDROID11_PREBUILTS:-"$HOME/aosp-r10d/android11/prebuilts"}
jobs=${R10D_KERNEL_JOBS:-12}
stock_config=${R10D_ANDROID_KERNEL_CONFIG:-"$project/kernel.config"}
patch="$project/kernel-bpffs.patch"

export PATH="$toolchains/clang/host/linux-x86/clang-r383902b/bin:$PATH"
cross=aarch64-linux-gnu-
compat=arm-linux-gnueabi-
tool_version=$(clang --version)
[[ "$tool_version" == *"Android (6573524 based on r383902b) clang version 11.0.2"* ]]
command -v "${cross}elfedit" >/dev/null
test -s "$stock_config"

mkdir -p -- "$work"
exec 9>"$work/.build.lock"
flock -n 9 || { echo 'This kernel build directory is in use.' >&2; exit 1; }

if [[ ! -e "$source_dir/.git" ]]; then
    mkdir -p -- "$source_dir"
    [[ -z $(ls -A -- "$source_dir") ]]
    git -C "$source_dir" init
    git -C "$source_dir" fetch --depth=1 "$repository" "$revision"
    git -C "$source_dir" checkout --detach "$revision"
fi
[[ $(git -C "$source_dir" rev-parse HEAD) == "$revision" ]]
if ! git -C "$source_dir" apply --reverse --check "$patch" 2>/dev/null; then
    git -C "$source_dir" apply "$patch"
fi
git -C "$source_dir" apply --reverse --check "$patch"
[[ $(git -C "$source_dir" diff --numstat HEAD -- security/selinux/hooks.c) == $'1\t0\tsecurity/selinux/hooks.c' ]]

if [[ "$variant" == r10d-android-kernel-uwe5621 ]]; then
    wireless_revision=fa9d1a6703a93a85bcf68e865ebc2726474076ad
    wireless_repository=https://github.com/armbian/uwe5622.git
    wireless_source=${R10D_UWE5621_SOURCE:-"$HOME/torder-source/r10d-uwe5621-driver"}
    wireless_dest="$source_dir/drivers/net/wireless/r10d-uwe5621"
    wireless_patch="$project/kernel-uwe5621-rockchip-4.19.patch"
    if [[ ! -d "$wireless_dest/unisocwcn" ]]; then
        if [[ ! -e "$wireless_source/.git" ]]; then
            mkdir -p -- "$wireless_source"
            [[ -z $(ls -A -- "$wireless_source") ]]
            git -C "$wireless_source" init
            git -C "$wireless_source" fetch --depth=1 "$wireless_repository" "$wireless_revision"
        fi
        mkdir -p -- "$wireless_dest"
        git -C "$wireless_source" archive "$wireless_revision" unisocwcn | tar -x -C "$wireless_dest"
    fi
    if ! git -C "$source_dir" apply --reverse --check "$wireless_patch" 2>/dev/null; then
        git -C "$source_dir" apply "$wireless_patch"
    fi
    git -C "$source_dir" apply --reverse --check "$wireless_patch"
    [[ $(git -C "$source_dir" diff --name-only HEAD --) == $'drivers/net/wireless/Kconfig\ndrivers/net/wireless/Makefile\nsecurity/selinux/hooks.c' ]]
else
    [[ $(git -C "$source_dir" diff --name-only HEAD --) == security/selinux/hooks.c ]]
fi
git -C "$source_dir" diff --check HEAD --

obj="$work/obj"
mkdir -p -- "$obj"
sed 's/\r$//' "$stock_config" >"$obj/.config"
args=(-C "$source_dir" O="$obj" ARCH=arm64 LLVM=1 LLVM_IAS=1
      CROSS_COMPILE="$cross" CROSS_COMPILE_COMPAT="$compat" LOCALVERSION=)
if [[ "$variant" == r10d-android-kernel-uwe5621 ]]; then
    args+=(TARGET_BUILD_VARIANT=user)
fi
make "${args[@]}" olddefconfig
for config in ARM64 ARCH_ROCKCHIP BPF_SYSCALL SECURITY_SELINUX ANDROID_BINDER_IPC \
              BLK_DEV_DM DM_VERITY MMC_SDHCI_OF_DWCMSHC EXT4_FS F2FS_FS MODULES MODVERSIONS; do
    grep -qx "CONFIG_${config}=y" "$obj/.config" || {
        echo "Missing CONFIG_${config}=y in the resolved config" >&2
        exit 1
    }
done
if [[ "$variant" == r10d-android-kernel-uwe5621 ]]; then
    grep -qx 'CONFIG_RK_WIFI_DEVICE_UWE5621=y' "$obj/.config"
    grep -qx 'CONFIG_WCN_BSP_DRIVER_BUILDIN=y' "$obj/.config"
fi
"$source_dir/scripts/diffconfig" "$stock_config" "$obj/.config" >"$work/config-diff.txt"

echo "Building Rockchip $revision with bpffs per-file SELinux labels"
make "${args[@]}" -j"$jobs" Image modules
[[ $(make "${args[@]}" -s kernelrelease) == 4.19.193 ]]
test -s "$obj/arch/arm64/boot/Image" && test -s "$obj/Module.symvers"
