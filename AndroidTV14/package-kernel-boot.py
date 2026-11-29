#!/usr/bin/env python3
"""Package a compiled R10D kernel in the original Android boot image layout."""

import argparse
import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


STOCK_BOOT_SHA256 = "803848d08ada4a253feb1ed850f8b2e1dedfc2c842e7196ca969d2159f983344"


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def unpack(tool, image, output):
    args = subprocess.check_output([
        sys.executable, str(tool), "--boot_img", str(image), "--out", str(output),
        "--format=mkbootimg", "-0",
    ])
    return args.rstrip(b"\0").decode().split("\0")


def boot_parameters(args):
    payload_options = {"--kernel", "--ramdisk", "--second", "--recovery_dtbo", "--dtb"}
    return {arg: value for arg, value in zip(args[::2], args[1::2], strict=True)
            if arg not in payload_options}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel", type=Path, required=True)
    parser.add_argument("--stock-boot", type=Path, required=True)
    parser.add_argument("--aosp", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    for name in ("kernel", "stock_boot", "aosp", "out"):
        setattr(args, name, getattr(args, name).resolve())
    if args.out.exists():
        raise FileExistsError(args.out)
    if digest(args.stock_boot) != STOCK_BOOT_SHA256:
        raise ValueError("Unexpected R10D boot_a template")
    with args.kernel.open("rb") as kernel:
        kernel.seek(0x38)
        if kernel.read(4) != b"ARM\x64":
            raise ValueError("Expected an uncompressed ARM64 Linux Image")

    tools = args.aosp / "system/tools/mkbootimg"
    avbtool = args.aosp / "external/avb/avbtool.py"
    with tempfile.TemporaryDirectory(prefix="r10d-tv14-boot-") as temporary:
        stage = Path(temporary)
        boot = stage / "boot.img"
        original_dir, rebuilt_dir = stage / "original", stage / "rebuilt"
        original = unpack(tools / "unpack_bootimg.py", args.stock_boot, original_dir)
        build_args = original.copy()
        build_args[build_args.index("--kernel") + 1] = str(args.kernel)
        subprocess.run([sys.executable, str(tools / "mkbootimg.py"), *build_args,
                        "--output", str(boot)], check=True)

        # The device's test vbmeta and unlocked bootloader allow a locally
        # hashed boot image. The original signature belongs to the old kernel.
        subprocess.run([sys.executable, str(avbtool), "add_hash_footer",
                        "--image", str(boot), "--partition_name", "boot",
                        "--partition_size", str(args.stock_boot.stat().st_size),
                        "--algorithm", "NONE", "--salt", digest(args.kernel)], check=True)
        subprocess.run([sys.executable, str(avbtool), "verify_image", "--image", str(boot)],
                       check=True)
        rebuilt = unpack(tools / "unpack_bootimg.py", boot, rebuilt_dir)
        if boot_parameters(original) != boot_parameters(rebuilt):
            raise ValueError("Original Android boot parameters changed")
        for name in ("ramdisk", "second", "dtb", "recovery_dtbo"):
            old, new = original_dir / name, rebuilt_dir / name
            if old.exists() != new.exists() or (old.exists() and digest(old) != digest(new)):
                raise ValueError(f"Original boot component changed: {name}")
        if digest(rebuilt_dir / "kernel") != digest(args.kernel):
            raise ValueError("Repacked kernel SHA-256 differs")

        args.out.mkdir(parents=True)
        shutil.copyfile(args.kernel, args.out / "Image")
        packaged_boot = args.out / "boot-a-bpffs.img"
        shutil.copyfile(boot, packaged_boot)
        paths = (args.out / "Image", packaged_boot)
        (args.out / "SHA256SUMS").write_text(
            "".join(f"{digest(path)}  {path.name}\n" for path in paths), encoding="ascii")
        print(f"Verified boot header and original ramdisk, second image and DTB: {packaged_boot}")


if __name__ == "__main__":
    main()
