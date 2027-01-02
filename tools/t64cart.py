#!/usr/bin/env python3
"""Build T64, Magic Desk CRT and raw bank segments. Python 3.10+."""
import argparse
import base64
import json
import zlib
from functools import lru_cache
import os
from pathlib import Path
import re
import struct
import sys
import tempfile
from dataclasses import dataclass

ROOT = Path(__file__).resolve().parents[1]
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
            name = bytes(c-128 if 193 <= c <= 218 else c for c in field).decode("latin-1")
            if not flags & 128 or kind not in (1, 2, 4):
                raise ValueError(f"{name!r}: unclosed or unsupported DOS type 0x{flags:02X}")
            # Empty DOS entries may have a zero start link and no allocated blocks.
            if item[3:5] == b"\0\0" and item[30:32] == b"\0\0":
                yield name, name, b"", kind == 2, 0
                continue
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
    for path in sorted(folder.iterdir(), key=lambda p: (p.name.casefold(), p.name)):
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


def tape_entries(path):
    """VICE section 17.2, normal type-1 PRG and SEQ records."""
    raw = path.read_bytes()
    if len(raw) < HEADER.size:
        raise ValueError("truncated T64 header")
    sig, version, count, used, _ = HEADER.unpack_from(raw)
    if not sig.upper().startswith((b"C64 TAPE", b"C64S TAPE", b"C64S IMAGE")):
        raise ValueError("invalid T64 signature")
    floor = HEADER.size + count * ENTRY.size
    if version not in (0x100,0x101,0x200) or used > count or floor > len(raw):
        raise ValueError("invalid T64 version or directory size")
    records = []
    for i in range(count):
        kind, cbm, start, end, offset, name = ENTRY.unpack_from(raw, HEADER.size+i*ENTRY.size)
        if not kind:
            continue
        if kind != 1 or cbm not in (1, 2, 0x81, 0x82):
            raise ValueError(f"T64 slot {i+1} requires a normal PRG or SEQ")
        # Preserve non-ASCII bytes for per-entry validation after structural checks.
        label = name.rstrip(b" \xa0\x00").decode("latin-1")
        if start == end and not offset:
            yield label, label, b"", (cbm & 7) == 2, 0
            continue
        records.append((offset, start, end, label, (cbm & 7) == 2))
    # Empty entries can share the starting offset of the next real file.
    # Check bounds in physical order, but yield in the original tape directory order.
    order = sorted(range(len(records)), key=lambda i: (records[i][0], records[i][1] != records[i][2]))
    boundaries = [len(raw)] * len(records)
    for i, next_i in zip(order, order[1:]):
        boundaries[i] = records[next_i][0]
    for (offset, start, end, label, prg), boundary in zip(records, boundaries):
        length = (end or (65536 if start else 0)) - start
        if end == 0xc3c6 and length > boundary-offset:
            length = boundary-offset
        if offset < floor or boundary > len(raw) or length < 0 or offset+length > boundary:
            raise ValueError(f"{label}: invalid or overlapping T64 data")
        data = raw[offset:offset+length]
        yield label, label, (struct.pack("<H", start)+data if prg else data), prg, 0


def collect(folder, profile, ignore_warnings=False, skipped=None):
    files = []
    seen = set()
    if folder.is_dir():
        entries = folder_entries(folder)
    elif folder.is_file() and folder.suffix.lower() in (".d64", ".d81"):
        entries = disk_entries(folder)
    elif folder.is_file() and folder.suffix.lower() == ".t64":
        entries = tape_entries(folder)
    else:
        raise ValueError("expected a directory, T64, D64 or D81 image")
    omitted = 0
    for label, name, data, prg, record in entries:
        start = 0
        if prg:
            start, data = int.from_bytes(data[:2], "little"), data[2:]
        if start + len(data) > 65536 or (not prg and len(data) > 65535):
            raise ValueError(f"{label!r}: file too large or address wrap")
        reason = None
        try:
            key = encoded(name, 16)
        except ValueError:
            reason = "filename cannot be represented in 1-16 portable PETSCII characters"
        if reason is None:
            if len(data) < 2:
                reason = "fewer than two payload bytes"
            elif prg and start < 0x400:
                reason = f"load address ${start:04X} below $0400 risks overwriting the loader"
            elif key.startswith(b"!") and (not prg or not re.match(rb"![0-9A-F]{4}", key)):
                reason = "! is reserved for !HHHH PRG autostart"
            elif key in seen:
                reason = "duplicate name after PETSCII normalization (kept first valid entry)"
        if reason:
            message = f"{ascii(label)}: {reason}"
            if not ignore_warnings:
                raise ValueError(message)
            omitted += 1
            if skipped is not None:
                skipped.append(message)
            continue
        if len(files) >= 254:
            raise ValueError("the channel directory holds at most 254 files")
        if not prg and profile not in CHANNELS:
            raise ValueError(f"{label}: use --profile channels or channels-fast for SEQ or REL")
        if record and len(data) % record:
            raise ValueError(f"{label}: partial final record")
        if key.startswith(b"!"):
            pc = int(key[1:5], 16)
            if not start <= pc < start + len(data):
                raise ValueError(f"{label}: autostart target outside payload")
        seen.add(key)
        files.append(File(key, start, data, prg, record))
    if not files and omitted:
        raise ValueError(f"All {omitted} entries were skipped. No usable files remain.")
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


def aligned_image(loader, files, title, start_bank=0, pc=None):
    """Native Magic Desk index. Slot zero is the catalogue and boot descriptor."""
    if loader[-8:] != TAG or len(loader) not in (2048, 2304, 2560):
        raise ValueError("expected the matching MDX2MIR1 channel loader")
    n = len(files) + 1
    if n > 255 or len(loader) + n * INDEX.size > BANK:
        raise ValueError("maximum 254 user entries")
    launch = int(files[0].name[1:5], 16) if files[0].name.startswith(b"!") else 0
    if pc is not None:
        launch = pc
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
        if absolute + start_bank*BANK >= LIMIT:
            raise ValueError("directory, alignment and data exceed 1 MiB")
        bank, within = divmod(absolute, BANK)
        INDEX.pack_into(directory, slot*INDEX.size, f.name.ljust(16), 254 if f.prg else 0,
                        f.record, f.start, len(f.data), bank+start_bank, 0x80 + within//256)
        # No trailing mirror until another byte actually needs the next bank.
        payload = memoryview(f.data)
        while payload:
            chunk = BANK - absolute % BANK
            data.extend(payload[:chunk])
            payload = payload[chunk:]
            if payload:
                absolute += chunk + 256
                if absolute + start_bank*BANK >= LIMIT:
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


def rom_segment(prefix, image):
    data = prefix + image
    if len(data) > LIMIT:
        raise ValueError("combined data exceeds 1 MiB")
    return data.ljust((len(data)+BANK-1)//BANK*BANK, b"\xff")


def launcher(bank):
    # Both vectors start the chosen cold entry. Switch from the future loader area at $033C, then JMP ($8000).
    header = struct.pack("<HH5s", 0x8009, 0x8009, b"\xc3\xc2\xcd80")
    switch = bytes([0xa9, bank, 0x8d, 0, 0xde, 0x6c, 0, 0x80])
    copy = bytes.fromhex("78 a2 07 bd 18 80 9d 3c 03 ca 10 f7 4c 3c 03")
    return header + copy + switch


def cartridge(prefix, image, start_bank=0, size=None, title=b"Magic Desk"):
    segment = rom_segment(prefix, image)
    end = start_bank*BANK + len(segment)
    capacity = size or max(65536, 1 << (end-1).bit_length())
    if not 0 <= start_bank <= 127 or end > capacity or capacity not in SIZES:
        raise ValueError("cartridge exceeds selected capacity or 1 MiB")
    data = bytearray(b"\xff" * capacity)
    if start_bank:
        boot = launcher(start_bank)
        data[:len(boot)] = boot
    data[start_bank*BANK:end] = segment
    if prefix[-8:] == TAG:
        for base in range(end, capacity, BANK):
            data[base:base+256] = prefix[:256]
    out = bytearray(struct.pack(">16sIHHBB6x32s", b"C64 CARTRIDGE   ", 64,
                                0x100, 19, 0, 1, title))
    for offset in range(0, capacity, BANK):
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


SIZES = tuple(65536 << i for i in range(5))
FEATURES = ("c128_fast", "flicker", "color_ram", "second_address", "directory", "drive8_fallback")
DEFAULTS = dict(compact=0, standard=0, fast=1, full=31, channels=16, **{"channels-fast": 17})


@lru_cache(maxsize=1)
def templates():
    packed = (ROOT / "bin/templates.dat").read_bytes()
    return json.loads(zlib.decompress(packed))


def validate_ram(start, length, mdx):
    end = start + length
    if not (0x033c <= start and end <= 0x0400 or 0x0800 <= start and end <= 0x8000
            or 0xc000 <= start and end <= 0xd000):
        raise ValueError("Fit the loader in $033C–$03FF, $0800–$7FFF or $C000–$CFFF.")
    if mdx and (start & 255) > 226:
        raise ValueError("MDX entry stubs cross a page. Use a start ending in $00–$E2.")


def version_label(profile, fallback, disk_first=None):
    family = "V7" if profile in CHANNELS else "V6"
    if fallback and disk_first:
        return family + ".2  ·  Disk first"
    return family + (".1 compatible  ·  Drive 8 fallback" if fallback else ".0 compatible  ·  Fallback off")


def configure(profile, max_channels=None, start_bank=0, pc=None, ram_start=0x033c, disk_first=None, **options):
    if profile not in DEFAULTS or not 0 <= start_bank <= 127:
        raise ValueError("unknown profile or start bank outside 0..127")
    mdx = profile in CHANNELS
    if max_channels is not None and (not mdx or max_channels not in range(1, 11)):
        raise ValueError("--max-channels needs a channels profile and a limit of 1 through 10")
    mask = DEFAULTS[profile]
    for name, value in options.items():
        bit = 1 << FEATURES.index(name)
        if value is not None:
            mask = mask | bit if value else mask & ~bit
    if disk_first:
        if options.get("drive8_fallback") is False:
            raise ValueError("Disk-first files require drive 8 fallback.")
        mask |= 96
    family = "mdx" if mdx else ("standard" if profile == "fast" else profile)
    key = f"{family}-{mask}-{int(bool(start_bank))}"
    raw, ram, banks, slots, auto, words, dispatch = templates()[key]
    prefix = bytearray(base64.b64decode(raw))
    for pos in banks:
        if prefix[pos] != 1:
            raise ValueError("bank template mismatch")
        prefix[pos] = start_bank
    if mdx:
        delta = (max_channels or 10) - 10
        for pos, stride in slots:
            prefix[pos] += stride * delta
        ram += 4 * delta
    validate_ram(ram_start, ram, mdx)
    for lo, hi in words:
        value = (prefix[lo] | prefix[hi]<<8) + ram_start - 0x033c
        prefix[lo], prefix[hi] = value & 255, value >> 8
    for pos in dispatch:
        value = struct.unpack_from("<H", prefix, pos)[0] + 0x3c - (ram_start & 255)
        struct.pack_into("<H", prefix, pos, value)
    if not mdx and pc is not None:
        # Bypass !HHHH parsing. Keep the original PRG name in the archive.
        check, target, launch = auto
        launch += ram_start - 0x033c
        jump = bytes.fromhex("a0 00 84 b7 a9 01 85 b9 4c") + struct.pack("<H", launch)
        if prefix[check] != 0xad or prefix[target-1:target+2] != b"\x4c\xff\xff":
            raise ValueError("autostart template mismatch")
        prefix[check:check+len(jump)] = jump
        struct.pack_into("<H", prefix, target, pc)
    if prefix[4:9] != b"\xc3\xc2\xcd80" or len(prefix) % 256:
        raise ValueError("invalid loader prefix")
    return bytes(prefix), ram, mask


def read_loader(profile, max_channels=None, **options):
    return configure(profile, max_channels, **options)[0]


def number(value):
    value = value.strip()
    if value.startswith("$"):
        return int(value[1:], 16)
    if value.lower().startswith("0x") or re.search("[a-fA-F]", value):
        return int(value, 16)
    return int(value, 10)


def capacity(value):
    match = re.fullmatch(r"(\d+)([km]?)(?:ib|b)?", value.lower())
    if not match:
        raise ValueError("invalid cartridge size")
    n, unit = match.groups()
    total = int(n) * (1024**2 if unit == "m" else 1024)
    if total not in SIZES:
        raise ValueError("choose 64, 128, 256, 512 or 1024 KiB")
    return total


def basic_sys(file):
    """Suggest a literal JMP target from linked, tokenized C64 BASIC lines."""
    if not file.prg or file.start != 0x0801:
        return None
    data = file.data
    offset = 0
    while offset + 4 < len(data):
        link = int.from_bytes(data[offset:offset+2], "little")
        if not link:
            break
        following = link - file.start
        if not offset + 5 <= following <= len(data):
            break
        line = data[offset+4:following-1]
        if data[following-1] or 0 in line:
            break
        quoted = in_data = False
        for i, token in enumerate(line):
            if token == 0x22:
                quoted = not quoted
            elif quoted:
                continue
            elif token == 0x3a:
                in_data = False
            elif in_data:
                continue
            elif token == 0x83:  # DATA
                in_data = True
            elif token == 0x8f:  # REM
                break
            elif token == 0x9e:  # SYS. Do not evaluate BASIC expressions.
                operand = line[i+1:].split(b":", 1)[0].strip(b" ")
                if operand.startswith(b"(") and operand.endswith(b")"):
                    operand = operand[1:-1].strip(b" ")
                if operand.isdigit() and len(operand) <= 5:
                    pc = int(operand)
                    if file.start <= pc < file.start + len(data):
                        return pc
        offset = following
    return None


def choose_start(files, spec):
    if spec is None:
        return None
    name, sep, address = spec.rpartition(":")
    if not sep:
        name = spec
    key = encoded(name, 20)
    match = next((f for f in files if f.name == key), None)
    if match is None and key.endswith(b".PRG"):
        match = next((f for f in files if f.name == key[:-4]), None)
    if match is None or not match.prg:
        raise ValueError("autostart must name an input PRG")
    pc = number(address) if sep else match.start
    if not match.start <= pc < match.start + len(match.data):
        raise ValueError("autostart address outside selected PRG")
    files.remove(match)
    files.insert(0, match)
    return pc


def menu_choices(files):
    choices = []
    for f in files:
        if not f.prg:
            continue
        if f.name.startswith(b"!"):
            pc, source = int(f.name[1:5], 16), "!HHHH"
        else:
            pc = basic_sys(f)
            source = "SYS" if pc is not None else "Load"
        choices.append((f, pc or f.start, source))
        if len(choices) == 7:
            break
    return choices


def loader_menu(files, label, addresses=None):
    """Match src/menu.asm. Store screen codes and colours in separate 1 KiB blocks."""
    choices = menu_choices(files)
    if not choices:
        raise ValueError("Create Loader Menu needs at least one PRG.")
    code = (ROOT / "bin/T64Menu.bin").read_bytes()
    if len(code) != 0x0a00-0x0801:
        raise ValueError("Invalid loader menu template.")
    slots = bytearray(256)
    slots[224] = len(choices)
    screen = bytearray(b" " * 1024)
    colours = bytearray([14]) * 1024

    def draw(row, col, text, colour):
        if isinstance(text, str):
            text = bytes(ord(c) & 63 for c in text)
        pos = row*40 + col
        screen[pos:pos+len(text)] = text
        colours[pos:pos+len(text)] = bytes([colour])*len(text)

    def rule(row, left, right):
        draw(row, 2, bytes([left])+b"@"*34+bytes([right]), 14)

    rule(1, 0x70, 0x6e)
    rule(4, 0x6b, 0x73)
    rule(20, 0x6d, 0x7d)
    for row in range(2, 20):
        if row != 4:
            for x in (2, 37):
                draw(row, x, b"]", 14)
    draw(2, 3, label.decode().center(34), 1)
    for x, colour in enumerate((2, 8, 7, 5, 3)):
        for edge in (3+x, 32+x):
            draw(2, edge, bytes([0xa0]), colour)
    draw(3, 3, "P R O G R A M   M E N U".center(34), 3)
    draw(5, 3, "  #   PROGRAM                JMP  ", 15)
    for i, (f, suggestion, _) in enumerate(choices):
        name = f.name.decode()
        pc = (addresses or {}).get(name, suggestion)
        if not f.start <= pc < f.start + len(f.data):
            raise ValueError(f"{name} menu address outside selected PRG")
        row = 7 + 2*i
        struct.pack_into("<B16sHH", slots, 32*i, len(f.name), f.name, pc, 0x0400+row*40+3)
        draw(row, 3, f"  {i+1}   {name:16}     ${pc:04X}  ", 1)
        draw(row, 5, str(i+1), 7)
        draw(row, 30, f"${pc:04X}", 3)
    draw(22, 0, "CURSOR / JOY 2     RETURN / FIRE".center(40), 3)
    shortcut = "1" if len(choices)==1 else f"1-{len(choices)}"
    draw(23, 0, f"PRESS {shortcut} TO START".center(40), 15)
    # V6 finds a requested prefix in the first matching directory entry.
    # Never let the injected name shadow a shorter user filename.
    names = tuple(f.name for f in files)
    name = b"T64 MENU"
    if name.startswith(names):
        name = next((f"#{i} MENU".encode() for i in range(256)
                     if not f"#{i} MENU".encode().startswith(names)), None)
        if not name:
            name = next((bytes([i]) for i in range(65,91) if bytes([i]) not in names), None)
        if not name:
            raise ValueError("No free menu filename.")
    return File(name, 0x0801, code + slots + screen + colours)


def prepare(folder, base, profile="compact", title="T64LOADER", force=False, max_channels=None,
          *, start_bank=0, format="both", size=None, autostart=None, info=False, ram_start=0x033c, cached=None,
          ignore_warnings=False, skipped=None, menu=False, menu_addresses=None, disk_first=None, **options):
    files = collect(folder, profile, ignore_warnings, skipped) if cached is None else list(cached)
    if profile not in CHANNELS and any(not f.prg for f in files):
        raise ValueError("Choose Loader + channels for SEQ or REL files.")
    preferred = {encoded(name, 16) for name in (disk_first or [])}
    if preferred:
        if format == "t64":
            raise ValueError("Disk-first preferences require CRT or BIN output.")
        unknown = preferred.difference(f.name for f in files)
        if unknown:
            raise ValueError("Unknown cartridge filename: " + min(unknown).decode())
        if any(b"=" in name or name.startswith((b"#", b"@")) for name in preferred):
            raise ValueError("Disk-first names must be literal DOS filenames without = or leading # or @.")
    label = encoded(title, 24)
    if menu:
        if autostart is not None:
            raise ValueError("Choose either the loader menu or a single autostart PRG.")
        if folder.is_dir() and base.parent.resolve() == folder.resolve():
            raise ValueError("Save the menu outside the input folder to avoid importing it on the next build.")
        files.insert(0, loader_menu(files, label, menu_addresses))
        pc = 0x080d
    else:
        pc = choose_start(files, autostart)
    loader, ram, mask = configure(profile, max_channels, start_bank, pc, ram_start, disk_first=preferred, **options)
    mdx = profile in CHANNELS
    slots = (min(254, (BANK-len(loader))//24-1) if mdx else (BANK-len(loader)-64)//32)
    if len(files) > slots and format != "t64":
        raise ValueError(f"{profile}: directory has {len(files)} entries, maximum {slots}")
    if preferred:
        # Use the final directory order, after menu insertion or autostart reordering.
        bits = bytearray(32)
        for i, f in enumerate(files, 1):
            if f.name in preferred:
                bits[i // 8] |= 1 << (i % 8)
        if any(loader[-40:-8]):
            raise ValueError("Invalid disk-first template")
        loader = loader[:-40] + bits + loader[-8:]
    if len(files) > 63 and cached is None and sys.stderr is not None:
        print("Warning: more than 63 entries exceeds legacy C64S limits.", file=sys.stderr)
    image = tape(files, label)
    outputs = {}
    if format in ("both", "all", "t64"):
        outputs["t64"] = image
    if format != "t64":
        if ram_start != 0x033c:
            ranges = [(f.name.decode(), f.start, len(f.data)) for f in files if f.prg]
            if mdx and mask & 16:
                ranges.append(("BASIC catalogue", 0x0801, len(catalogue(files,label))))
            for name, address, length in ranges:
                if address < ram_start+ram and ram_start < address+length:
                    raise ValueError(f"{name} at ${address:04X}–${address+length-1:04X} overlaps resident RAM.")
        body = aligned_image(loader, files, label, start_bank, pc) if mdx else image
        segment = rom_segment(loader, body)
        end = start_bank*BANK + len(segment)
        total = size if size is not None else max(65536, 1 << (end-1).bit_length())
        if total not in SIZES or end > total:
            raise ValueError("loader and data exceed selected capacity or 1 MiB")
        if format in ("bin", "all"):
            outputs["bin"] = segment
        if format in ("crt", "both", "all"):
            outputs["crt"] = cartridge(loader, body, start_bank, total, label)
        if info:
            flags = ", ".join(name.replace("_", "-") for i, name in enumerate(FEATURES) if mask & (1<<i))
            print(version_label(profile, bool(mask & 32), preferred))
            if preferred:
                print("Disk first: " + ", ".join(sorted(n.decode() for n in preferred)))
            print(f"{profile} | {flags or 'no optional features'} | {len(files)}/{slots} files")
            print(f"Prefix {len(loader)} B | RAM {ram} B (${ram_start:04X}-${ram_start+ram-1:04X})")
            if mdx:
                print(f"{max_channels or 10} channels | one mirrored page per bank")
            print(f"ROM {len(loader)+len(body)} B used | BIN {len(segment)} B | capacity {total//1024} KiB")
            print(f"Banks ${start_bank:02X}-${end//BANK-1:02X} | insert BIN at ${start_bank*BANK:05X}")
            if start_bank:
                print("Standalone CRT uses a bank-zero launcher. BIN excludes it.")
    elif info:
        print(f"T64 export only | {len(files)} files | {len(image)} B")
    if not outputs:
        raise ValueError("invalid output format")
    if menu:
        outputs["menu.prg"] = struct.pack("<H", files[0].start) + files[0].data
    paths = {ext: Path(str(base)+"."+ext) for ext in outputs}
    for path in paths.values():
        if path.resolve() == folder.resolve():
            raise ValueError("Choose a different output filename to protect the input.")
        if path.is_symlink() or (path.exists() and (not force or not path.is_file())):
            raise ValueError(f"refusing to overwrite {path} (use --force for regular files)")
    return files, paths, outputs, len(loader), ram, slots, (0 if format == "t64" else len(segment))


def build(folder, base, profile="compact", title="T64LOADER", force=False, max_channels=None, **kwargs):
    files, paths, outputs, *_ = prepare(folder, base, profile, title, force, max_channels, **kwargs)
    base.parent.mkdir(parents=True, exist_ok=True)
    for ext, path in paths.items():
        write(path, outputs[ext], force)
        if path.read_bytes() != outputs[ext]:
            raise ValueError(f"{ext} readback mismatch")
    return files, paths.get("t64"), paths.get("crt")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version="T64Loader V6.2 / V7.2")
    parser.add_argument("input", type=Path, help="directory, .t64, .d64 or .d81")
    parser.add_argument("-o", "--output", type=Path, help="output stem without extension")
    parser.add_argument("--profile", choices=DEFAULTS, help="default: channels for disks, compact for folders")
    parser.add_argument("--max-channels", type=int, choices=range(1, 11), help="MDX file-table limit (default 10)")
    parser.add_argument("--ram-start", type=number, default=0x033c, help="resident address, e.g. 0xC000 (default 0x033C)")
    parser.add_argument("--start-bank", type=number, default=0, help="0..127, decimal, 0x0A, $0A or A")
    parser.add_argument("--format", choices=("both", "crt", "bin", "t64", "all"), default="both",
                        help="both = T64 and CRT (default), BIN = bank-aligned segment")
    parser.add_argument("--size", type=capacity, help="physical ROM capacity in KiB (64..1024, power of two)")
    parser.add_argument("--autostart", help="PRG name[:address], default address is its load address")
    parser.add_argument("--disk-first", action="append", metavar="NAME",
                        help="prefer drive 8 for this cartridge filename (repeatable, enables fallback)")
    parser.add_argument("--menu", action="store_true", help="autostart a generated menu of up to seven PRGs")
    parser.add_argument("--info", action="store_true", help="report layout while building")
    for option, description in zip(FEATURES, ("2 MHz bulk LOAD", "border on bank crossing",
            "map colour RAM for colour-only loads", "relocate SA 0 loads", "enable $ directory",
            "try drive 8 on misses and use real disk writes")):
        parser.add_argument("--"+option.replace("_", "-"), action=argparse.BooleanOptionalAction,
                            help=description+" (default from profile)")
    parser.add_argument("--title", default="T64LOADER", help="up to 24 PETSCII characters")
    parser.add_argument("--ignore-warnings", action="store_true",
                        help="skip duplicate or untranslatable names, PRGs below $0400 and payloads under two bytes")
    parser.add_argument("--force", action="store_true", help="replace existing outputs")
    args = vars(parser.parse_args())
    folder = args.pop("input").resolve()
    suggested = folder.with_suffix("") if folder.is_file() else folder
    if folder.is_file() and folder.suffix.lower() == ".t64":
        suggested = folder.with_name(folder.stem + "-cart")
    base = args.pop("output") or suggested
    profile = args.pop("profile") or ("channels" if folder.is_file() else "compact")
    try:
        skipped = []
        files, t64, crt = build(folder, base, profile, skipped=skipped, **args)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    for message in skipped:
        print("Skipped " + message, file=sys.stderr)
    for f in files:
        print(f"{f.name.decode():16}  {len(f.data):5} bytes  " +
              (f"PRG ${f.start:04X}" if f.prg else f"REL {f.record}" if f.record else "SEQ"))
    raw = Path(str(base)+".bin") if args["format"] in ("bin","all") else None
    for path in (t64, raw, crt, Path(str(base)+".menu.prg") if args["menu"] else None):
        if path:
            print(f"{path} ({path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
