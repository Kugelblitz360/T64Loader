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


def disk_test(kind, drive):
    """Create real REL and SEQ chains via the emulated drive's DOS."""
    image = "drive." + kind
    suffix = ".exe" if os.name == "nt" else ""
    sp.run([vice / ("c1541" + suffix), "-format", "demo,42", kind, image],
           check=True, capture_output=True)
    commands = ['open15,8,15', 'open2,8,2,"hello,s,w"', 'print#2,"abcd"', 'close2',
                'open3,8,3,"d,l,"+chr$(8)', 'print#3,"record 1";',
                'print#15,"p"chr$(99)chr$(2)chr$(0)chr$(1)', 'print#3,"record 2";',
                'close3:close15', 'sys8192']
    keys = ''.join(f'{i*10} {s}\\n' for i, s in enumerate(commands, 1)) + 'run\\n'
    Path('disk.mon').write_text('quit\n')
    cmd = [vice / ("x64sc" + suffix), '-default', '-console', '-warp', '+sound', standard,
           '-limitcycles', '80000000', '-drive8type', drive, '-8', image,
           '-keybuf', keys, '-initbreak', '0x2000', '-moncommands', 'disk.mon',
           '-logfile', kind+'.log']
    sp.run(cmd, check=True, capture_output=True, timeout=90,
           creationflags=getattr(sp, 'CREATE_NO_WINDOW', 0))
    files, _, _ = t64cart.build(Path(image), Path(kind), "channels-fast")
    by_name = {f.name: f for f in files}
    assert by_name[b"HELLO"].data == b"ABCD\r"
    rel = by_name[b"D"]
    assert rel.record == 8 and rel.data[:16] == b"RECORD 1RECORD 2"
    print(kind, len(rel.data)//8, "REL records including DOS preallocation")


def test():
    disk_test("d64", "1541")
    disk_test("d81", "1581")
    timing = fixture("timing")
    (timing / "TEST.prg").write_bytes(b"\0\x20" + payload)
    for profile in ("standard", "fast", "compact", "full", "channels", "channels-fast"):
        t64cart.build(timing, Path(profile), profile)
    channels = fixture("channels")
    (channels / "ABC.seq").write_bytes(bytes(range(256)) * 40)
    (channels / "DATA.8.rel").write_bytes(b"12345678" * 7936 + b"RELTEST!")
    (channels / "CODE.prg").write_bytes(b"\0\x40CODE")

    resident = Path("resident")
    resident.mkdir()
    program_image = (ROOT / "build/test-resident.bin").read_bytes()
    assert len(program_image) == 2048
    (resident / "!C000.prg").write_bytes(b"\0\xc0" + program_image)
    (resident / "BYTES.seq").write_bytes(bytes(range(256)))
    # Fill the first directory window, then cross both 8 and 64 KiB boundaries.
    for i in range(251):
        (resident / f"F{i:03}.seq").write_bytes(bytes(300 if i < 165 else 200))
    part = bytes((i * 13 + 19) & 255 for i in range(0x6000))
    (resident / "PART.prg").write_bytes(b"\x11\x40" + part)

    basic = Path("basic")
    basic.mkdir()
    (basic / "HELLO.seq").write_bytes(b"ABCD\rZYX\r")
    (basic / "D.8.rel").write_bytes(b"RECORD 1RECORD 2")
    for profile in t64cart.CHANNELS:
        for folder in (basic, resident, channels):
            t64cart.build(folder, Path(folder.name + "-" + profile), profile)
    for n in range(1, 11):
        folder = Path(f"limit{n}")
        folder.mkdir()
        code = bytearray((ROOT / "build/test-limits.bin").read_bytes())
        code[3] = n
        (folder / "!1000.prg").write_bytes(b"\0\x10" + code)
        (folder / "F.seq").write_bytes(b"ABCD")
        for profile in t64cart.CHANNELS:
            t64cart.build(folder, Path(f"limit{n}-{profile}"), profile, max_channels=n)
    # Force the timed file to begin at the very last ROM page. The second
    # page must fail with carry set and the original $D030 restored.
    corrupt = bytearray(Path("channels-fast.crt").read_bytes())
    entry = 80 + 2048 + 2 * t64cart.INDEX.size
    corrupt[entry+22:entry+24] = bytes([127, 159])
    Path("overflow.crt").write_bytes(corrupt)
    program = ['open2,8,2,"hello,s,r"', 'get#2,a$:poke12288,asc(a$)',
               'input#2,b$:poke12289,len(b$)', 'close2', 'open3,8,3,"d"',
               'open15,8,15', 'print#15,"p"chr$(99)chr$(2)chr$(0)chr$(8)',
               'get#3,c$:poke12290,asc(c$)', 'close3:close15', 'sys8192']
    keys = "".join(f"{i*10} {line}\\n" for i, line in enumerate(program, 1)) + "run\\n"
    for machine in ("x64sc", "x128"):
        ticks = {}
        for profile in ("standard", "fast", "compact", "full", "channels", "channels-fast"):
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
        ratio = ticks['channels'] / ticks['channels-fast']
        assert (1.75 < ratio < 2.1) if machine == "x128" else (0.99 < ratio < 1.01)
        print(machine, 'extended ratio', round(ratio, 5))
        for profile in t64cart.CHANNELS:
            log = monitor(machine, profile, 0x800c, "m d030 d030")
            observed = re.search(rb"(?i)d030\s+([0-9a-f]{2})", log).group(1).lower()
            expected = b"ff" if machine == "x64sc" else (b"fc" if profile == "channels" else b"fd")
            assert observed == expected, (observed, expected)
            monitor(machine, "channels-" + profile, 0x1200, f'bsave "{machine}-{profile}.channels" 0 2000 2046')
            result = Path(machine + "-" + profile + ".channels").read_bytes()
            print(machine, profile, "channel result", result.hex())
            assert result[:11] == bytes.fromhex("00000003000100400000aa")
            assert result[16:28] == b"00,OK,00,00\r"
            assert result[32:39] == b"LTEST!@"
            assert result[48:54] == b"\0\x40CODE"
            assert result[64:] == b"5051\x0726"
            monitor(machine, "basic-" + profile, 0x2000, f'bsave "{machine}-{profile}.basic" 0 3000 3002', keys)
            assert Path(machine + "-" + profile + ".basic").read_bytes() == b"A\x032"
            monitor(machine, "basic-" + profile, 0x2001, f'bsave "{machine}-{profile}.dir" 0 0801 085a',
                    'load "$",8\\nlist\\nsys8193\\n')
            directory = Path(machine + "-" + profile + ".dir").read_bytes()
            assert b'"D"' in directory and b'REL' in directory and b'"HELLO"' in directory
            print(machine, "channel, BASIC and directory checks passed")
            monitor(machine, "resident-" + profile, 0xc7f0,
                    f'bsave "{machine}-{profile}.reclaimed" 0 c000 c7ff\n'
                    f'bsave "{machine}-{profile}.guard" 0 03b9 03ff\n'
                    f'bsave "{machine}-{profile}.part" 0 4011 a010\n'
                    f'bsave "{machine}-{profile}.handles" 0 3000 3008')
            handles = Path(machine + "-" + profile + ".handles").read_bytes()
            print(machine, "ten-channel result", handles.hex())
            assert handles == bytes.fromhex("0a0a0b0511a006005a")
            assert Path(machine + "-" + profile + ".reclaimed").read_bytes() == program_image
            assert Path(machine + "-" + profile + ".guard").read_bytes() == b"\xa5" * 71
            actual = Path(machine + "-" + profile + ".part").read_bytes()
            assert len(actual) == len(part)
            if actual != part:
                diffs = [i for i in range(len(part)) if actual[i] != part[i]]
                first = diffs[0]
                raise AssertionError((len(diffs), hex(0x4011+first), hex(0x4011+diffs[-1]),
                                      actual[first:first+16].hex(), part[first:first+16].hex()))
            print(machine, "RAM guards, full directory and 24 KiB nested LOAD passed")

            for n in range(1, 11):
                monitor(machine, f"limit{n}-{profile}", 0x1100,
                        'bsave "limit.result" 0 3000 3006\nbsave "limit.guard" 0 033c 03ff')
                result = Path("limit.result").read_bytes()
                assert result == bytes([n, 1, n, 65, 66, 0, 90]), (machine, profile, n, result)
                guard = Path("limit.guard").read_bytes()[85+4*n:]
                assert guard == bytes([165]) * (111-4*n), (machine, profile, n, guard)
            print(machine, profile, "limits 1-10, overflow, resume and guards passed")
        monitor(machine, "overflow", 0x1100, f'bsave "{machine}.error" 0 c000 c00b')
        error = Path(machine + ".error").read_bytes()
        assert error[1] & 1 and error[0] == error[8] == (252 if machine == "x128" else 255)
        for disk in ("d64", "d81"):
            monitor(machine, disk, 0x2000, f'bsave "{machine}-{disk}.test" 0 3000 3002', keys)
            assert Path(machine + "-" + disk + ".test").read_bytes() == b"A\x032"
        print(machine, "bank overflow recovery and both disk conversions passed")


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
