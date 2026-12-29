#!/usr/bin/env python3
"""Build a VICE T64, then a bank-zero Magic Desk cartridge. Python 3.10+."""
import argparse
import os
from pathlib import Path
import re
import struct
import sys
import tempfile
from dataclasses import dataclass

ROOT = Path(__file__).resolve().parents[1]
LOADERS = {
    "compact": "T64Loader_V6_512_Bank00.bin",
    "full": "T64Loader_V6_Full_Bank00.bin",
    "standard": "T64Loader_V6.bin",
    "fast": "T64Loader_V6_C128.bin",
    "channels": "T64Loader_Channels.bin",
}
HEADER = struct.Struct("<32sHHH2x24s")
ENTRY = struct.Struct("<BBHH2xI4x16s")
BANK = 8192
LIMIT = 128 * BANK
TAG = b"T64REL01"
RESIDENT = (0xC000, 0xC800)


@dataclass(frozen=True)
class File:
    name: bytes
    start: int
    data: bytes
    prg: bool = True
    record: int = 0


def encoded(text, width):
    # Portable subset shared by ASCII and uppercase PETSCII.
    if not text.isascii() or not re.fullmatch(r"[A-Z0-9!#%&'()+./;= @-]+", text.upper()):
        raise ValueError(f"{text!r}: unsupported PETSCII or reserved filename character")
    if text.strip() != text or len(text) > width:
        raise ValueError(f"{text!r}: no outer spaces, maximum {width} characters")
    return text.upper().encode("ascii")


def collect(folder, profile):
    files = []
    seen = set()
    for path in sorted(folder.iterdir(), key=lambda p: p.name.casefold()):
        ext = path.suffix.lower()
        if not path.is_file() or ext not in (".prg", ".seq", ".rel"):
            continue
        if path.is_symlink():
            raise ValueError(f"{path}: symlinks are not supported")
        if len(files) >= 238:
            raise ValueError("the largest V6 directory holds 238 files")
        name, record = path.stem, 0
        if ext == ".rel":
            name, _, number = name.rpartition(".")
            if not name or not re.fullmatch("[0-9]{1,3}", number) or not 1 <= int(number) <= 254:
                raise ValueError(f"{path.name}: use NAME.80.rel with record size 1..254")
            record = int(number)
        key = encoded(name, 16)
        if key in seen:
            raise ValueError(f"{path.name}: duplicate after uppercasing and removing suffixes")
        seen.add(key)
        if path.stat().st_size > 65538:
            raise ValueError(f"{path.name}: file too large")
        data = path.read_bytes()
        prg = ext == ".prg"
        if prg:
            start, data = int.from_bytes(data[:2], "little"), data[2:]
            if start < 0x400:
                raise ValueError(f"{path.name}: load below $0400 risks overwriting the loader")
            if profile == "channels" and start < RESIDENT[1] and start + len(data) > RESIDENT[0]:
                raise ValueError(f"{path.name}: overlaps channel code at $C000-$C7FF")
        else:
            if profile != "channels":
                raise ValueError(f"{path.name}: use --profile channels for SEQ or REL")
            start = 0
        if len(data) < 2 or start + len(data) > 65536 or (not prg and len(data) > 65535):
            raise ValueError(f"{path.name}: need at least two payload bytes and no address wrap")
        if record and len(data) % record:
            raise ValueError(f"{path.name}: partial final record")
        if key.startswith(b"!"):
            if not prg or not re.match(rb"![0-9A-F]{4}", key):
                raise ValueError(f"{path.name}: ! is reserved for !HHHH PRG autostart")
            pc = int(key[1:5], 16)
            if not start <= pc < start + len(data):
                raise ValueError(f"{path.name}: autostart target outside payload")
        files.append(File(key, start, data, prg, record))
    if not files:
        raise ValueError("no input files found (use .prg with a two-byte load address)")
    if sum(f.name.startswith(b"!") for f in files) > 1:
        raise ValueError("only one !HHHH autostart entry is allowed")
    # Keep shorter prefixes first so V6 can reach each complete name.
    return sorted(files, key=lambda f: (not f.name.startswith(b"!"), f.name))


def tape(files, title):
    # VICE manual section 17.2. Only type-1 entries. No holes or PRG headers.
    n = len(files)
    buf = bytearray(HEADER.pack(b"C64S tape image file", 0x101, n, n, title.ljust(24)))
    buf.extend(bytes(n * ENTRY.size))
    for i, f in enumerate(files):
        ENTRY.pack_into(buf, 64 + 32*i, 1, 0x82 if f.prg else 0x81, f.start,
                        (f.start + len(f.data)) & 65535, len(buf), f.name.ljust(16))
        buf.extend(f.data)
    return bytes(buf)


def catalogue(files, title):
    """Linked BASIC lines for LOAD "$",8 and OPEN ...,8,0,"$"."""
    data = bytearray()

    def line(number, text):
        following = 0x0801 + len(data) + 5 + len(text)
        data.extend(struct.pack("<HH", following, number) + text + b"\0")

    line(0, b'\x12"' + title[:16].ljust(16) + b'" 00 2A')
    for f in files:
        kind = b"PRG" if f.prg else b"REL" if f.record else b"SEQ"
        blocks = (len(f.data) + (2 if f.prg else 0) + 253) // 254
        line(blocks, (b'"' + f.name + b'"').ljust(19) + kind)
    line(0, b"BLOCKS FREE.")
    return bytes(data) + b"\0\0"


def cartridge(prefix, image):
    # Magic Desk hardware ID 19. Big-endian CRT fields, 8 KiB ROM chips.
    data = prefix + image
    if len(data) > LIMIT:
        raise ValueError("combined data exceeds 1 MiB")
    size = max(65536, 1 << (len(data)-1).bit_length())
    data = data.ljust(size, b"\xff")
    out = bytearray(struct.pack(">16sIHHBB6x32s", b"C64 CARTRIDGE   ", 64,
                                0x100, 19, 0, 1, b"Magic Desk"))
    for offset in range(0, size, BANK):
        out.extend(struct.pack(">4sIHHHH", b"CHIP", 16+BANK, 0, offset//BANK, 0x8000, BANK))
        out.extend(data[offset:offset+BANK])
    return bytes(out)


def write(path, content, force):
    if not force:
        with path.open("xb") as stream:
            stream.write(content)
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(content)
    try:
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def build(folder, base, profile="compact", title="T64LOADER", force=False):
    if not folder.is_dir():
        raise ValueError(f"not an input directory: {folder}")
    loader = read_loader(profile)
    if loader[4:9] != b"\xc3\xc2\xcd80" or len(loader) % 256:
        raise ValueError("invalid loader prefix")
    files = collect(folder, profile)
    slots = (BANK - len(loader) - 64) // 32
    if len(files) > slots:
        raise ValueError(f"{profile}: directory has {len(files)} entries, maximum {slots}")
    if len(files) > 63:
        print("Warning: more than 63 entries exceeds legacy C64S limits.", file=sys.stderr)
    label = encoded(title, 24)
    image = tape(files, label)
    extra = b""
    if profile == "channels":
        if loader[-256:-248] != TAG or slots > 200:
            raise ValueError("channel loader metadata page missing or incompatible")
        extra = catalogue(files, label)
        directory = ENTRY.pack(1, 0x82, 0x0801, 0x0801 + len(extra), len(image), b"$".ljust(16))
        loader = loader[:-248] + bytes(f.record for f in files).ljust(216, b"\0") + directory
    if len(image) + len(loader) + len(extra) > LIMIT:
        raise ValueError("loader and T64 exceed 1 MiB")
    t64, crt = (Path(str(base) + suffix) for suffix in (".t64", ".crt"))
    for output in (t64, crt):
        if output.is_symlink() or (output.exists() and (not force or not output.is_file())):
            raise ValueError(f"refusing to overwrite {output} (use --force for regular files)")
    base.parent.mkdir(parents=True, exist_ok=True)
    write(t64, image, force)
    saved = t64.read_bytes()
    if saved != image:
        raise ValueError("T64 readback mismatch")
    write(crt, cartridge(loader, saved + extra), force)
    return files, t64, crt


def read_loader(profile):
    return (ROOT / "bin" / LOADERS[profile]).read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory of .prg files")
    parser.add_argument("-o", "--output", type=Path, help="output stem without extension")
    parser.add_argument("--profile", choices=LOADERS, default="compact")
    parser.add_argument("--title", default="T64LOADER", help="up to 24 PETSCII characters")
    parser.add_argument("--force", action="store_true", help="replace existing .t64 and .crt")
    args = parser.parse_args()
    folder = args.directory.resolve()
    try:
        files, t64, crt = build(folder, args.output or folder, args.profile, args.title, args.force)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    for f in files:
        print(f"{f.name.decode():16}  {len(f.data):5} bytes  " +
              (f"PRG ${f.start:04X}" if f.prg else f"REL {f.record}" if f.record else "SEQ"))
    print(f"{t64} ({t64.stat().st_size} bytes)\n{crt} ({crt.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
