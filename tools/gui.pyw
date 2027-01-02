"""T64Loader desktop builder. Run with Python 3.10+ and Tk."""
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import t64cart as tc

PAPER, WHITE, INK, SOFT = "#f0f3f9", "#ffffff", "#192344", "#536380"
PURPLE, TINT, LINE, MINT = "#5146ca", "#eae8ff", "#d9dfed", "#118279"
WARN = "#ad352e"
AUTO = "Automatic (!HHHH)"
FORMATS = {"CRT   ·   Cartridge": "crt", "BIN   ·   Raw segment": "bin",
           "T64   ·   Tape only": "t64", "CRT + T64": "both", "All three": "all"}
FEATURE_LABELS = ["C128  2 MHz", "Border flicker", "Colour RAM", "SA 0 relocation", "Directory ($)","Drive 8 fallback"]


class Builder:
    def __init__(self, root):
        self.root = root
        root.title("T64Loader V6.2 + V7.2   /   Magic Desk cartridge builder")
        root.configure(bg=PAPER)
        self.pending = None
        self.cache = None
        self.previous_prg = AUTO
        self.last = None
        self.source = tk.StringVar()
        self.output = tk.StringVar()
        self.version = tk.StringVar()
        self.title = tk.StringVar(value="T64LOADER")
        self.profile = tk.StringVar(value="compact")
        self.kind = tk.StringVar(value="v6")
        self.format = tk.StringVar(value=next(iter(FORMATS)))
        self.limit = tk.StringVar(value="10")
        self.bank = tk.StringVar(value="0")
        self.size = tk.StringVar(value="Auto")
        self.ram = tk.StringVar(value="$033C")
        self.launch = tk.StringVar(value=AUTO)
        self.pc = tk.StringVar()
        self.force = tk.BooleanVar()
        self.ignore = tk.BooleanVar()
        self.skipped = []
        self.flags = {key:tk.BooleanVar() for key in tc.FEATURES}
        self.status = tk.StringVar()
        self.summary = tk.StringVar()
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), background=WHITE, foreground=INK)
        for t in ("TEntry","TCombobox","TSpinbox"):
            style.configure(t, padding=5, foreground=INK, bordercolor=LINE,
                            lightcolor=WHITE, darkcolor=WHITE, fieldbackground=WHITE)
            style.map(t,fieldbackground=[("readonly",WHITE),("disabled",PAPER)],
                      bordercolor=[("focus",PURPLE)], selectbackground=[("readonly",WHITE)],
                      selectforeground=[("readonly",INK)])
        style.configure("TCheckbutton", padding=3, background=WHITE, indicatorbackground=WHITE)
        style.map("TCheckbutton",background=[("active",TINT)],indicatorbackground=[("selected",PURPLE)])
        root.option_add("*Font", ("Segoe UI",10))
        self.header()
        bottom = tk.Frame(root,bg=WHITE,padx=22,pady=13)
        bottom.pack(side="bottom",fill="x")
        self.go = self.button(bottom,"Build cartridge",self.build,True)
        self.go.pack(side="right",ipadx=12)
        self.note = tk.Label(bottom,textvariable=self.status,fg=SOFT,bg=WHITE,justify="left",anchor="w")
        self.note.pack(side="left",fill="x",expand=True,padx=(0,12))
        self.note.bind("<Configure>",lambda e:self.note.configure(wraplength=max(200,e.width-4)))
        view = tk.Canvas(root,bg=PAPER,highlightthickness=0)
        bar = ttk.Scrollbar(root,command=view.yview)
        view.configure(yscrollcommand=bar.set)
        bar.pack(side="right",fill="y")
        view.pack(fill="both",expand=True)
        body = tk.Frame(view,bg=PAPER,padx=18,pady=12)
        window = view.create_window(0,0,anchor="nw",window=body)
        view.bind("<Configure>",lambda e:view.itemconfigure(window,width=e.width))
        body.bind("<Configure>",lambda e:view.configure(scrollregion=view.bbox("all")))
        root.bind("<MouseWheel>",lambda e:view.yview_scroll(-1 if e.delta>0 else 1,"units")
                  if body.winfo_height()>view.winfo_height() and e.widget.winfo_class() not in ("TCombobox","TSpinbox") else None)
        body.columnconfigure(0,weight=1,uniform="col")
        body.columnconfigure(1,weight=1,uniform="col")
        io = self.card(body,0,0,"Source & output",2)
        io.columnconfigure(1,weight=1)
        self.text(io,"Input").grid(row=1,column=0,sticky="w",padx=(0,12))
        self.entry(io,self.source).grid(row=1,column=1,sticky="ew",pady=3)
        self.button(io,"Folder…",self.folder).grid(row=1,column=2,padx=(8,0),sticky="ew")
        self.button(io,"Image…",self.image).grid(row=1,column=3,padx=(6,0),sticky="ew")
        self.text(io,"Output file").grid(row=2,column=0,sticky="w")
        self.entry(io,self.output).grid(row=2,column=1,sticky="ew",pady=3)
        self.button(io,"Browse…",self.save_as).grid(row=2,column=2,columnspan=2,padx=(8,0),sticky="ew")
        self.text(io,"Cartridge title").grid(row=3,column=0,sticky="w",padx=(0,12))
        line=tk.Frame(io,bg=WHITE)
        line.grid(row=3,column=1,columnspan=3,sticky="ew",pady=(4,0))
        self.entry(line,self.title).pack(side="left",fill="x",expand=True)
        self.combo(line,self.format,list(FORMATS),19).pack(side="left",padx=10)
        ttk.Checkbutton(line,text="Overwrite",variable=self.force).pack(side="left")
        ttk.Checkbutton(line,text="Ignore warnings",variable=self.ignore).pack(side="left",padx=(8,0))
        self.report=self.button(bottom,"Skipped files",self.show_skipped)
        self.ignore.trace_add("write",self.warning_changed)
        left = self.card(body,1,0,"Loader")
        right = self.card(body,1,1,"Memory layout")
        for pane in (left,right):
            pane.columnconfigure(0,weight=1,uniform="a")
            pane.columnconfigure(1,weight=1,uniform="a")
        for col,(label,key) in enumerate([("V6.2  ·  Loader only","v6"),("V7.2  ·  Loader + channels","mdx")]):
            tk.Radiobutton(left,text=label,variable=self.kind,value=key,command=self.change_kind,
                           indicatoron=False,relief="flat",offrelief="flat",bg=PAPER,fg=INK,
                           selectcolor=TINT,activebackground=TINT,font=("Segoe UI",10,"bold"),
                           pady=7,highlightthickness=1,highlightbackground=LINE).grid(
                           row=1,column=col,sticky="ew",padx=(0,4))
        self.label_pair(left,2,"Profile","Channel slots")
        self.profiles=self.combo(left,self.profile,(),14)
        self.profiles.grid(row=3,column=0,sticky="ew",padx=(0,9))
        self.profiles.bind("<<ComboboxSelected>>", self.preset)
        self.channels=self.combo(left,self.limit,[str(i) for i in range(1,11)],7)
        self.channels.grid(row=3,column=1,sticky="ew")
        for i,(name,var) in enumerate(self.flags.items()):
            ttk.Checkbutton(left,text=FEATURE_LABELS[i],variable=var).grid(
                row=4+i//2,column=i%2,sticky="w",pady=(9 if i<2 else 1,1))
        self.button(left,"Reset options",self.preset).grid(row=10,column=1,sticky="w")
        self.label_pair(left,7,"Autostart PRG","Entry address (hex)")
        self.program=self.combo(left,self.launch,[AUTO],16)
        self.program.grid(row=8,column=0,sticky="ew",padx=(0,9))
        self.address=self.entry(left,self.pc)
        self.address.grid(row=8,column=1,sticky="ew")
        self.entry_hint=self.text(left,"",9)
        self.entry_hint.grid(
            row=9,column=0,columnspan=2,sticky="w",pady=(5,0))
        self.single_widgets=[w for row in (7,8,9) for w in left.grid_slaves(row=row)]
        self.menu=tk.BooleanVar(value=False)
        self.menu_rows=[]
        ttk.Checkbutton(left,text="Create Loader Menu",variable=self.menu).grid(
            row=10,column=0,sticky="w",pady=(7,2))
        self.menu_panel=ttk.Frame(left)
        self.menu_panel.columnconfigure(0,weight=1)
        self.menu.trace_add("write",self.toggle_menu)
        self.label_pair(right,1,"Start bank","ROM size (KiB)")
        self.entry(right,self.bank).grid(row=2,column=0,sticky="ew",padx=(0,9))
        self.combo(right,self.size,["Auto","64","128","256","512","1024"],10).grid(row=2,column=1,sticky="ew")
        self.text(right,"Resident RAM address (hex)").grid(row=3,column=0,columnspan=2,sticky="w",pady=(8,3))
        self.entry(right,self.ram).grid(row=4,column=0,sticky="ew",padx=(0,9))
        self.button(right,"Use tape buffer",lambda:self.ram.set("$033C")).grid(row=4,column=1,sticky="ew")
        self.map=tk.Canvas(right,bg=WHITE,height=157,width=300,highlightthickness=0)
        self.map.grid(row=5,column=0,columnspan=2,sticky="ew",pady=(7,0))
        self.map.bind("<Configure>",self.schedule)
        tk.Label(right,textvariable=self.summary,fg=INK,justify="left",bg=WHITE,anchor="w",
                 font=("Segoe UI",9)).grid(row=6,column=0,columnspan=2,sticky="ew")
        self.priority=ttk.Frame(right)
        self.priority.grid(row=7,column=0,columnspan=2,sticky="ew",pady=(8,0))
        self.priority.columnconfigure(0,weight=1)
        self.text(self.priority,"Prefer drive 8 for selected files",10).grid(row=0,column=0,sticky="w")
        self.text(self.priority,"Click to toggle. Missing on disk? Use the cartridge.",9).grid(
            row=1,column=0,columnspan=2,sticky="w",pady=(2,5))
        self.disk_names=tk.Listbox(self.priority,height=5,selectmode="multiple",exportselection=False,
            bg=WHITE,fg=INK,selectbackground=PURPLE,selectforeground=WHITE,font=("Consolas",10),
            activestyle="none",highlightthickness=1,highlightbackground=LINE,relief="flat")
        self.disk_names.grid(row=2,column=0,sticky="ew")
        scroll=ttk.Scrollbar(self.priority,command=self.disk_names.yview)
        scroll.grid(row=2,column=1,sticky="ns")
        self.disk_names.configure(yscrollcommand=scroll.set)
        self.disk_names.bind("<<ListboxSelect>>",self.schedule)
        self.priority.grid_remove()
        for var in (self.output,self.title,self.profile,self.format,self.limit,self.size,self.bank,
                    self.ram,self.launch,self.pc,self.force,*self.flags.values()):
            var.trace_add("write",self.schedule)
        self.source.trace_add("write",self.source_changed)
        self.launch.trace_add("write",self.suggest_entry)
        self.suggest_entry()
        self.change_kind()
        root.update_idletasks()
        sw,sh=root.winfo_screenwidth(),root.winfo_screenheight()
        width=min(sw-24,max(960,body.winfo_reqwidth()+60))
        height=min(sh-80,body.winfo_reqheight()+155)
        root.geometry(f"{width}x{height}")
        root.minsize(min(width,900),min(height,540))
        root.bind("<Control-Return>",lambda e:self.go.invoke())

    def header(self):
        top=tk.Frame(self.root,bg=INK,padx=23,pady=12)
        top.pack(fill="x")
        icon=tk.Canvas(top,width=42,height=40,bg=INK,highlightthickness=0)
        icon.pack(side="left",padx=(0,12))
        icon.create_rectangle(1,1,40,32,fill="#a9a4ff",outline="")
        icon.create_rectangle(6,5,35,19,fill=INK,outline="")
        for i in range(6):
            icon.create_rectangle(6+i*5,32,9+i*5,38,fill="#efc177",outline="")
        for i,c in enumerate(("#78e3ca","#f9bf79","#fb7aa4")):
            icon.create_rectangle(10+7*i,9,15+7*i,15,fill=c,outline="")
        tk.Label(top,text="T64Loader",fg=WHITE,bg=INK,font=("Segoe UI",19,"bold")).pack(side="left")
        tk.Label(top,textvariable=self.version,fg="#78e3ca",bg=INK,
                 font=("Segoe UI",10,"bold")).pack(side="left",padx=16)
        tk.Label(top,text="MAGIC DESK    /    CARTRIDGE BUILDER",fg="#bdc7e9",bg=INK,
                 font=("Segoe UI",9,"bold")).pack(side="right")

    def card(self,parent,row,col,label,span=1):
        pane=tk.Frame(parent,bg=WHITE,highlightthickness=1,highlightbackground=LINE,padx=16,pady=11)
        pane.grid(row=row,column=col,columnspan=span,sticky="nsew",padx=5,pady=5)
        tk.Label(pane,text=label,bg=WHITE,fg=INK,font=("Segoe UI",12,"bold")).grid(
            row=0,column=0,columnspan=2,sticky="w",pady=(0,6))
        return pane

    def button(self,parent,text,command,primary=False):
        return tk.Button(parent,text=text,command=command,relief="flat",bd=0,padx=12,pady=6,cursor="hand2",
                         bg=PURPLE if primary else TINT,fg=WHITE if primary else PURPLE,
                         activebackground="#393390" if primary else "#d7d2ff",disabledforeground="#a8a9cd",
                         activeforeground=WHITE if primary else PURPLE,font=("Segoe UI",10,"bold"))

    def text(self,parent,text,size=10):
        return tk.Label(parent,text=text,bg=WHITE,fg=SOFT,font=("Segoe UI",size))

    def entry(self,parent,var):
        return ttk.Entry(parent,textvariable=var,width=12)

    def combo(self,parent,var,values,width):
        return ttk.Combobox(parent,textvariable=var,values=values,state="readonly",width=width)

    def label_pair(self,parent,row,a,b):
        for i,text in enumerate((a,b)):
            self.text(parent,text).grid(row=row,column=i,sticky="w",pady=(8,3))

    def change_kind(self):
        mdx=self.kind.get()=="mdx"
        choices=tc.CHANNELS if mdx else ("compact","standard","fast","full")
        self.profiles.configure(values=choices)
        self.channels.configure(state="readonly" if mdx else "disabled")
        self.profile.set(choices[0])
        self.preset()

    def preset(self,event=None):
        mask=tc.DEFAULTS[self.profile.get()]
        for i,var in enumerate(self.flags.values()):
            var.set(bool(mask & (1<<i)))

    def folder(self):
        self.select(filedialog.askdirectory(title="Choose a folder of PRG, SEQ or REL files"))

    def image(self):
        self.select(filedialog.askopenfilename(title="Open a tape or disk image",
            filetypes=[("Tape and disk images","*.t64 *.d64 *.d81"),("All files","*.*")]))

    def select(self,name):
        if not name:
            return
        path=Path(name)
        self.source.set(str(path))
        stem=path.stem if path.is_file() else path.name
        self.output.set(str(path.parent/(stem+"-cart" if path.suffix.lower()==".t64" else stem)))
        self.title.set("".join(c for c in stem.upper() if c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -._")[:24].strip() or "T64LOADER")

        try:
            files=self.scan(path.resolve())
            self.kind.set("mdx" if path.suffix.lower() in (".d64",".d81") or any(not f.prg for f in files) else "v6")
            self.change_kind()
        except (ValueError,OSError) as exc:
            self.notice(str(exc),WARN)

    def source_changed(self,*args):
        # Clear old results immediately, even during a partial path edit.
        if self.cache is not None:
            self.previous_prg=self.launch.get()
        self.cache=None
        self.menu_entries([])
        self.disk_names.delete(0,"end")
        self.skipped=[]
        self.report.pack_forget()
        self.program.configure(values=[AUTO],state="disabled")
        self.launch.set(AUTO)
        self.address.configure(state="disabled")
        self.go.configure(state="disabled")
        self.force.set(False)
        self.schedule()

    def warning_changed(self,*args):
        self.go.configure(state="disabled")
        self.schedule()

    def show_skipped(self):
        window=tk.Toplevel(self.root)
        window.title("Skipped files")
        window.transient(self.root)
        box=tk.Text(window,width=76,height=16,wrap="word",padx=14,pady=12,
                    bg=WHITE,fg=INK,relief="flat",spacing3=6)
        scroll=ttk.Scrollbar(window,command=box.yview)
        scroll.pack(side="right",fill="y")
        box.configure(yscrollcommand=scroll.set)
        box.pack(fill="both",expand=True)
        box.insert("1.0","\n".join(self.skipped))
        box.configure(state="disabled")
        window.bind("<Escape>",lambda event:window.destroy())

    def save_as(self):
        base=Path(self.output.get() or "cartridge")
        name=filedialog.asksaveasfilename(title="Choose output filename without extension",
            initialfile=base.name,initialdir=str(base.parent),confirmoverwrite=False)
        if name:
            self.output.set(name)

    def toggle_menu(self,*args):
        on=self.menu.get()
        for widget in self.single_widgets:
            widget.grid_remove() if on else widget.grid()
        if on:
            self.menu_panel.grid(row=11,column=0,columnspan=2,sticky="ew")
        else:
            self.menu_panel.grid_remove()
        self.schedule()

    def menu_entries(self,files):
        previous=dict(self.menu_rows)
        self.menu_rows=[]
        panel=self.menu_panel
        for child in panel.winfo_children():
            child.destroy()
        for col,label in enumerate(("Program","From","JMP (hex)")):
            self.text(panel,label,9).grid(row=0,column=col,sticky="w",padx=(0,8))
        for i,(file,pc,source) in enumerate(tc.menu_choices(files),1):
            value=tk.StringVar(value=previous[file].get() if file in previous else f"${pc:04X}")
            value.trace_add("write",self.schedule)
            self.menu_rows.append((file,value))
            self.text(panel,f"{i}   {file.name.decode()}",9).grid(row=i,column=0,sticky="w")
            self.text(panel,source,9).grid(row=i,column=1,sticky="w",padx=(0,8))
            self.entry(panel,value).grid(row=i,column=2,pady=1,sticky="ew")
        if self.menu_rows:
            self.text(panel,"Check load addresses before launch. JMP only.",9).grid(
                row=8,column=0,columnspan=3,sticky="w",pady=(5,0))

    def suggest_entry(self,*args):
        selected=self.launch.get()
        hint="Select a PRG to look for a BASIC SYS address."
        value=""
        if selected==AUTO and self.cache:
            first=self.cache[1][0]
            if first.name.startswith(b"!"):
                hint=f"Automatic  →  JMP ${first.name[1:5].decode()} from {first.name.decode()}"
            else:
                hint="Starts BASIC. Select a PRG to check for SYS."
        if selected!=AUTO and self.cache:
            file=next((f for f in self.cache[1] if f.name.decode()==selected),None)
            if file:
                pc=tc.basic_sys(file)
                if pc is not None:
                    value=f"${pc:04X}"
                    hint=f"BASIC SYS {pc}  →  JMP {value}    ·    Editable suggestion"
                else:
                    hint=f"Blank uses the PRG load address ${file.start:04X}."
        self.entry_hint.configure(text=hint)
        self.pc.set(value)

    def scan(self,path,refresh=False):
        ignore=self.ignore.get()
        if refresh or self.cache is None or self.cache[0]!=path or self.cache[2]!=ignore:
            skipped=[]
            self.report.pack_forget()

            try:
                files=tc.collect(path,"channels",ignore_warnings=ignore,skipped=skipped)
            except (OSError,ValueError):
                if self.cache is not None:
                    self.source_changed()
                raise
            finally:
                self.skipped=skipped
                if skipped:
                    self.report.configure(text=f"{len(skipped)} skipped…")
                    self.report.pack(side="right",before=self.note,padx=8)
            old=self.cache
            self.cache=(path,files,ignore)
            self.menu_entries(files)
            selected_names=set(self.preferred_names())
            self.disk_names.delete(0,"end")
            for i,f in enumerate(files):
                name=f.name.decode()
                self.disk_names.insert("end",name)
                if name in selected_names:
                    self.disk_names.selection_set(i)
            if ignore and old is None and self.kind.get()=="v6" and (
                    path.suffix.lower() in (".d64",".d81") or any(not f.prg for f in files)):
                self.kind.set("mdx")
                self.change_kind()
            choices=[AUTO]+[f.name.decode() for f in files if f.prg]
            self.program.configure(values=choices,state="readonly")
            selected=self.previous_prg if old is None else self.launch.get()
            self.previous_prg=AUTO
            if selected not in choices:
                selected=AUTO
            # Reuse the name only. An address belongs to the exact PRG bytes.
            def selected_file(items):
                return next((f for f in items if f.name.decode()==selected),None)
            if (old is None or old[0]!=path or selected!=self.launch.get()
                    or selected_file(old[1])!=selected_file(files)
                    or (selected==AUTO and old[1][0]!=files[0])):
                self.launch.set(selected)
        return self.cache[1]

    def schedule(self,*args):
        if self.pending is not None:
            self.root.after_cancel(self.pending)
        self.pending=self.root.after(120,self.preview)

    def notice(self,text,color=SOFT):
        self.status.set(text)
        self.note.configure(fg=color)

    def preferred_names(self):
        return [self.disk_names.get(i) for i in self.disk_names.curselection()]

    def settings(self):
        profile=self.profile.get()
        spec=None
        if not self.menu.get() and self.launch.get()!=AUTO:
            spec=self.launch.get()
            if self.pc.get().strip():
                spec+=":"+hex(int(self.pc.get().strip().removeprefix("$"),16))
        address=self.ram.get().strip().removeprefix("$")
        options=dict(profile=profile, max_channels=int(self.limit.get()) if profile in tc.CHANNELS else None,
            ram_start=int(address,16), start_bank=tc.number(self.bank.get()), format=FORMATS[self.format.get()],
            title=self.title.get().strip(), autostart=spec, force=self.force.get(), ignore_warnings=self.ignore.get(),
            size=None if self.size.get()=="Auto" else tc.capacity(self.size.get()))
        if self.menu.get():
            addresses={}
            for file,value in self.menu_rows:
                name=file.name.decode()
                try:
                    addresses[name]=int(value.get().strip().removeprefix("$"),16)
                except ValueError:
                    raise ValueError(f"Enter a hexadecimal JMP address for {name}.") from None
            options.update(menu=True,menu_addresses=addresses)
        options.update({name:var.get() for name,var in self.flags.items()})
        if options["drive8_fallback"] and options["format"]!="t64":
            options["disk_first"]=self.preferred_names()
        return options

    def draw(self,start,ram,mdx):
        c=self.map
        c.delete("all")
        width=max(280,c.winfo_width()-6)
        mono=("Consolas",10)
        label=("Segoe UI",9)
        def text(x,y,value,colour=INK,anchor="w",font=label):
            c.create_text(x,y,text=value,anchor=anchor,fill=colour,font=font)
        inside=0x33c<=start<0x400
        text(2,12,"Tape buffer",font=("Segoe UI",10,"bold"))
        text(width,12,f"{196-(ram if inside else 0)} of 196 bytes free",MINT,"e")
        parts=([("Entry & exit code",71),("Shared state",14),("Channel slots",ram-85)]
               if mdx else [("Resident code",ram-16),("Filename",16)])
        if not mdx and self.flags["drive8_fallback"].get():
            parts=[("Boot / filename",16),("Resident code",ram-16)]
        if ram==0:
            parts=[]
        def x(addr):
            return 2+(width-2)*(addr-0x33c)/196
        c.create_rectangle(2,30,width,52,fill="#e1e7f2",outline="")
        pos=start
        for i,((name,count),color) in enumerate(zip(parts,(PURPLE,"#258899","#d38a35"))):
            if inside:
                c.create_rectangle(x(pos),30,x(pos+count),52,fill=color,outline="")
            y=92+i*23
            c.create_rectangle(3,y-5,13,y+5,fill=color,outline="")
            text(21,y,name)
            text(width*.51,y,f"${pos:04X}–${pos+count-1:04X}",font=mono)
            text(width,y,f"{count} B",SOFT,"e",mono)
            pos+=count
        for idx in range(16,196,16):
            c.create_line(x(0x33c+idx),30,x(0x33c+idx),36,fill=WHITE)
        text(2,66,"$033C",SOFT,font=mono)
        text(width,66,"$03FF",SOFT,"e",mono)
        if not inside and ram:
            text(width*.5,41,"Loader relocated",SOFT,"center")
        if not ram:
            text(2,100,"Tape export uses no cartridge RAM.",SOFT)

    def preview(self):
        if self.pending is not None:
            self.root.after_cancel(self.pending)
            self.pending=None
        self.go.configure(state="disabled")
        self.summary.set("")
        self.map.delete("all")
        self.version.set("T64 export" if FORMATS[self.format.get()]=="t64" else
                         tc.version_label(self.profile.get(),self.flags["drive8_fallback"].get(),
                                          self.preferred_names()))
        try:
            source=self.source.get().strip()
            if source:
                path=Path(source).expanduser().resolve()
                files=self.scan(path)
            self.address.configure(state="disabled" if self.launch.get()==AUTO else "normal")
            opt=self.settings()
            if opt["format"]!="t64":
                self.version.set(tc.version_label(opt["profile"],opt["drive8_fallback"],opt.get("disk_first")))
            if "disk_first" in opt:
                self.priority.grid()
            else:
                self.priority.grid_remove()
            profile=opt["profile"]
            prefix,ram,_=tc.configure(profile,opt["max_channels"],opt["start_bank"],
                ram_start=opt["ram_start"],disk_first=opt.get("disk_first"),**{k:opt[k] for k in tc.FEATURES})
            tape=opt["format"]=="t64"
            self.go.configure(text="Export tape" if tape else "Build cartridge")
            self.draw(opt["ram_start"],0 if tape else ram,profile in tc.CHANNELS)
            description="" if tape else f"{ram} B RAM    /    {len(prefix):,} B prefix"
            self.summary.set(description)
            if not source:
                self.notice("Choose a folder or a T64, D64 or D81 image to begin.")
                return None
            if not self.output.get().strip():
                raise ValueError("Choose an output filename.")
            base=Path(self.output.get().strip()).expanduser()
            if base.suffix.lower() in (".t64",".bin",".crt"):
                base=base.with_suffix("")
            files,paths,outputs,_,_,slots,size=tc.prepare(path,base,cached=files,**opt)
            if tape:
                self.summary.set(f"{len(files)} files    /    {len(outputs['t64']):,} B tape")
            else:
                first=opt["start_bank"]
                last=first+size//8192-1
                self.summary.set(description+f"    /    {len(files)} of {slots} files\n"
                                 f"Banks ${first:02X}–${last:02X}    /    {size//1024} KiB segment")
            status="Ready to write "+"  +  ".join(p.name for p in paths.values())
            if opt.get("disk_first"):
                status+=". Disk first: "+", ".join(opt["disk_first"][:3])
                if len(opt["disk_first"])>3:
                    status+=f" (+{len(opt['disk_first'])-3})"
            if not tape and opt["ram_start"]>=0x800:
                status+=". Reserve this RAM in your program and check runtime destinations."
            self.notice(status)
            self.go.configure(state="normal")
            return path,base,opt,paths
        except (OSError,ValueError,KeyError) as exc:
            self.notice(str(exc),WARN)
            return None

    def build(self):
        # Refresh the input without discarding manual edits for unchanged files.
        try:
            if self.source.get().strip():
                self.scan(Path(self.source.get().strip()).expanduser().resolve(),refresh=True)
        except (OSError,ValueError) as exc:
            self.notice(str(exc),WARN)
            return
        plan=self.preview()
        if not plan:
            return
        source,base,options,paths=plan
        existing=[str(p) for p in paths.values() if p.exists()]
        if existing and not messagebox.askyesno("Replace output files?",
                "Replace these files?\n\n"+"\n".join(existing),parent=self.root):
            return
        self.go.configure(state="disabled")
        self.root.configure(cursor="watch")
        self.root.update_idletasks()
        try:
            # Use exactly the entries from the mandatory fresh scan above.
            tc.build(source,base,cached=self.cache[1],**options)
            self.last=list(paths.values())
            self.notice("Created "+"  +  ".join(p.name for p in self.last),MINT)
            result=f"\n\nSkipped {len(self.skipped)} entries. See the skipped files list for details." if self.skipped else ""
            messagebox.showinfo("Conversion complete","Created\n\n"+"\n".join(str(p) for p in self.last)+result,
                                parent=self.root)
        except (ValueError,OSError) as exc:
            self.notice(str(exc),WARN)
            self.go.configure(state="normal")
        finally:
            self.root.configure(cursor="")


def desktop():
    root=tk.Tk()
    Builder(root)
    root.mainloop()


if __name__=="__main__":
    desktop()
