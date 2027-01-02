"""Exercise the packaged desktop app without displaying dialogs."""
import sys
import types
from pathlib import Path
import tempfile
import tkinter as tk

source=Path(__file__).resolve().parents[1]/"build/T64Loader.pyw"
app=types.ModuleType("desktop_test")
sys.modules[app.__name__]=app
exec(compile(source.read_text(encoding="utf-8"),str(source),"exec"),app.__dict__)
app.messagebox.showinfo=lambda *a,**kw: None
root=tk.Tk()
root.attributes("-alpha",0.0)
try:
    gui=app.Builder(root)
    root.update()
    print(root.geometry(),gui.map.winfo_width(),gui.map.winfo_height(),gui.map.master.master.winfo_reqheight())
    with tempfile.TemporaryDirectory() as temp:
        game=Path(temp)/"Game"
        game.mkdir()
        (game/"GAME.prg").write_bytes(b"\x00\x10\x60\xea")
        gui.select(game)
        gui.format.set("All three")
        assert gui.preview() and "V6.0 compatible" in gui.version.get()
        assert not gui.settings()["drive8_fallback"]
        root.update_idletasks()
        switch=next(w for w in gui.program.master.winfo_children()
                    if w.winfo_class()=="TCheckbutton" and w.cget("text")=="Drive 8 fallback")
        assert switch.winfo_ismapped() and switch.master.grid_slaves(row=6,column=1)==[switch]
        switch.invoke()
        assert gui.preview() and gui.settings()["drive8_fallback"]
        assert "V6.1" in gui.version.get()
        root.update_idletasks()
        assert gui.disk_names.winfo_ismapped() and gui.disk_names.get(0)=="GAME"
        gui.disk_names.selection_set(0)
        assert gui.preview() and gui.settings()["disk_first"]==["GAME"]
        assert "V6.2" in gui.version.get()
        switch.invoke()
        assert gui.preview() and not gui.settings().get("disk_first")
        switch.invoke()
        assert gui.preview() and gui.settings()["disk_first"]==["GAME"]
        gui.title.set("GUI DEMO")
        gui.launch.set("GAME")
        gui.pc.set("0x1000")
        root.update_idletasks()
        assert gui.preview(),gui.status.get()
        gui.go.invoke()
        assert len(gui.last)==3, gui.status.get()
        assert game.with_suffix(".crt").read_bytes()[32:40]==b"GUI DEMO"
        tape=game.with_suffix(".t64")
        data=tape.read_bytes()
        gui.select(tape)
        assert gui.preferred_names()==[]
        gui.kind.set("mdx")
        gui.change_kind()
        gui.bank.set("A")
        gui.limit.set("4")
        gui.ram.set("$C000")
        gui.flags["color_ram"].set(True)
        assert gui.preview(), gui.status.get()
        assert "101 B RAM" in gui.summary.get()
        gui.go.invoke()
        assert (Path(temp)/"Game-cart.crt").exists(),gui.status.get()
        assert tape.read_bytes()==data
        gui.output.set(str(game))
        gui.force.set(True)
        assert not gui.preview()
        gui.output.set(str(game)+"-new")
        gui.ram.set("$1000")
        assert not gui.preview() and "overlap" in gui.status.get()
        gui.ram.set("$033C")
        gui.limit.set("10")
        assert gui.preview() and "125 B RAM" in gui.summary.get()
        print(gui.summary.get(),gui.status.get())
        # Reusing a name must never reuse the previous source's PC.
        other=Path(temp)/"Second"
        other.mkdir()
        stub=bytes.fromhex("01080b080a009e3230363100000060eaea")
        (other/"GAME.prg").write_bytes(stub)
        gui.select(other)
        gui.launch.set("GAME")
        assert gui.pc.get()=="$080D"
        gui.pc.set("$080F")
        gui.select(tape)
        assert gui.launch.get()=="GAME" and not gui.pc.get()
        gui.select(other)
        assert gui.pc.get()=="$080D"
        second=Path(temp)/"Another.t64"
        second.write_bytes(app.tape([app.File(b"GAME",0x801,stub[2:].replace(b"2061",b"2062"))],b"TEST"))
        gui.pc.set("not hex")
        gui.source.set(str(second))
        assert not gui.pc.get() and gui.launch.get()==app.AUTO
        assert gui.preview() and gui.pc.get()=="$080E",gui.status.get()
        assert "SYS 2062" in gui.entry_hint.cget("text")
        gui.pc.set("$080F")
        gui.scan(second,refresh=True)
        assert gui.pc.get()=="$080F"
        gui.source.set("")
        assert not gui.preview() and not gui.pc.get()
        gui.source.set(str(Path(temp)/"missing.t64"))
        assert not gui.preview() and "GAME" not in gui.program.cget("values")
        gui.select(other)
        gui.launch.set("GAME")
        (other/"GAME.prg").write_bytes(stub.replace(b"2061",b"2062"))
        gui.select(other)
        assert gui.pc.get()=="$080E"
        (other/"GAME.prg").rename(other/"NEW.prg")
        gui.select(other)
        assert gui.launch.get()==app.AUTO and not gui.pc.get()
        assert "NEW" in gui.program.cget("values") and "GAME" not in gui.program.cget("values")
        print("Autostart source refresh passed")
        from test_packer import Packer
        for ext in ("d64","d81"):
            sample=Packer()
            sample.root=Path(temp)/ext
            disk=sample.disk(ext)
            gui.select(disk)
            gui.format.set(next(iter(app.FORMATS)))
            assert gui.kind.get()=="mdx"
            assert gui.preview(),gui.status.get()
            gui.go.invoke()
            assert disk.with_suffix(".crt").exists()
            print(ext, "converted through GUI")
        art=Path(temp)/"Art"
        art.mkdir()
        (art/"LOW.prg").write_bytes(b"\x01\x02XX")
        (art/"EMPTY.prg").write_bytes(b"\x01\x08")
        (art/"INVALID-NAME-TOO-LONG.prg").write_bytes(b"\x01\x08XX")
        (art/"GAME.prg").write_bytes(stub)
        (art/"game.seq").write_bytes(b"Duplicate")
        gui.select(art)
        assert not gui.preview()
        gui.ignore.set(True)
        assert gui.preview() and len(gui.skipped)==4, gui.status.get()
        assert any("duplicate" in msg for msg in gui.skipped)
        gui.report.invoke()
        assert tuple(gui.program.cget("values"))==(app.AUTO,"GAME")
        gui.ignore.set(False)
        assert not gui.preview()
        gui.ignore.set(True)
        assert gui.preview(),gui.status.get()
        gui.go.invoke()
        assert art.with_suffix(".crt").exists()
        print("Ignore warnings and filtered autostart list passed")
        gui.output.set(str(Path(temp)/"menu-test"))
        gui.menu.set(True)
        assert gui.preview(),gui.status.get()
        assert len(gui.menu_rows)==1
        many=Path(temp)/"Many"
        many.mkdir()
        for n in range(8):
            (many/f"DEMO{n}.prg").write_bytes(bytes.fromhex("0108 0b08 0a00 9e32303631 00 0000 ea60"))
        gui.select(many)
        gui.format.set("All three")
        assert gui.preview(),gui.status.get()
        assert len(gui.menu_rows)==7 and gui.menu_rows[0][1].get()=="$080D"
        gui.menu_rows[0][1].set("$3000")
        assert not gui.preview()
        gui.menu_rows[0][1].set("$080E")
        assert gui.preview(),gui.status.get()
        gui.go.invoke()
        assert len(gui.last)==4,gui.status.get()
        data=many.with_suffix(".menu.prg").read_bytes()
        assert int.from_bytes(data[530:532],"little")==0x080e
        gui.menu.set(False)
        assert gui.preview() is None or not gui.settings().get("menu")
        print("Menu filtering, refresh, SYS and manual JMP passed")
finally:
    root.destroy()
