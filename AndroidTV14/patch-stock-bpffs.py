#!/usr/bin/env python3
"""Apply the upstream bpffs genfs rule to the original R10D Android kernel."""

import argparse
import hashlib
import struct
import subprocess
import tempfile
from pathlib import Path


# These offsets apply exclusively to the original R10D 4.19.193 #1304 Image.
STOCK_SHA256 = "fb6b005e59b9237dfdf5ea404c4052c749e4eba4b5d90a6e98553706f70f1806"
START = 0x3AA700
MATCH = 0x3AA78C
NO_MATCH = 0x3AA794
STRCMP = 0xEF67EC
FILESYSTEMS = {
    "debugfs": 0x17033AE,
    "tracefs": 0x16A31EF,
    "sysfs": 0x16A2A93,
    "pstore": 0x174E3FC,
    "binder": 0x16237A7,
    "cgroup": 0x16B7658,
    "cgroup2": 0x1737C90,
    "bpf": 0x1722A2D,
}
COMPARISONS = """
    .text
    .global bpffs_compare
bpffs_compare:
    // x21 is the filesystem name. Keep the original SELinux flag paths.
    stp x23, x24, [sp, #-16]!
    adr x23, names
next_name:
    ldrsw x1, [x23], #4
    cbz x1, no_match
    add x1, x23, x1
    mov x0, x21
    bl compare_name
    cbnz w0, next_name
    ldp x23, x24, [sp], #16
    b existing_set_genfs_flag
no_match:
    ldp x23, x24, [sp], #16
    b existing_next_mount_option
names:
"""


def compile_comparisons(build):
    source = build / "compare.S"
    obj = build / "compare.o"
    elf = build / "compare.elf"
    output = build / "compare.bin"
    # Each table element is relative to the pointer after ldrsw post-increment.
    entries = "".join(f"    .word name_{name} - . - 4\n" for name in FILESYSTEMS)
    source.write_text(COMPARISONS + entries + "    .word 0\n")
    subprocess.run(["aarch64-linux-gnu-as", "-o", obj, source], check=True)
    symbols = {
        "compare_name": STRCMP,
        "existing_set_genfs_flag": MATCH,
        "existing_next_mount_option": NO_MATCH,
        **{f"name_{name}": value for name, value in FILESYSTEMS.items()},
    }
    definitions = [f"--defsym={name}={value:#x}" for name, value in symbols.items()]
    subprocess.run(["aarch64-linux-gnu-ld", "--entry=bpffs_compare", f"-Ttext={START:#x}",
                    *definitions, "-o", elf, obj], check=True)
    subprocess.run(["aarch64-linux-gnu-objcopy", "-j", ".text", "-O", "binary", elf, output],
                   check=True)
    return output.read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock_image", type=Path)
    parser.add_argument("output_image", type=Path)
    args = parser.parse_args()
    original = args.stock_image.read_bytes()
    if hashlib.sha256(original).hexdigest() != STOCK_SHA256:
        raise ValueError("Expected the original R10D 4.19.193 #1304 kernel Image")
    if args.output_image.exists():
        raise FileExistsError(args.output_image)

    for name, offset in FILESYSTEMS.items():
        name_bytes = name.encode("ascii") + b"\0"
        if original[offset:offset + len(name_bytes)] != name_bytes:
            raise ValueError(f"Unexpected embedded filesystem name {name}")

    with tempfile.TemporaryDirectory(prefix="r10d-stock-bpffs-") as directory:
        patched = compile_comparisons(Path(directory))
    room = MATCH - START
    if len(patched) > room or len(patched) % 4:
        raise ValueError("Replacement does not fit the stock comparison block")
    patched += struct.pack("<I", 0xD503201F) * ((room - len(patched)) // 4)
    image = original[:START] + patched + original[MATCH:]
    args.output_image.parent.mkdir(parents=True, exist_ok=True)
    with args.output_image.open("xb") as output:
        output.write(image)
    print(f"Original R10D kernel with bpffs file-level SELinux labels: {args.output_image}")
    print(f"Changed region {START:#x}–{MATCH - 1:#x}, SHA-256 {hashlib.sha256(image).hexdigest()}")


if __name__ == "__main__":
    main()
