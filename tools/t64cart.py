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
    "channels-fast": "T64Loader_Channels_C128.bin",
}
HEADER = struct.Struct("<32sHHH2x24s")
ENTRY = struct.Struct("<BBHH2xI4x16s")
BANK = 8192
LIMIT = 128 * BANK
TAG = b"MDX2MIR1"
INDEX = struct.Struct("<16sBBHHBB")
CHANNELS = ("channels", "channels-fast")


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


def disk_entries(path):
    """Walk the normal DOS data chains. REL index sectors are not payload."""
    size = path.stat().st_size
    d81 = path.suffix.lower() == ".d81"
    choices = ([40]*80,) if d81 else tuple(
        [21]*17 + [19]*7 + [18]*6 + [17]*(n-30) for n in range(35, 43))
    tracks = next((g for g in choices if size in (sum(g)*256, sum(g)*257)), None)
    if tracks is None:
        raise ValueError(f"{path.name}: unsupported disk geometry or truncated image")
    raw = path.read_bytes()
    if len(raw) != size:
        raise ValueError("disk changed during read")
    errors = raw[sum(tracks)*256:]
    offsets = [sum(tracks[:i]) for i in range(len(tracks))]
    occupied = {(40, 0), (40, 1), (40, 2)} if d81 else {(18, 0)}

    def chain(track, sector):
        if not track:
            raise ValueError("missing first sector")
        while track:
            if not 1 <= track <= len(tracks) or sector >= tracks[track-1]:
                raise ValueError(f"invalid sector {track}/{sector}")
            if (track, sector) in occupied:
                raise ValueError(f"loop, cross-link or reserved sector at {track}/{sector}")
            occupied.add((track, sector))
            i = offsets[track-1] + sector
            if errors and errors[i] != 1:
                raise ValueError(f"disk error {errors[i]} at {track}/{sector}")
            block = raw[256*i:256*i+256]
            yield block
            track, sector = block[:2]

    sectors = list(chain(40, 3) if d81 else chain(18, 1))
    for block in sectors:
        for i in range(0, 256, 32):
            item = block[i:i+32]
            flags = item[2]
            kind = flags & 7
            if kind == 0:
                continue
            field = item[5:21].rstrip(b"\xa0 ")
            name = bytes(c-128 if 193 <= c <= 218 else c for c in field).decode("ascii")
            if not flags & 128 or kind not in (1, 2, 4):
                raise ValueError(f"{name!r}: unclosed or unsupported DOS type 0x{flags:02X}")
            record = item[23] if kind == 4 else 0
            if kind == 4 and not 1 <= record <= 254:
                raise ValueError(f"{name}: invalid REL record length {record}")
            data = bytearray()
            for sector in chain(item[3], item[4]):
                if not sector[0] and not sector[1]:
                    raise ValueError(f"{name}: invalid final sector length")
                end = 256 if sector[0] else sector[1]+1
                data.extend(sector[2:end])
            yield name, name, bytes(data), kind == 2, record


def folder_entries(folder):
    for path in sorted(folder.iterdir(), key=lambda p: p.name.casefold()):
        ext = path.suffix.lower()
        if not path.is_file() or ext not in (".prg", ".seq", ".rel"):
            continue
        if path.is_symlink():
            raise ValueError(f"{path}: symlinks are not supported")
        name, record = path.stem, 0
        if ext == ".rel":
            name, _, number = name.rpartition(".")
            if not name or not re.fullmatch("[0-9]{1,3}", number) or not 1 <= int(number) <= 254:
                raise ValueError(f"{path.name}: use NAME.80.rel with record size 1..254")
            record = int(number)
        if path.stat().st_size > 65538:
            raise ValueError(f"{path.name}: file too large")
        yield path.name, name, path.read_bytes(), ext == ".prg", record


def collect(folder, profile):
    files = []
    seen = set()
    if folder.is_dir():
        entries = folder_entries(folder)
    elif folder.is_file() and folder.suffix.lower() in (".d64", ".d81"):
        entries = disk_entries(folder)
    else:
        raise ValueError("expected a directory, D64 or D81 image")
    for label, name, data, prg, record in entries:
        if len(files) >= 254:
            raise ValueError("the channel directory holds at most 254 files")
        key = encoded(name, 16)
        if key in seen:
            raise ValueError(f"{label}: duplicate name after PETSCII normalization")
        seen.add(key)
        if prg:
            start, data = int.from_bytes(data[:2], "little"), data[2:]
            if start < 0x400:
                raise ValueError(f"{label}: load below $0400 risks overwriting the loader")
        else:
            if profile not in CHANNELS:
                raise ValueError(f"{label}: use --profile channels or channels-fast for SEQ or REL")
            start = 0
        if len(data) < 2 or start + len(data) > 65536 or (not prg and len(data) > 65535):
            raise ValueError(f"{label}: need at least two payload bytes and no address wrap")
        if record and len(data) % record:
            raise ValueError(f"{label}: partial final record")
        if key.startswith(b"!"):
            if not prg or not re.match(rb"![0-9A-F]{4}", key):
                raise ValueError(f"{label}: ! is reserved for !HHHH PRG autostart")
            pc = int(key[1:5], 16)
            if not start <= pc < start + len(data):
                raise ValueError(f"{label}: autostart target outside payload")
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


def aligned_image(loader, files, title):
    """Native Magic Desk index. Slot zero is the catalogue and boot descriptor."""
    if loader[-8:] != TAG or len(loader) != 2048:
        raise ValueError("expected the matching MDX2MIR1 channel loader")
    n = len(files) + 1
    if n > 255 or len(loader) + n * INDEX.size > BANK:
        raise ValueError("maximum 254 user entries")
    launch = int(files[0].name[1:5], 16) if files[0].name.startswith(b"!") else 0
    directory = bytearray(n * INDEX.size)
    data = bytearray()

    def place(slot, f):
        absolute = len(loader) + len(directory) + len(data)
        pad = -absolute % 256
        data.extend(b"\xff" * pad)
        absolute += pad
        if absolute % BANK == 0:
            data.extend(loader[:256])
            absolute += 256
        if absolute >= LIMIT:
            raise ValueError("directory, alignment and data exceed 1 MiB")
        bank, within = divmod(absolute, BANK)
        INDEX.pack_into(directory, slot*INDEX.size, f.name.ljust(16), 254 if f.prg else 0,
                        f.record, f.start, len(f.data), bank, 0x80 + within//256)
        # No trailing mirror until another byte actually needs the next bank.
        payload = memoryview(f.data)
        while payload:
            chunk = BANK - absolute % BANK
            data.extend(payload[:chunk])
            payload = payload[chunk:]
            if payload:
                absolute += chunk + 256
                if absolute >= LIMIT:
                    raise ValueError("directory, alignment and data exceed 1 MiB")
                data.extend(loader[:256])

    # Keep logical order stable. The last file pays no trailing alignment.
    entries = [File(b"$", 0x0801, catalogue(files, title))] + files
    last = max(range(n), key=lambda i: -len(entries[i].data) % 256)
    for i, f in enumerate(entries):
        if i != last:
            place(i, f)
    place(last, entries[last])
    struct.pack_into("<BH", directory, 0, n, launch)
    return bytes(directory + data)


def cartridge(prefix, image):
    # Magic Desk hardware ID 19. Big-endian CRT fields, 8 KiB ROM chips.
    data = prefix + image
    if len(data) > LIMIT:
        raise ValueError("combined data exceeds 1 MiB")
    size = max(65536, 1 << (len(data)-1).bit_length())
    if prefix[-8:] == TAG:
        data = bytearray(data.ljust(size, b"\xff"))
        for base in range(BANK, size, BANK):
            data[base:base+256] = prefix[:256]
    else:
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


def build(folder, base, profile="compact", title="T64LOADER", force=False, max_channels=None):
    if max_channels is not None and (profile not in CHANNELS or max_channels not in range(1, 11)):
        raise ValueError("--max-channels needs a channels profile and a limit of 1 through 10")
    loader = read_loader(profile, max_channels)
    if loader[4:9] != b"\xc3\xc2\xcd80" or len(loader) % 256:
        raise ValueError("invalid loader prefix")
    files = collect(folder, profile)
    slots = 254 if profile in CHANNELS else (BANK - len(loader) - 64) // 32
    if len(files) > slots:
        raise ValueError(f"{profile}: directory has {len(files)} entries, maximum {slots}")
    if len(files) > 63:
        print("Warning: more than 63 entries exceeds legacy C64S limits.", file=sys.stderr)
    label = encoded(title, 24)
    image = tape(files, label)
    body = aligned_image(loader, files, label) if profile in CHANNELS else image
    if len(body) + len(loader) > LIMIT:
        raise ValueError("loader and data exceed 1 MiB")
    t64, crt = (Path(str(base) + suffix) for suffix in (".t64", ".crt"))
    for output in (t64, crt):
        if output.is_symlink() or (output.exists() and (not force or not output.is_file())):
            raise ValueError(f"refusing to overwrite {output} (use --force for regular files)")
    base.parent.mkdir(parents=True, exist_ok=True)
    write(t64, image, force)
    saved = t64.read_bytes()
    if saved != image:
        raise ValueError("T64 readback mismatch")
    write(crt, cartridge(loader, body), force)
    return files, t64, crt


def read_loader(profile, max_channels=None):
    if max_channels is not None and max_channels < 10:
        index = 9 * CHANNELS.index(profile) + max_channels - 1
        data = (ROOT / "bin" / "ChannelLimits.bin").read_bytes()
        return data[index*2048:(index+1)*2048]
    return (ROOT / "bin" / LOADERS[profile]).read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="directory, .d64 or .d81")
    parser.add_argument("-o", "--output", type=Path, help="output stem without extension")
    parser.add_argument("--profile", choices=LOADERS, help="default: channels for disks, compact for folders")
    parser.add_argument("--max-channels", type=int, choices=range(1, 11),
                        help="KERNAL file-table slots available to channels profiles (default 10)")
    parser.add_argument("--title", default="T64LOADER", help="up to 24 PETSCII characters")
    parser.add_argument("--force", action="store_true", help="replace existing .t64 and .crt")
    args = parser.parse_args()
    folder = args.input.resolve()
    disk = folder.is_file()
    base = args.output or (folder.with_suffix("") if disk else folder)
    profile = args.profile or ("channels" if disk else "compact")
    try:
        files, t64, crt = build(folder, base, profile, args.title, args.force, args.max_channels)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    for f in files:
        print(f"{f.name.decode():16}  {len(f.data):5} bytes  " +
              (f"PRG ${f.start:04X}" if f.prg else f"REL {f.record}" if f.record else "SEQ"))
    print(f"{t64} ({t64.stat().st_size} bytes)\n{crt} ({crt.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
