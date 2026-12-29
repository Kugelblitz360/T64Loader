"""Exercise T64 import and relocated V6 / MDX code with both emulators."""
from run import ROOT, monitor, t64cart as tc, os, Path, tempfile, payload


def test():
    game = Path("game.t64")
    prg = (ROOT / "build/test-timing.bin").read_bytes()
    game.write_bytes(tc.tape([tc.File(b"RUN", 0x1000, prg), tc.File(b"TEST", 0x2000, payload)], b"IMPORT"))
    for profile in ("compact", "full", "channels", "channels-fast"):
        tc.build(game, Path(profile), profile, start_bank=10, ram_start=0xc8d0, autostart="RUN")
        for machine in ("x64sc","x128"):
            monitor(machine,profile,0x1100,'bsave "ram" 0 2000 9fff\nbsave "vector" 0 0330 0331')
            assert Path("ram").read_bytes()==payload
            assert 0xc8d0 <= int.from_bytes(Path("vector").read_bytes(),"little") < 0xc900
            print(machine, profile, "T64 bank A relocated LOAD passed")
    folder=Path("data")
    folder.mkdir()
    (folder/"GAME.prg").write_bytes(b"\0\x10"+(ROOT/"build/test-channels.bin").read_bytes())
    (folder/"ABC.seq").write_bytes(bytes(range(256))*40)
    (folder/"DATA.8.rel").write_bytes(b"12345678"*7936+b"RELTEST!")
    (folder/"CODE.prg").write_bytes(b"\0\x40CODE")
    tc.build(folder,Path("reloc"),"channels-fast",ram_start=0xc0df,max_channels=3,autostart="GAME")
    for machine in ("x64sc","x128"):
        monitor(machine,"reloc",0x1200,'bsave "result" 0 2000 2046')
        result=Path("result").read_bytes()
        assert result[:11]==bytes.fromhex("00000003000100400000aa")
        assert result[32:39]==b"LTEST!@" and result[64:71]==b"5051\x0726"
        print(machine, "relocated channel and REL tests passed")


if __name__=="__main__":
    original=Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        try:
            os.chdir(tmp)
            test()
        finally:
            os.chdir(original)
