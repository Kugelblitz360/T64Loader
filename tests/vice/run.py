"""Run in a private working directory. Supply the directory containing x64sc and x128."""
import re
import sys
import os
import subprocess as sp
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import t64cart

vice = Path(sys.argv[1]).resolve()
standard = "-ntsc" if "--ntsc" in sys.argv else "-pal"
payload = bytes((i * 37 + 3) & 255 for i in range(32768))


def monitor(machine, image, pc, commands, keys=None):
    key = f"{machine}-{image}-{pc:04x}"
    Path("commands.mon").write_text(commands + "\nquit\n", encoding="ascii")
    exe = vice / (machine + (".exe" if os.name == "nt" else ""))
    args = [exe, "-default", "-console", "-warp", "+sound", standard, "-limitcycles",
            "10000000", "-cartcrt", image + ".crt", "-initbreak", hex(pc),
            "-moncommands", "commands.mon", "-monlog", "-monlogname", key + ".txt",
            "-logfile", key + ".log"]
    if keys:
        args += ["-keybuf", keys]
    sp.run(args, timeout=40, check=True, capture_output=True,
           creationflags=getattr(sp, "CREATE_NO_WINDOW", 0))
    log = Path(key + ".txt").read_bytes()
    if f".C:{pc:04x}".encode() not in log.lower().replace(b".c:", b".C:"):
        raise RuntimeError(f"Breakpoint not reached: {key}")
    return log


def fixture(name):
    folder = Path(name)
    folder.mkdir()
    folder.joinpath("!1000.prg").write_bytes(
        b"\0\x10" + (ROOT / "build" / f"test-{name}.bin").read_bytes())
    return folder


def test():
    timing = fixture("timing")
    (timing / "TEST.prg").write_bytes(b"\0\x20" + payload)
    for profile in ("standard", "fast", "compact", "full"):
        t64cart.build(timing, Path(profile), profile)
    channels = fixture("channels")
    (channels / "ABC.seq").write_bytes(bytes(range(256)) * 40)
    (channels / "DATA.8.rel").write_bytes(b"12345678" * 256 + b"RELTEST!")
    (channels / "CODE.prg").write_bytes(b"\0\x40CODE")
    t64cart.build(channels, Path("channels"), "channels")
    resident = Path("resident")
    resident.mkdir()
    program_image = (ROOT / "build/test-resident.bin").read_bytes()
    assert len(program_image) == 2048
    (resident / "!C000.prg").write_bytes(b"\0\xc0" + program_image)
    (resident / "BYTES.seq").write_bytes(bytes(range(256)))
    # Fill the first directory window, then cross both 8 and 64 KiB boundaries.
    for i in range(171):
        (resident / f"F{i:03}.seq").write_bytes(bytes(300))
    part = bytes((i * 13 + 19) & 255 for i in range(0x6000))
    (resident / "PART.prg").write_bytes(b"\x11\x40" + part)
    t64cart.build(resident, Path("resident"), "channels")
    basic = Path("basic")
    basic.mkdir()
    (basic / "HELLO.seq").write_bytes(b"ABCD\rZYX\r")
    (basic / "D.8.rel").write_bytes(b"RECORD 1RECORD 2")
    t64cart.build(basic, Path("basic"), "channels")
    program = ['open2,8,2,"hello,s,r"', 'get#2,a$:poke12288,asc(a$)',
               'input#2,b$:poke12289,len(b$)', 'close2', 'open3,8,3,"d"',
               'open15,8,15', 'print#15,"p"chr$(99)chr$(2)chr$(0)chr$(8)',
               'get#3,c$:poke12290,asc(c$)', 'close3:close15', 'sys8192']
    keys = "".join(f"{i*10} {line}\\n" for i, line in enumerate(program, 1)) + "run\\n"
    for machine in ("x64sc", "x128"):
        ticks = {}
        for profile in ("standard", "fast", "compact", "full"):
            stem = machine + profile
            monitor(machine, profile, 0x1100, f'bsave "{stem}.vector" 0 0330 0331\n'
                    f'bsave "{stem}.ram" 0 2000 9fff\n'
                    f'bsave "{stem}.info" 0 c000 c00b')
            assert Path(stem + ".ram").read_bytes() == payload
            info = Path(stem + ".info").read_bytes()
            assert info[1] & 1 == 0 and info[2:4] == info[10:12] == b"\0\xa0"
            assert info[0] == info[8] == (252 if machine == "x128" else 255)
            ticks[profile] = int.from_bytes(info[4:8], "little")
        ratio = ticks["standard"] / ticks["fast"]
        assert (1.8 < ratio < 2.1) if machine == "x128" else (0.99 < ratio < 1.01)
        # Find the first bank-select instruction after the temporary speed write.
        binary = (ROOT / "bin" / "T64Loader_V6_C128.bin").read_bytes()
        index = binary.index(bytes.fromhex("8d30d0a0008e00de"))
        # Add the distance from the entry instruction to the installed LOAD vector.
        entry = binary.index(bytes.fromhex("0878d8aa"))
        vector = Path(machine + "fast.vector").read_bytes()
        address = int.from_bytes(vector, "little") + index + 5 - entry
        log = monitor(machine, "fast", address, "m d030 d030")
        value = re.search(rb"(?i)d030\s+([0-9a-f]{2})", log).group(1)
        assert value.lower() == (b"fd" if machine == "x128" else b"ff")
        print(machine, ticks, f"{ratio:.4f}x", "copy register", value.decode())
        monitor(machine, "channels", 0x1200, f'bsave "{machine}.channels" 0 2000 2046')
        result = Path(machine + ".channels").read_bytes()
        print(machine, "channel result", result.hex())
        assert result[:11] == bytes.fromhex("00000003000100400000aa")
        assert result[16:28] == b"00,OK,00,00\r"
        assert result[32:39] == b"LTEST!@"
        assert result[48:54] == b"\0\x40CODE"
        assert result[64:] == b"5051\x0726"
        monitor(machine, "basic", 0x2000, f'bsave "{machine}.basic" 0 3000 3002', keys)
        assert Path(machine + ".basic").read_bytes() == b"A\x032"
        monitor(machine, "basic", 0x2001, f'bsave "{machine}.dir" 0 0801 085a',
                'load "$",8\\nlist\\nsys8193\\n')
        directory = Path(machine + ".dir").read_bytes()
        assert b'"D"' in directory and b'REL' in directory and b'"HELLO"' in directory
        print(machine, "channel, BASIC and directory checks passed")
        monitor(machine, "resident", 0xc7f0,
                f'bsave "{machine}.reclaimed" 0 c000 c7ff\n'
                f'bsave "{machine}.guard" 0 03fc 03ff\n'
                f'bsave "{machine}.part" 0 4011 a010\n'
                f'bsave "{machine}.handles" 0 3000 3008')
        handles = Path(machine + ".handles").read_bytes()
        print(machine, "ten-channel result", handles.hex())
        assert handles == bytes.fromhex("0a0a0b0511a006005a")
        assert Path(machine + ".reclaimed").read_bytes() == program_image
        assert Path(machine + ".guard").read_bytes() == b"\xa5" * 4
        actual = Path(machine + ".part").read_bytes()
        assert len(actual) == len(part)
        if actual != part:
            diffs = [i for i in range(len(part)) if actual[i] != part[i]]
            first = diffs[0]
            raise AssertionError((len(diffs), hex(0x4011+first), hex(0x4011+diffs[-1]),
                                  actual[first:first+16].hex(), part[first:first+16].hex()))
        print(machine, "RAM guards, full directory and 24 KiB nested LOAD passed")


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O so assertions are active")
    original = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        try:
            os.chdir(tmp)
            test()
        finally:
            os.chdir(original)
