"""Additional nonzero-bank boot, ROM segment and option checks in VICE."""
from run import ROOT, monitor, t64cart as tc, os, Path, tempfile, payload


def test():
    game = Path("game")
    game.mkdir()
    (game/"GAME.prg").write_bytes(b"\0\x10"+(ROOT/"build/test-options.bin").read_bytes())
    (game/"DATA.prg").write_bytes(b"\0\x20"+payload[:0x6000])
    (game/"COL.prg").write_bytes(b"\0\xd8"+bytes([3])+bytes(1022)+bytes([7]))
    for profile, bank in (("compact",8),("full",10),("channels",11),("channels-fast",8)):
        tc.build(game,Path(profile),profile,start_bank=bank,format="all",autostart="GAME:0x1003",
                 flicker=True,second_address=True,color_ram=True,directory=True,c128_fast=True)
        crt = Path(profile+".crt").read_bytes()
        raw = Path(profile+".bin").read_bytes()
        data = b"".join(crt[i+16:i+8208] for i in range(64,len(crt),8208))
        assert data[bank*8192:bank*8192+len(raw)] == raw
        for machine in ("x64sc","x128"):
            monitor(machine,profile,0x1100,'bsave "info" 0 3000 3006\nbsave "ram" 0 4011 a010')
            info = Path("info").read_bytes()
            # Last 17 bytes are under BASIC ROM.
            assert info[:2]==b"\x11\xa0" and info[2] and info[3:5]==b"\x03\x07", info
            assert info[5:] == bytes([252 if machine=="x128" else 255,90]),info
            assert Path("ram").read_bytes() == payload[:0x6000]
            print(machine,profile,bank,"options passed",info.hex())
    # Bank 127 has no successor. Require the complete segment to fit one bank.
    last = Path("last")
    last.mkdir()
    (last/"RUN.prg").write_bytes(bytes.fromhex("00 10 a9 5a 8d 00 30 4c 05 10"))
    for profile in ("compact","channels-fast"):
        name="last-"+profile
        tc.build(last,Path(name),profile,start_bank=127,autostart="RUN",format="all")
        assert len(Path(name+".bin").read_bytes())==8192
        for machine in ("x64sc","x128"):
            monitor(machine,name,0x1005,'bsave "mark" 0 3000 3000')
            assert Path("mark").read_bytes()==b"Z"
            print(machine,profile,"bank 127 passed")
    for testname, end in (("channels",0x1200),("timing",0x1100)):
        folder=Path("test-"+testname)
        folder.mkdir()
        (folder/"GAME.prg").write_bytes(b"\0\x10"+(ROOT/f"build/test-{testname}.bin").read_bytes())
        if testname=="channels":
            (folder/"ABC.seq").write_bytes(bytes(range(256))*40)
            (folder/"DATA.8.rel").write_bytes(b"12345678"*7936+b"RELTEST!")
            (folder/"CODE.prg").write_bytes(b"\0\x40CODE")
        else:
            (folder/"TEST.prg").write_bytes(b"\0\x20"+payload)
        for profile in (("channels","channels-fast") if testname=="channels" else ("compact","full","channels","channels-fast")):
            name=testname+"-"+profile
            tc.build(folder,Path(name),profile,start_bank=10,autostart="GAME",max_channels=3 if testname=="channels" else None)
            for machine in ("x64sc","x128"):
                monitor(machine,name,end,'bsave "out" 0 2000 9fff')
                result=Path("out").read_bytes()
                if testname=="channels":
                    assert result[:11]==bytes.fromhex("00000003000100400000aa")
                    assert result[32:39]==b"LTEST!@" and result[64:71]==b"5051\x0726"
                else:
                    assert result==payload
                print(machine,name,"passed")


if __name__=="__main__":
    original=Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        try:
            os.chdir(tmp)
            test()
        finally:
            os.chdir(original)
