# TorderTable-AndroidTV

Torder R10D 平板的 Android TV 14 适配和镜像构建工程。

## 设备信息

- 处理器为 Rockchip RK3566，内存为 4 GB LPDDR3。
- 内置 800 × 1280 DSI 屏幕，Android TV 以横屏运行。
- 系统基于 AOSP Android 14，内核基于 Rockchip Linux 4.19.193。

## 板级适配

GApps 版本提供 Google Play 服务和电视设置向导。首次启动会自动跳过遥控器配对，可直接用触屏选择语言。浮动遥控器支持方向键、确认、返回和主页，可拖动和收起。点「应用」可直接打开 Google TV 启动器的应用列表。内核适配保留 bpffs 标签和 UWE5621 Wi-Fi 兼容补丁。

## 构建

### GitHub Actions

手动运行 **Build Android TV kernel**。工作流从 `build-inputs-v1` 下载并核验 AOSP Clang，构建启用 UWE5621 兼容补丁的内核和配套模块。完整 Android TV 系统及板级整盘封装使用下方的本地流程。

### 本地构建

在 x86-64 Linux 或 WSL Ubuntu 中安装 Android `repo` 启动器，并按下文导出 R10D 板级输入。将 AOSP 源码和编译目录放在 Linux 文件系统上。通过 `R10D_TV14_INPUTS` 可指定已有的 R10D 板级输入目录。

~~~bash
R10D_TV14_OUT="$PWD/output/tv14-vanilla" bash AndroidTV14/build.sh
~~~

以上入口生成 Vanilla 整盘镜像。制作 GApps 版时，使用已编译的同一 AOSP 构建树、MindTheGapps ARM64 ATV 安装包和对应的 PEM 发布证书。GApps 系统镜像的暂存目录需和 AOSP 构建树位于同一文件系统。 [MindTheGapps 14 ARM64 ATV](https://github.com/MindTheGapps/14.0.0-arm64-ATV/releases/tag/MindTheGapps-14.0.0-arm64-ATV-20240523_192151)

使用原机 `boot_a` 和 ARM64 GNU Binutils 生成带 bpffs 标签支持的 `boot_a`，保留原机触摸驱动。

~~~bash
aosp="$HOME/torder-source/aosp-tv14"
stock_boot=/path/to/original/11_boot_a.img
work="$HOME/torder-output/tv14-gapps-inputs"
mkdir -p "$work"

python3 "$aosp/system/tools/mkbootimg/unpack_bootimg.py" \
  --boot_img "$stock_boot" --out "$work/stock-boot"
python3 AndroidTV14/patch-stock-bpffs.py \
  "$work/stock-boot/kernel" "$work/stock-bpffs/Image"
python3 AndroidTV14/package-kernel-boot.py \
  --kernel "$work/stock-bpffs/Image" --stock-boot "$stock_boot" \
  --aosp "$aosp" --out "$work/boot"

python3 AndroidTV14/build-gapps-system.py \
  --aosp "$aosp" \
  --gapps /path/to/atv-gapps.zip \
  --certificate /path/to/release-certificate.pem \
  --out "$work/system"

python3 build/package.py --rom aosp-tv14 --variant gapps \
  --inputs build/local-inputs --system "$work/system/system.img" \
  --boot-a "$work/boot/boot-a-bpffs.img" --custom-system --out output/tv14-gapps
~~~

板级启动镜像需要与当前系统和驱动匹配。遥控器 APK 可在已构建的 AOSP 树上单独编译。

~~~bash
bash AndroidTV14/tablet-controls/build.sh /path/to/aosp-tv14 output/R10DTabletRemote.apk
~~~

## 导出板级输入

如果已有本机归档，可在 WSL 中生成打包输入。输入包含设备专属启动数据，请保存在本地。

~~~bash
python3 build/export-inputs.py --workspace /path/to/archive --out build/local-inputs
~~~

## RKDevTool 烧录

- Vanilla 整盘镜像为 `output/tv14-vanilla/AndroidTV14/Vanilla/firmware/r10d-aosp-tv14-vanilla-emmc.img`。
- GApps 整盘镜像为 `output/tv14-gapps/AndroidTV14/GApps/firmware/r10d-aosp-tv14-gapps-emmc.img`。

先确认平板的 Android 引导程序已解锁。进入 MASKROM 后，在装有 Rockusb 驱动和 Python 3.10+ 的 Windows 上运行对应版本目录中的 `Start_Full.cmd`。它会校验镜像并打开 RKDevTool。确认「下载镜像」页的 `LoaderToDDR` 使用 `0xCCCCCCCC`，整盘 `Image` 使用 `0x00000000`，然后点击「执行」。整盘烧录会覆盖原系统和应用数据。

在 `build/package.py` 的打包命令中加入 `--update-img` 可额外生成版本目录下的 `upgrade/update.img`，供「升级固件」页使用。打包时脚本会解包核验，实机升级仍需单独验证。
