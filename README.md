# TorderTable-AndroidTV

Torder R10D 平板的 Android TV 14 适配和镜像构建工程。

## 设备信息

- 处理器为 Rockchip RK3566，内存为 4 GB LPDDR3。
- 内置 800 × 1280 DSI 屏幕，Android TV 以横屏运行。
- 系统基于 AOSP Android 14，内核基于 Rockchip Linux 4.19.193。

## 板级适配

GApps 版本提供 Google Play 服务和电视设置向导。浮动遥控器支持方向键、确认、返回和主页，可拖动和收起。点「应用」可直接打开 Google TV 启动器的应用列表。内核适配保留 bpffs 标签和 UWE5621 Wi-Fi 兼容补丁。

## 构建

### GitHub Actions

手动运行 **Build Android TV kernel**。工作流从 `build-inputs-v1` 下载并核验 AOSP Clang，构建启用 UWE5621 兼容补丁的内核和配套模块。完整 Android TV 系统及板级整盘封装使用下方的本地流程。

### 本地构建

在 x86-64 Linux 或 WSL Ubuntu 中运行。将 AOSP 源码和编译目录放在 Linux 文件系统上。通过 `R10D_TV14_INPUTS` 可指定已有的 R10D 板级输入目录。

~~~bash
bash AndroidTV14/build.sh --plan
bash AndroidTV14/build.sh
~~~

以上入口构建 AOSP TV 系统镜像并按板级输入打包。制作 GApps 版时，使用同一 AOSP 构建树、MindTheGapps ARM64 ATV 安装包和发布证书。 [MindTheGapps 14 ARM64 ATV](https://github.com/MindTheGapps/14.0.0-arm64-ATV/releases/tag/MindTheGapps-14.0.0-arm64-ATV-20240523_192151)

~~~bash
python3 AndroidTV14/build-gapps-system.py \
  --aosp /path/to/aosp-tv14 \
  --gapps /path/to/atv-gapps.zip \
  --certificate /path/to/release-certificate \
  --out output/tv14-gapps-system

python3 build/package.py --rom aosp-tv14 --variant gapps \
  --inputs build/local-inputs --system output/tv14-gapps-system/system.img \
  --boot-a /path/to/r10d-tv-boot_a.img --custom-system --out output/tv14-gapps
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
