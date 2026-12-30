#!/usr/bin/env python3
"""Package the OS AI ex persistence partition for a GitHub release."""

import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import tempfile
from zipfile import ZIP_STORED, ZipFile

from build import BLOCK, ISO, PROJECT, partition_mbr


def sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iso", type=Path, default=PROJECT / "assets" / ISO)
    parser.add_argument("--image", type=Path, default=PROJECT / "build/os-ai-ex.img")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()

    expected_iso = (PROJECT / "assets.sha256").read_text().splitlines()[0].split()[0]
    if sha256(args.iso) != expected_iso:
        raise ValueError("ISO checksum does not match assets.sha256")
    image = args.image
    original = json.loads(image.with_suffix(".json").read_text())
    size = image.stat().st_size
    header, offset, length = partition_mbr(args.iso, size)
    if (size, offset, length) != tuple(original[key] for key in (
        "image_bytes", "persistence_offset", "persistence_bytes"
    )):
        raise ValueError("Image size or partition does not match the builder manifest")

    with args.iso.open("rb") as source:
        original_header = source.read(512)
    entries = [position for position in range(446, 510, 16)
               if original_header[position:position + 16] != header[position:position + 16]]
    if len(entries) != 1:
        raise ValueError("Expected exactly one new partition entry")
    entry_offset = entries[0]

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix="os-ai-ex-release-") as temporary:
        scratch = Path(temporary)
        payload = scratch / "persistenza.ext4.gz"
        digest = hashlib.sha256()
        print("Checking the image and compressing its persistence partition.", flush=True)
        with image.open("rb") as source, payload.open("xb") as packed:
            if source.read(512) != header:
                raise ValueError("Image header does not match the builder")
            source.seek(0)
            with gzip.GzipFile(filename="", mode="wb", fileobj=packed, compresslevel=1, mtime=0) as compressed:
                while source.tell() < offset:
                    data = source.read(min(BLOCK, offset - source.tell()))
                    if not data:
                        raise ValueError("Image ended before the persistence partition")
                    digest.update(data)
                while data := source.read(BLOCK):
                    digest.update(data)
                    compressed.write(data)
        if digest.hexdigest() != original["sha256"]:
            raise ValueError("Image checksum does not match the builder manifest")

        manifest = {
            "iso_bytes": args.iso.stat().st_size,
            "iso_sha256": expected_iso,
            "image_bytes": size,
            "image_sha256": original["sha256"],
            "persistence_offset": offset,
            "persistence_bytes": length,
            "payload_sha256": sha256(payload),
            "mbr_entry_offset": entry_offset,
            "mbr_entry": base64.b64encode(header[entry_offset:entry_offset + 16]).decode(),
        }
        archive_file = scratch / output.name
        with ZipFile(archive_file, "x", compression=ZIP_STORED) as archive:
            archive.write(payload, payload.name)
            archive.writestr("immagine.json", json.dumps(manifest, indent=2) + "\n")
            archive.write(PROJECT / "scripts/Prepara-OS-AI-ex.ps1", "Prepara-OS-AI-ex.ps1")
            archive.write(PROJECT / "RELEASE.md", "LEGGIMI.md")
            for license_file in sorted((PROJECT / "third-party").iterdir()):
                archive.write(license_file, f"third-party/{license_file.name}")
        if archive_file.stat().st_size >= 2 ** 31:
            raise ValueError("Archive exceeds the GitHub release asset limit")
        if output.exists():
            raise FileExistsError(output)
        archive_file.rename(output)
    print(f"{sha256(output)}  {output.name}")


if __name__ == "__main__":
    main()
