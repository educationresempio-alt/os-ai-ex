#!/usr/bin/env python3
"""Write a verified OS AI ex image to its unpartitioned Windows USB target."""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
from pathlib import Path
import subprocess
import sys

CHUNK = 4 * 1024 * 1024
FIRST_BLOCK = 4096


def verify_target(number, image_size):
    command = f"Get-Disk -Number {number} -ErrorAction Stop | Select-Object " \
        "FriendlyName,BusType,PartitionStyle,Size,IsBoot,IsSystem,IsReadOnly | ConvertTo-Json -Compress"
    output = subprocess.check_output(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command], text=True
    )
    disk = json.loads(output)
    if not (
        disk["FriendlyName"] == "JMicron Tech"
        and disk["BusType"] == "USB"
        and disk["PartitionStyle"] == "RAW"
        and not disk["IsBoot"]
        and not disk["IsSystem"]
        and not disk["IsReadOnly"]
        and disk["Size"] == image_size == 14_403_239_936
    ):
        raise ValueError("Il disco non corrisponde all'Optane USB RAW selezionata.")


def open_device(number):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = (
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE
    )
    kernel.CreateFileW.restype = wintypes.HANDLE
    handle = kernel.CreateFileW(rf"\\.\PhysicalDrive{number}", 0xC0000000, 3, None, 3, 0, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    return kernel, wintypes.HANDLE(handle)


def seek(kernel, handle, offset):
    if not kernel.SetFilePointerEx(handle, ctypes.c_longlong(offset), None, 0):
        raise ctypes.WinError(ctypes.get_last_error())


def write(kernel, handle, data):
    count = wintypes.DWORD()
    if not kernel.WriteFile(handle, data, len(data), ctypes.byref(count), None):
        raise ctypes.WinError(ctypes.get_last_error())
    if count.value != len(data):
        raise OSError("Scrittura parziale sul disco USB.")


def verify_device_length(kernel, handle, size):
    length = ctypes.c_longlong()
    returned = wintypes.DWORD()
    if not kernel.DeviceIoControl(
        handle, 0x0007405C, None, 0, ctypes.byref(length),
        ctypes.sizeof(length), ctypes.byref(returned), None
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    if length.value != size:
        raise OSError("La dimensione del dispositivo è cambiata.")


def write_image(number, image, size, expected):
    kernel, handle = open_device(number)
    try:
        verify_device_length(kernel, handle, size)
        # Scrive la tabella delle partizioni per ultima.
        with image.open("rb") as source:
            header = source.read(FIRST_BLOCK)
            seek(kernel, handle, FIRST_BLOCK)
            offset = FIRST_BLOCK
            while data := source.read(CHUNK):
                write(kernel, handle, data)
                if offset // (1 << 30) != (offset + len(data)) // (1 << 30):
                    print(f"Scrittura: {(offset + len(data)) / (1 << 30):.0f} GiB", flush=True)
                offset += len(data)
        seek(kernel, handle, 0)
        write(kernel, handle, header)
        if not kernel.FlushFileBuffers(handle):
            raise ctypes.WinError(ctypes.get_last_error())

        print("Verifica completa rileggendo l'unità USB.", flush=True)
        seek(kernel, handle, 0)
        digest = hashlib.sha256()
        buffer = ctypes.create_string_buffer(CHUNK)
        count = wintypes.DWORD()
        remaining = size
        while remaining:
            length = min(CHUNK, remaining)
            if not kernel.ReadFile(handle, buffer, length, ctypes.byref(count), None):
                raise ctypes.WinError(ctypes.get_last_error())
            if count.value != length:
                raise OSError("Lettura parziale dal disco USB.")
            digest.update(memoryview(buffer).cast("B")[:length])
            remaining -= length
        if digest.hexdigest() != expected:
            raise OSError("Il checksum dell'unità USB è diverso da quello dell'immagine.")
        kernel.DeviceIoControl(handle, 0x00070140, None, 0, None, 0, ctypes.byref(count), None)
        print(f"USB verificata. SHA-256 {expected}", flush=True)
    finally:
        kernel.CloseHandle(handle)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--disk", type=int, required=True)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--erase-optane", action="store_true", required=True)
    args = parser.parse_args()
    if sys.platform != "win32" or not ctypes.windll.shell32.IsUserAnAdmin():
        parser.error("Serve un processo Windows con privilegi di amministratore.")
    if args.disk < 0:
        parser.error("Numero disco non valido.")
    image = args.image.resolve(strict=True)
    metadata = json.loads(image.with_suffix(".json").read_text())
    size = image.stat().st_size
    verify_target(args.disk, size)
    if size != metadata["image_bytes"]:
        raise ValueError("Dimensione dell'immagine diversa dal manifest.")
    with image.open("rb") as source:
        actual = hashlib.file_digest(source, "sha256").hexdigest()
    if actual != metadata["sha256"]:
        raise ValueError("Checksum dell'immagine diverso dal manifest.")
    verify_target(args.disk, size)
    write_image(args.disk, image, size, actual)


if __name__ == "__main__":
    main()
