#!/usr/bin/env python3
"""Build a Kali Live disk image with an ext4 persistence partition."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import struct
import subprocess
import tarfile
import tempfile

PROJECT = Path(__file__).resolve().parents[1]
SECTOR = 512
ALIGNMENT = 2048
DEFAULT_SIZE = 14_403_239_936
BLOCK = 4 * 1024 * 1024
ISO = "kali-linux-2026.4-live-amd64.iso"


def run(*arguments):
    subprocess.run(arguments, check=True)


def validate_assets(assets):
    for line in (PROJECT / "assets.sha256").read_text().splitlines():
        expected, filename = line.split()
        with (assets / filename).open("rb") as source:
            actual = hashlib.file_digest(source, "sha256").hexdigest()
        if actual != expected:
            raise ValueError(f"SHA-256 mismatch: {filename}")


def partition_mbr(iso, size):
    with iso.open("rb") as source:
        header = bytearray(source.read(SECTOR))
        gpt_signature = source.read(8)
    if header[-2:] != b"\x55\xaa" or gpt_signature == b"EFI PART":
        raise ValueError("Unsupported ISO partition table. Expected an isohybrid MBR.")

    last = (iso.stat().st_size + SECTOR - 1) // SECTOR
    free = []
    for index in range(4):
        offset = 446 + index * 16
        _, _, kind, _, start, sectors = struct.unpack_from("<B3sB3sII", header, offset)
        if kind == 0xEE:
            raise ValueError("Unexpected protective GPT partition.")
        if kind and sectors:
            last = max(last, start + sectors)
        elif not kind and not sectors:
            free.append(offset)
    if not free or len(free) == 4:
        raise ValueError("Expected existing boot partitions and a free MBR entry.")

    start = ((last + ALIGNMENT - 1) // ALIGNMENT) * ALIGNMENT
    end = (size // SECTOR // 8) * 8
    if not (start + 4 * ALIGNMENT < end <= 0xFFFFFFFF):
        raise ValueError("The specified image size leaves insufficient space.")
    sectors = end - start
    struct.pack_into(
        "<B3sB3sII", header, free[0], 0, b"\xfe\xff\xff", 0x83, b"\xfe\xff\xff", start, sectors
    )
    return header, start * SECTOR, sectors * SECTOR


def prepare_persistence(assets, temporary, length):
    filesystem = temporary / "ext4-content"
    overlay = filesystem / "rw"
    shutil.copytree(PROJECT / "overlay", overlay)
    for path in (overlay, *overlay.rglob("*")):
        path.chmod(0o755 if path.is_dir() else 0o644)
    (filesystem / "persistence.conf").write_text("/ union\n")
    runtime = overlay / "opt/optane-ai"
    (runtime / "avvia-ia").chmod(0o755)
    shutil.copyfile(assets / "model.gguf", runtime / "model.gguf")

    for name in ("cpu", "vulkan"):
        target = runtime / name
        target.mkdir()
        with tarfile.open(assets / f"{name}.tar.gz") as archive:
            for member in archive:
                basename = Path(member.name).name
                if basename == "llama-server" or basename.startswith("lib"):
                    member.name = basename
                    archive.extract(member, target, filter="data")
        if not (target / "llama-server").is_file():
            raise ValueError(f"llama-server is missing from {name}.tar.gz")

    partition = temporary / "persistence.ext4"
    with partition.open("wb") as target:
        target.truncate(length)
    run("mke2fs", "-q", "-F", "-t", "ext4", "-b", "4096", "-m", "0",
        "-E", "root_owner=0:0", "-L", "persistence", "-d", str(filesystem), str(partition))
    if os.geteuid() != 0 or os.getegid() != 0:
        changes = temporary / "owners.debugfs"
        commands = []
        for path in filesystem.rglob("*"):
            name = path.relative_to(filesystem).as_posix()
            commands.extend((f"set_inode_field /{name} uid 0", f"set_inode_field /{name} gid 0"))
        changes.write_text("\n".join(commands) + "\n")
        run("debugfs", "-w", "-f", str(changes), str(partition))
    run("e2fsck", "-fn", str(partition))
    return partition


def copy_sparse(source, target):
    while data := source.read(BLOCK):
        if data.count(0) == len(data):
            target.seek(len(data), os.SEEK_CUR)
        else:
            target.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=PROJECT / "assets")
    parser.add_argument("--output", type=Path, default=PROJECT / "build/os-ai-ex.img")
    parser.add_argument("--size-bytes", type=int, default=DEFAULT_SIZE)
    args = parser.parse_args()
    output = args.output.resolve()
    if args.size_bytes % 4096:
        parser.error("--size-bytes must be a multiple of 4096")
    if output.exists():
        parser.error(f"Output already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    if not stat.S_ISDIR(output.parent.stat().st_mode):
        parser.error("Output must be an ordinary file inside an existing directory")
    partial = output.with_suffix(output.suffix + ".part")
    if partial.exists():
        parser.error(f"An earlier partial image exists: {partial}")

    print("Verifying Kali, llama.cpp and the model.", flush=True)
    validate_assets(args.assets)
    iso = args.assets / ISO
    header, offset, length = partition_mbr(iso, args.size_bytes)
    print(f"Persistence starts at {offset // SECTOR} and has {length} bytes.", flush=True)
    with tempfile.TemporaryDirectory(prefix="optane-ai-") as directory:
        persistence = prepare_persistence(args.assets, Path(directory), length)
        with partial.open("xb") as target, iso.open("rb") as iso_data, persistence.open("rb") as persistent_data:
            shutil.copyfileobj(iso_data, target, BLOCK)
            target.seek(offset)
            copy_sparse(persistent_data, target)
            target.seek(0)
            target.write(header)
            target.truncate(args.size_bytes)
        with partial.open("rb") as target:
            digest = hashlib.file_digest(target, "sha256").hexdigest()
    partial.replace(output)
    metadata = {
        "image_bytes": args.size_bytes,
        "sha256": digest,
        "persistence_offset": offset,
        "persistence_bytes": length,
    }
    output.with_suffix(".json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"{output}: {digest}")


if __name__ == "__main__":
    main()
