"""Hybrid drive 8 round-trip test. Only disposable images are mounted."""
from run import monitor, ROOT, t64cart as tc, vice, standard
from pathlib import Path
import tempfile, os, subprocess as sp

def run(machine, profile):
    mdx=profile in tc.CHANNELS
    flags = dict(check=True, timeout=100, capture_output=True,
                 creationflags=getattr(sp, "CREATE_NO_WINDOW", 0))
    def exe(name):
        return vice/(name+(".exe" if os.name=="nt" else ""))
    Path("hit.prg").write_bytes(b"\x00\x31DD")
    sp.run([exe("c1541"),"-format","test,01","d64","disk.d64","-write","hit.prg","hit"],**flags)
    games=Path("games")
    games.mkdir(exist_ok=True)
    code=bytearray((ROOT/"build/test-drive8.bin").read_bytes())
    assert code[:3]==bytes.fromhex("58 a9 00")
    code[2]=int(mdx)
    (games/"BOOT.prg").write_bytes(b"\x00\x20"+code)
    (games/"HIT.prg").write_bytes(b"\x00\x31CC")
    if mdx:
        (games/"SCORE.seq").write_bytes(b"XX")
    else:
        (games/"SCORE.prg").write_bytes(b"\x00\x32XX")
    (games/"SAVED.prg").write_bytes(b"\x00\x31ZZ")
    tc.build(games,Path("cart"),profile,autostart="BOOT",disk_first=['SAVED','SCORE'],start_bank=10,force=True)
    Path("test.mon").write_text('bsave "result" 0 3000 3008\nquit\n')
    args=[exe(machine),"-default","-console","-warp","+sound",standard,"-limitcycles","40000000",
          "-cartcrt","cart.crt","-8","disk.d64","-initbreak","0x4000","-moncommands","test.mon",
          "-logfile","test.log"]
    result=sp.run(args,**{**flags,"check":False})
    if not Path("result").exists():
        print(Path("test.log").read_text(errors="replace")[-900:],result.stderr[-300:])
        raise RuntimeError("no result")
    data=Path("result").read_bytes()
    disk=tc.collect(Path("disk.d64"),"channels")
    print(machine,profile,data,[(f.name,f.data[:4]) for f in disk],flush=True)
    assert data[:7]==b"\x05BCB"+(b"C" if mdx else b"D")+b"\x04Z"
    if mdx:
        assert data[7:]==b"XQ"
    assert {f.name:f.data for f in disk}=={b"HIT":b"DD",b"SAVED":b"BC",b"SCORE":b"QRS"}

def offline(machine,profile):
    games=Path("games")
    code=(ROOT/"build/test-drive8.bin").read_bytes()
    end=code.index(bytes.fromhex("8d0630"))+3
    (games/"BOOT.prg").write_bytes(b"\x00\x20"+code[:end]+b"\x4c\x00\x40"+code[end+3:])
    tc.build(games,Path("offline"),profile,autostart="BOOT",disk_first=["SAVED"])
    for kind in ("empty","disconnected"):
        exe=vice/(machine+(".exe" if os.name=="nt" else ""))
        args=[exe,"-default","-console","-warp","+sound",standard,"-limitcycles","20000000",
              "-cartcrt","offline.crt","-initbreak","0x4000","-moncommands","offline.mon",
              "-logfile","offline.log"]
        if kind=="disconnected":
            args+=["-drive8type","0"]
        Path("offline.mon").write_text(f'bsave "{kind}" 0 3006 3006\nquit\n')
        p=sp.run(args,timeout=60,capture_output=True,creationflags=getattr(sp,"CREATE_NO_WINDOW",0))
        assert Path(kind).exists() and Path(kind).read_bytes()==b"Z",(machine,profile,kind,p.stderr[-200:])
        print(machine,profile,kind,"default ok",flush=True)


def rel_test(machine):
    folder=Path("reltest")
    folder.mkdir()
    (folder/"BOOT.prg").write_bytes(b"\x00\x10"+(ROOT/"build/test-channels.bin").read_bytes())
    (folder/"ABC.seq").write_bytes(bytes(range(256))*40)
    (folder/"DATA.8.rel").write_bytes(b"12345678"*7936+b"RELTEST!")
    (folder/"CODE.prg").write_bytes(b"\x00\x40CODE")
    tc.build(folder,Path("rel"),"channels",autostart="BOOT",drive8_fallback=True)
    monitor(machine,"rel",0x1200,'bsave "records" 0 2000 2046')
    data=Path("records").read_bytes()
    assert data[:11]==bytes.fromhex("00000003000100400000aa")
    assert data[16:28]==b"00,OK,00,00\r" and data[32:39]==b"LTEST!@"
    assert data[48:54]==b"\0\x40CODE" and data[64:]==b"5051\x0726"
    print(machine,"cartridge REL positioning with fallback enabled passed",flush=True)


if __name__=="__main__":
    old=Path.cwd()
    for machine in ("x64sc","x128"):
        for profile in ("full","channels-fast","compact","channels","fast","standard"):
            with tempfile.TemporaryDirectory() as folder:
                try:
                    os.chdir(folder)
                    run(machine,profile)
                    if profile in ('full','channels-fast'):
                        offline(machine,profile)
                    if profile=="channels-fast":
                        rel_test(machine)
                finally:
                    os.chdir(old)
