"""Build with the desktop SYS suggestion, then verify actual execution in VICE."""
from run import ROOT, Path, os, tempfile, monitor
import sys
import types
import tkinter as tk

source=ROOT/"build/T64Loader.pyw"
app=types.ModuleType("desktop_test")
sys.modules[app.__name__]=app
exec(compile(source.read_text(encoding="utf-8"),str(source),"exec"),app.__dict__)
app.messagebox.showinfo=lambda *a,**kw: None

def test(root):
    gui=app.Builder(root)
    game=Path.cwd()/"Game"
    game.mkdir()
    # 10 SYS 2061, then LDA #$5A / STA $3000 / JMP $0812
    (game/"GAME.prg").write_bytes(bytes.fromhex("01 08 0b 08 0a 00 9e 32 30 36 31 00 00 00 a9 5a 8d 00 30 4c 12 08"))
    (game/"OTHER.prg").write_bytes(bytes.fromhex("00 20 60 ea"))
    for profile in ("compact","channels"):
        gui.select(game if profile=="compact" else Path.cwd()/"compact.t64")
        gui.kind.set("mdx" if profile=="channels" else "v6")
        gui.change_kind()
        gui.output.set(str(Path.cwd()/profile))
        gui.format.set("All three")
        gui.launch.set("GAME")
        assert gui.pc.get()=="$080D" and "JMP $080D" in gui.entry_hint.cget("text")
        gui.pc.set("$080E")
        gui.flags["c128_fast"].set(True)
        assert gui.preview() and gui.pc.get()=="$080E"
        gui.launch.set("OTHER")
        assert not gui.pc.get()
        gui.launch.set("GAME")
        assert gui.preview() and gui.pc.get()=="$080D"
        gui.go.invoke()
        assert (Path.cwd()/(profile+".crt")).exists(),gui.status.get()
        for machine in ("x64sc","x128"):
            monitor(machine,profile,0x0812,'bsave "mark" 0 3000 3000')
            assert Path("mark").read_bytes()==b"Z"
            print(machine,profile,gui.entry_hint.cget("text").replace("→","->"),"passed")

if __name__=="__main__":
    original=Path.cwd()
    root=tk.Tk()
    root.attributes("-alpha",0.0)
    with tempfile.TemporaryDirectory() as tmp:
        try:
            os.chdir(tmp)
            test(root)
        finally:
            os.chdir(original)
            root.destroy()
