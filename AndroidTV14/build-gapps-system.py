#!/usr/bin/env python3
"""Build Android TV 14 with ATV GApps and the R10D touch remote."""

import argparse
import hashlib
import os
import re
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path, PurePosixPath
from zipfile import ZipFile


GAPPS_SHA256 = "5a3bca8439d568cc205099f863f57d718e8f6dc61da40393175ca555461831d0"
TABLET_REMOTE = "system_ext/app/R10DTabletRemote/R10DTabletRemote.apk"
REPLACED_APPS = (
    "product/priv-app/TvProvision/",
    "product/priv-app/TvSampleLeanbackLauncher/",
)
REQUIRED_FILES = (
    "product/priv-app/SetupWraithPrebuilt/SetupWraithPrebuilt.apk",
    "product/priv-app/PrebuiltGmsCorePano/PrebuiltGmsCorePano.apk",
    "product/priv-app/TVLauncher/TVLauncher.apk",
    "system_ext/priv-app/GoogleServicesFramework/GoogleServicesFramework.apk",
    "product/etc/permissions/privapp-permissions-atv-product.xml",
)


def unpack_gapps(path, certificate, stage):
    with path.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != GAPPS_SHA256:
            raise ValueError("Expected the pinned MindTheGapps 14.0 ARM64 ATV full release")
    with ZipFile(path) as archive:
        certs = subprocess.check_output(
            ["openssl", "pkcs7", "-inform", "DER", "-print_certs"],
            input=archive.read("META-INF/CERT.RSA"),
        )
        embedded = re.findall(rb"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", certs, re.S)
        release = certificate.read_bytes().strip()
        if embedded != [release]:
            raise ValueError("GApps archive signer differs from the published release certificate")
        for item in archive.infolist():
            parts = PurePosixPath(item.filename).parts
            if len(parts) < 3 or parts[0] != "system" or parts[1] not in {"system", "product", "system_ext"}:
                continue
            if item.is_dir():
                continue
            if ".." in parts or stat.S_ISLNK(item.external_attr >> 16):
                raise ValueError(f"Unexpected entry in the GApps archive: {item.filename}")
            relative = parts[2:] if parts[1] == "system" else parts[1:]
            target = stage.joinpath(*relative)
            if not target.resolve().is_relative_to(stage):
                raise ValueError("GApps destination leaves the system staging directory")
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(item) as source, target.open("xb") as destination:
                shutil.copyfileobj(source, destination)
    for relative in REQUIRED_FILES:
        if not stage.joinpath(relative).is_file():
            raise ValueError(f"GApps release is missing {relative}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aosp", type=Path, required=True)
    parser.add_argument("--gapps", type=Path, required=True)
    parser.add_argument("--certificate", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    aosp, out = args.aosp.resolve(), args.out.resolve()
    product = aosp / "out/target/product/generic_arm64"
    info = product / "obj/PACKAGING/systemimage_intermediates"
    tools = aosp / "out/host/linux-x86/bin"
    environment = dict(os.environ, PATH=f"{tools}:{os.environ.get('PATH', '')}")
    gapps = args.gapps.resolve()
    jarsigner = aosp / "prebuilts/jdk/jdk17/linux-x86/bin/jarsigner"
    verification = subprocess.check_output([jarsigner, "-verify", gapps], text=True)
    if "jar verified." not in verification or "unsigned entries" in verification:
        raise ValueError("GApps archive content signature did not verify")
    out.mkdir(parents=True, exist_ok=False)
    manifest = info / "file_list.txt"
    # Use the same file list as the AOSP build and keep its staging tree intact.
    original = product / "system"
    with tempfile.TemporaryDirectory(prefix="r10d-atv-gapps-", dir=out) as temporary:
        stage = Path(temporary) / "system"
        stage.mkdir()
        for relative in manifest.read_text().splitlines():
            if not relative or relative.startswith(REPLACED_APPS):
                continue
            src, dst = original / relative, stage / relative
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_symlink():
                dst.symlink_to(src.readlink())
            elif src.is_dir():
                dst.mkdir(exist_ok=True)
            else:
                os.link(src, dst)
        unpack_gapps(gapps, args.certificate, stage)
        extension = subprocess.check_output(
            [tools / "aapt2", "dump", "xmltree", stage / REQUIRED_FILES[0],
             "--file", "AndroidManifest.xml"], text=True)
        if '"android.intent.category.SETUP_WIZARD"' not in extension:
            raise ValueError("The package does not declare an Android TV setup activity")
        remote_build = Path(__file__).resolve().parent / "tablet-controls/build.sh"
        subprocess.run(["bash", remote_build, aosp, stage / TABLET_REMOTE], check=True)
        subprocess.run([tools / "build_image", stage, info / "system_image_info.txt",
                        out / "system.img", original],
                       cwd=aosp, env=environment, check=True)
    print(f"Built Android TV 14 with SetupWraith and the R10D touch remote at {out / 'system.img'}")


if __name__ == "__main__":
    main()
