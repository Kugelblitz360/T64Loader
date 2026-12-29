"""Run after node tools/menu.mjs. Pass the VICE bin directory."""
from run import ROOT, monitor, t64cart as tc
import os
from pathlib import Path
import tempfile
import re


def symbol(name):
    symbols = (ROOT / "build/menu.sym").read_text()
    return int(re.search(r"\b"+name+r"\s*= \$([a-f0-9]+)", symbols)[1],16)


def test():
    games = Path("games")
    games.mkdir()
    for i in range(1,9):
        # SYS 2061, replace the menu at $0801 and signal success.
        data = bytes.fromhex("0108 0b08 0a00 9e32303631 00 0000 a9")
        (games/f"GAME {i}.prg").write_bytes(data+bytes([i])+bytes.fromhex("8d0030 4c0020"))
    for profile in ("compact","channels-fast"):
        tc.build(games, Path(profile), profile, menu=True, start_bank=8)
        # Feed active-low port samples at the CIA read. Preserve the actual
        # input decoder, edge detection, redraw, LOAD and transfer routines.
        files = tc.prepare(games, Path("sim"), profile, menu=True)[0]
        for kind, samples in (("joy", "ff fe fe ff fd fd ff fd ff ef"),
                              ("wrap", "ff fe ff ef")):
            program = bytearray(files[0].data)
            pos = symbol("sample")-3-0x801
            assert program[pos:pos+3]==bytes.fromhex("ad00dc")
            program[pos:pos+3]=bytes.fromhex("20c009")
            seq = bytes.fromhex("ad c709 ee c109 60 "+samples)
            program[0x9c0-0x801:0x9c0-0x801+len(seq)] = seq
            first = tc.File(files[0].name,0x801,bytes(program))
            tc.build(games,Path(profile+kind),profile,cached=[first]+files[1:],
                     autostart="T64 MENU:0x080d",start_bank=8)
        for machine in ("x64sc","x128"):
            monitor(machine,profile,symbol("poll"),'bsave "rows" 0 0400 07e7')
            rows = Path("rows").read_bytes()
            Path("rows").unlink()
            assert rows[283:317] == bytes(x^128 for x in rows[363:397]).replace(b"\xb2",b"\xb1")
            monitor(machine,profile,0x2000,'bsave "mark" 0 3000 3000',"7")
            assert Path("mark").read_bytes()==b"\x07"
            Path("mark").unlink()
            monitor(machine,profile,0x2000,'bsave "mark" 0 3000 3000',r"\x11\x0d")
            assert Path("mark").read_bytes()==b"\x02"
            Path("mark").unlink()
            for kind, expected in (("joy",2),("wrap",7)):
                monitor(machine,profile+kind,0x2000,'bsave "mark" 0 3000 3000')
                assert Path("mark").read_bytes()==bytes([expected])
                Path("mark").unlink()
            print(machine,profile,"screen, cursor + Return, key 7, simulated joystick and wrap passed",flush=True)


if __name__ == "__main__":
    old = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        try:
            os.chdir(tmp)
            test()
        finally:
            os.chdir(old)
