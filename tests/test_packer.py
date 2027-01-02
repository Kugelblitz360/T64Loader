from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import t64cart as tc


class Packer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "game"
        self.root.mkdir()

    def add(self, name="ONE.prg", data=b"\x01\x08ABC"):
        (self.root / name).write_bytes(data)

    def pack(self, profile="compact", **kwargs):
        return tc.build(self.root, self.root, profile, **kwargs)

    def test_header_and_offsets(self):
        self.add()
        self.add("!1000.prg", b"\0\x10\x60\xea")
        _, t, c = self.pack()
        raw = t.read_bytes()
        self.assertEqual(raw[:32], b"C64S tape image file".ljust(32, b"\0"))
        self.assertEqual(struct.unpack_from("<HHHH", raw, 32), (257, 2, 2, 0))
        self.assertEqual(raw[40:64], b"T64LOADER".ljust(24))
        self.assertEqual(raw[64:80], bytes.fromhex("01820010021000008000000000000000"))
        self.assertEqual(raw[80:96], b"!1000".ljust(16))
        self.assertEqual(raw[96:112], bytes.fromhex("01820108040800008200000000000000"))
        self.assertEqual(raw[128:], b"\x60\xeaABC")
        self.assertEqual(c.read_bytes()[80+512:80+512+len(raw)], raw)

    def test_chip_layout(self):
        self.add("BIG.prg", b"\x00\x04" + bytes(range(256))*250)
        self.add("TWO.prg", b"\0\x20" + bytes(9500))
        _, t, c = self.pack("full")
        raw = c.read_bytes()
        self.assertEqual(raw[:16], b"C64 CARTRIDGE   ")
        self.assertEqual(raw[16:26], bytes.fromhex("00000040010000130001"))
        data = bytearray()
        for i in range(16):
            p = 64 + i*8208
            self.assertEqual(struct.unpack_from(">4sIHHHH", raw, p),
                             (b"CHIP", 8208, 0, i, 0x8000, 8192))
            data.extend(raw[p+16:p+8208])
        self.assertEqual(data[768:768+t.stat().st_size], t.read_bytes())

    def test_bad_names(self):
        for name in ("", " A", "A ", "Ö", "A:B", "A,B", "*", "$", "?", "A"*17, "ß"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                tc.encoded(name, 16)

    def test_name_collision(self):
        self.add()
        self.add("one.seq", b"XY")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.pack("channels")

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            self.pack()
        for content in (b"", b"\0\x04Z", b"\xff\x03ABC", b"\xff\xffAB"):
            self.add(data=content)
            with self.assertRaises(ValueError):
                self.pack()
        self.assertFalse(self.root.with_suffix(".t64").exists())

    def test_autostart(self):
        self.add("!2000.prg")
        with self.assertRaisesRegex(ValueError, "outside"):
            self.pack()

    def test_preserve_outputs(self):
        self.add()
        _, t, c = self.pack()
        c.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            self.pack()
        self.assertEqual(c.read_bytes(), b"keep")
        self.pack(force=True)
        self.assertTrue(c.read_bytes().startswith(b"C64 CARTRIDGE"))

    def test_rel_table(self):
        self.add("db.4.rel", b"12345678")
        with self.assertRaises(ValueError):
            self.pack()
        _, t, c = self.pack("channels")
        self.assertEqual(t.read_bytes()[64:66], b"\x01\x81")
        self.assertEqual(t.read_bytes()[96:], b"12345678")
        rom = c.read_bytes()[80:80+8192]
        self.assertEqual(rom[2040:2048], b"MDX2MIR1")
        self.assertEqual(rom[2048+24+17], 4)
        self.assertNotIn(b"C64S tape image file", rom)
        self.assertIn(b'"DB"', c.read_bytes())

    def test_bad_record(self):
        self.add("DB.4.rel", b"partial")
        with self.assertRaisesRegex(ValueError, "partial"):
            self.pack("channels")

    def test_channel_ram(self):
        self.add(data=b"\x00\xc0" + b"A" * 2048)
        _, tape, _ = self.pack("channels")
        self.assertEqual(tape.read_bytes()[66:70], bytes.fromhex("00c000c8"))

    def test_directory_limit(self):
        for i in range(255):
            self.add(f"{i}.prg")
        with self.assertRaisesRegex(ValueError, "254"):
            self.pack("channels")

    def test_cartridge_limit(self):
        with self.assertRaises(ValueError):
            tc.cartridge(bytes(512), bytes(1 << 20))

    def test_address_end(self):
        self.add(data=b"\xfe\xffAB")
        _, t, _ = self.pack()
        self.assertEqual(t.read_bytes()[66:70], b"\xfe\xff\0\0")


    def test_native_index(self):
        self.add("!2000.prg", b"\x00\x20" + bytes(range(256))*35 + b"END")
        self.add("MORE.seq", b"XY"*161)
        self.add("DATA.8.rel", b"12345678"*257)
        for profile in tc.CHANNELS:
            files, _, crt = self.pack(profile, force=True)
            data = crt.read_bytes()
            rom = b"".join(data[p+16:p+8208] for p in range(64, len(data), 8208))
            self.assertEqual(rom[2048:2051], b"\x04\x00\x20")
            for i, f in enumerate(files, 1):
                name, typ, rec, addr, size, bank, page = tc.INDEX.unpack_from(rom, 2048+i*24)
                self.assertEqual(name.rstrip(), f.name)
                self.assertEqual((typ, rec, addr, size),
                                 (254 if f.prg else 0, f.record, f.start, len(f.data)))
                self.assertTrue(128 <= page < 160)
                location = 8192*bank + (page-128)*256
                self.assertGreaterEqual(page, 129)
                actual = b"".join(rom[pos:pos+256] for pos in range(location, len(rom), 256)
                                  if pos % 8192)
                self.assertEqual(actual[:size], f.data)
            for pos in range(8192,len(rom),8192):
                self.assertEqual(rom[pos:pos+256], rom[:256])

    def test_manual_channel_limits(self):
        self.add()
        variants = set()
        for profile in tc.CHANNELS:
            self.assertEqual(tc.read_loader(profile), tc.read_loader(profile, 10))
            for n in range(1, 11):
                _, _, crt = self.pack(profile, max_channels=n, force=True)
                loader = crt.read_bytes()[80:2128]
                self.assertEqual(loader, tc.read_loader(profile, n))
                variants.add(loader)
            for n in (0, 11):
                with self.assertRaisesRegex(ValueError, "max-channels"):
                    self.pack(profile, max_channels=n, force=True)
        self.assertEqual(len(variants), 20)
        with self.assertRaisesRegex(ValueError, "max-channels"):
            self.pack("compact", max_channels=3, force=True)

    def test_patch_equivalence(self):
        for profile, family in (("compact","512"), ("full","Full")):
            for n in (0,8,10,11):
                path = tc.ROOT / "bin" / f"T64Loader_V6_{family}_Bank{n:02X}.bin"
                self.assertEqual(tc.read_loader(profile, start_bank=n), path.read_bytes())
        for profile, suffix in (("channels",""), ("channels-fast","_C128")):
            self.assertEqual(tc.read_loader(profile), (tc.ROOT/"bin"/f"T64Loader_Channels{suffix}.bin").read_bytes())
        self.assertEqual(tc.read_loader("fast", c128_fast=False),tc.read_loader("standard"))
        self.assertEqual(tc.read_loader("channels", c128_fast=True),tc.read_loader("channels-fast"))

    def test_features_and_ram(self):
        for profile in tc.DEFAULTS:
            for mask in range(1 << len(tc.FEATURES)):
                flags = {k: bool(mask & (1<<i)) for i,k in enumerate(tc.FEATURES)}
                for bank in (0,1,127):
                    loader,ram,actual = tc.configure(profile, start_bank=bank, **flags)
                    self.assertEqual(actual,mask)
                    if profile in tc.CHANNELS:
                        self.assertEqual(ram,125)
                        self.assertIn(len(loader),(2048,2304))
                    else:
                        self.assertLessEqual(ram,196)
                        self.assertIn(len(loader),(512,768))

    def test_bank_segment(self):
        self.add("GAME.prg",b"\0\x10"+bytes(9000))
        for profile in ("compact","channels-fast"):
            _,t,c=self.pack(profile,start_bank=11,format="all",size=262144,force=True)
            data=c.read_bytes()
            rom=b"".join(data[i+16:i+8208] for i in range(64,len(data),8208))
            raw=self.root.with_suffix(".bin").read_bytes()
            self.assertEqual(len(rom),262144)
            self.assertEqual(len(raw),16384)
            self.assertEqual(raw,rom[11*8192:13*8192])
            self.assertEqual(rom[25],11)
            self.assertEqual(rom[8192:11*8192], b"\xff"*(10*8192))
            if profile=="compact":
                self.assertEqual(raw[512:512+t.stat().st_size],t.read_bytes())
            else:
                self.assertEqual(raw[:256],raw[8192:8448])
                self.assertEqual(raw[2048+24+22],11)

    def test_capacity_checks(self):
        self.add()
        for profile in ("full","channels"):
            self.pack(profile,start_bank=127,format="bin",force=True)
            for bank in (128,-1):
                with self.assertRaises(ValueError):
                    self.pack(profile,start_bank=bank,force=True)
            with self.assertRaises(ValueError):
                self.pack(profile,start_bank=8,size=65536,force=True)
        self.add("B.prg",b"\0\x10"+bytes(8192))
        for profile in ("full","channels"):
            with self.assertRaises(ValueError):
                self.pack(profile,start_bank=127,force=True)

    def test_requested_formats(self):
        self.add()
        for fmt,exts in (("both","t64 crt"),("bin","bin"),("crt","crt"),("t64","t64"),("all","t64 crt bin")):
            base=self.root.parent/fmt
            tc.build(self.root,base,format=fmt)
            for suffix in ("t64","crt","bin"):
                self.assertEqual(base.with_suffix("."+suffix).exists(),suffix in exts.split())
        self.assertEqual([tc.number(s) for s in ("0A","A","10","0xA","$0a")],[10]*5)
        self.assertEqual(tc.capacity("1MiB"),1048576)
        with self.assertRaises(ValueError):
            tc.capacity("96K")

    def test_launch_by_name(self):
        self.add()
        self.add("TWO.prg",b"\0\x10ABC")
        for profile in ("standard","channels-fast"):
            files,t,c=self.pack(profile,autostart="two.prg:0x1002",force=True)
            self.assertEqual(files[0].name,b"TWO")
            self.assertEqual(t.read_bytes()[80:83],b"TWO")
            if profile=="channels-fast":
                self.assertEqual(c.read_bytes()[80+2049:80+2051],b"\x02\x10")
            for bad in ("NOPE","TWO:0x1003","TWO:0xFFF"):
                with self.assertRaises(ValueError):
                    self.pack(profile,autostart=bad,force=True)

    def test_mirror_capacity(self):
        loader = tc.read_loader("channels")
        for pages, banks in ((239, 8), (240, 16)):
            files = [tc.File(b"A", 0, bytes(pages*256), False)]
            body = tc.aligned_image(loader, files, b"TEST")
            self.assertEqual(len(tc.cartridge(loader, body)), 64 + banks*8208)
        files = [tc.File(str(i).encode(), 0, bytes(240*256), False) for i in range(16)]
        def packed(pages):
            last = tc.File(b"A", 0, bytes(pages*256), False)
            return tc.aligned_image(loader, files + [last], b"TEST")
        self.assertEqual(len(loader) + len(packed(117)), tc.LIMIT - 4)
        with self.assertRaisesRegex(ValueError, "1 MiB"):
            packed(118)

    def disk(self, ext):
        # Linked directory, a PRG and a REL payload spanning two nonadjacent sectors.
        raw = bytearray(174848 if ext == "d64" else 819200)
        directory = 358 if ext == "d64" else 1563
        t = 18 if ext == "d64" else 40
        sector = 1 if ext == "d64" else 3
        def put(index, content):
            raw[index*256:index*256+len(content)] = content
        put(directory, bytes([t, sector+1, 0x82, 1, 0]) + b"DEMO".ljust(16, b"\xa0"))
        put(directory+1, bytes([0, 255, 0xc4, 1, 2]) + b"DATA".ljust(16, b"\xa0") +
            bytes([1, 9, 8]))
        put(0, b"\x00\x06\x01\x08ABC")
        put(2, bytes([1, 5]) + bytes(range(254)))
        put(5, b"\x00\x03\xfe\xff")
        put(9, b"INDEX IS NOT PAYLOAD")
        path = self.root.with_suffix("." + ext)
        path.write_bytes(raw)
        return path

    def test_basic_sys(self):
        def basic(*lines):
            data=bytearray()
            for n,line in enumerate(lines,1):
                data.extend(struct.pack("<HH",0x801+len(data)+5+len(line),n)+line+b"\0")
            return tc.File(b"DEMO",0x0801,bytes(data)+bytes(512))
        self.assertEqual(tc.basic_sys(basic(b"\x9e2061")),0x080d)
        self.assertEqual(tc.basic_sys(basic(b'\x99"HELLO"',b"\x9e ( 2304 ) :\x80")),0x0900)
        self.assertEqual(tc.basic_sys(basic(b'\x83"\x9e2061":\x9e 2304')),0x0900)
        for text in (b'\x99"\x9e2061"',b"\x8f\x9e2061",b"\x83\x9e2061",
                     b"\x9e2061\xaa1",b"\x9eA",b"\x9e49152",b"\x9e12",b"SYS2061"):
            self.assertIsNone(tc.basic_sys(basic(text)))
        stub=basic(b"\x9e2061").data
        self.assertIsNone(tc.basic_sys(tc.File(b"A",0x0800,stub)))
        self.assertIsNone(tc.basic_sys(tc.File(b"A",0x0801,stub,False)))
        self.assertIsNone(tc.basic_sys(tc.File(b"A",0x0801,stub[:7])))
        self.assertIsNone(tc.basic_sys(tc.File(b"A",0x0801,b"\0\0"+stub)))

    def test_tape_input(self):
        image=self.root.with_suffix(".t64")
        files=[tc.File(b"A",0x2000,b"ABC"),tc.File(b"B",0,b"DATA",False)]
        image.write_bytes(tc.tape(files,b"TEST"))
        self.assertEqual(tc.collect(image,"channels"),files)
        with self.assertRaisesRegex(ValueError,"SEQ"):
            tc.collect(image,"compact")
        before=image.read_bytes()
        with self.assertRaisesRegex(ValueError,"protect the input"):
            tc.build(image,self.root,"channels",force=True)
        self.assertEqual(image.read_bytes(),before)
        _,_,crt=tc.build(image,self.root,"channels",format="crt",title="DEMO")
        self.assertEqual(crt.read_bytes()[32:36],b"DEMO")

    def test_bad_tape(self):
        image=self.root.with_suffix(".t64")
        original=tc.tape([tc.File(b"A",0x2000,b"ABC"),tc.File(b"B",0x4000,b"123")],b"TEST")
        for changed in (original[:20],original[:-1],bytes(len(original)),
                        original[:64]+bytes([3])+original[65:],
                        original[:104]+original[72:76]+original[108:]):
            image.write_bytes(changed)
            with self.assertRaises(ValueError):
                tc.collect(image,"channels")

    def test_relocation(self):
        self.add("GAME.prg",bytes([0,192,1,2]))
        for profile in tc.DEFAULTS:
            with self.assertRaisesRegex(ValueError,"overlap"):
                self.pack(profile,ram_start=0xc000)
            for address in (0x0200,0x0390,0x8000,0xa000,0xcfff,0xd000):
                with self.assertRaises(ValueError):
                    self.pack(profile,ram_start=address)
            self.pack(profile,ram_start=0xc800,force=True)
        with self.assertRaisesRegex(ValueError,"stubs"):
            self.pack("channels",ram_start=0xc1ff)
        with self.assertRaisesRegex(ValueError,"catalogue"):
            self.pack("channels",ram_start=0x0801)

    def test_keep_first_valid_folder_entry(self):
        self.add("game.prg",b"\0\x10FIRST")
        self.add("GAME.seq",b"SECOND")
        skipped=[]
        files,tape,_=self.pack("channels",ignore_warnings=True,skipped=skipped)
        self.assertEqual(files,[tc.File(b"GAME",4096,b"FIRST")])
        self.assertEqual(tc.collect(tape,"channels"),files)
        self.assertEqual(len(skipped),1)
        self.assertIn("duplicate",skipped[0])

    def test_first_valid_tape_slot_wins(self):
        path=self.root.with_suffix(".t64")
        first=tc.File(b"GAME",0x2000,b"FIRST")
        raw=bytearray(tc.tape([tc.File(b"game",0x300,b"ART"),
                               tc.File(b"game",0x1000,b"LATER"),first],b"DEMO"))
        # The winning entry is stored physically after the other payload.
        raw[96:128],raw[128:160]=raw[128:160],raw[96:128]
        path.write_bytes(raw)
        skipped=[]
        self.assertEqual(tc.collect(path,"compact",True,skipped),[first])
        self.assertEqual(len(skipped),2)
        self.assertIn("$0400",skipped[0])
        self.assertIn("duplicate",skipped[1])

    def test_duplicate_disk_entries(self):
        for ext,sector in (("d64",358),("d81",1563)):
            disk=self.disk(ext)
            raw=bytearray(disk.read_bytes())
            start=(sector+1)*256+5
            raw[start:start+4]=b"demo"
            disk.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"duplicate"):
                tc.collect(disk,"channels")
            skipped=[]
            self.assertEqual(tc.collect(disk,"channels",True,skipped),
                             [tc.File(b"DEMO",0x0801,b"ABC")])
            self.assertIn("duplicate",skipped[0])

    def test_duplicate_after_full_directory(self):
        path=self.root.with_suffix(".t64")
        files=[tc.File(str(i).encode(),0x0801,b"AB") for i in range(254)]
        path.write_bytes(tc.tape(files+[files[0]],b"FULL"))
        self.assertEqual(len(tc.collect(path,"channels",True)),254)

    def test_skip_art_folder(self):
        self.add("GAME.prg",b"\0\x10DATA")
        self.add("ART.prg",b"\xff\x03ABC")
        self.add("MARK.prg",b"\0\x08X")
        self.add("TOO-LONG-TO-CONVERT.prg")
        self.add("BLANK.seq",b"")
        with self.assertRaises(ValueError):
            self.pack()
        skipped=[]
        files,tape,crt=self.pack(ignore_warnings=True,skipped=skipped)
        self.assertEqual(len(skipped),4)
        self.assertEqual(files,[tc.File(b"GAME",4096,b"DATA")])
        self.assertEqual(tc.collect(tape,"compact"),files)
        self.assertEqual(crt.read_bytes()[592:592+tape.stat().st_size],tape.read_bytes())
        with self.assertRaisesRegex(ValueError,"autostart"):
            self.pack(ignore_warnings=True,autostart="MARK",force=True)

    def test_skip_tape_art(self):
        image=self.root.with_suffix(".t64")
        data=tc.tape([tc.File(b"\xff",0x800,b"BAD"),tc.File(b"EMPTY",0x801,b""),
                      tc.File(b"LOW",0x100,b"BAD"),tc.File(b"OK",0x2000,b"ABC")],b"ART")
        image.write_bytes(data)
        skipped=[]
        files=tc.collect(image,"channels",True,skipped)
        self.assertEqual(len(skipped),3)
        self.assertEqual([f.name for f in files],[b"OK"])
        image.write_bytes(data[:-1])
        with self.assertRaisesRegex(ValueError,"overlapping"):
            tc.collect(image,"channels",True)

    def test_skip_disk_art(self):
        for ext,sector in (("d64",358),("d81",1563)):
            disk=self.disk(ext)
            raw=bytearray(disk.read_bytes())
            raw[sector*256+5]=0xff
            raw[sector*256+34]=0x82
            raw[sector*256+37:sector*256+53]=b"BLANK".ljust(16,b"\xa0")
            disk.write_bytes(raw)
            skipped=[]
            files=tc.collect(disk,"channels",True,skipped)
            self.assertEqual([f.name for f in files],[b"DATA"])
            self.assertEqual(len(skipped),2)
            raw[0:2]=b"\x01\x00"
            disk.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"loop"):
                tc.collect(disk,"channels",True)

    def test_skip_keeps_errors(self):
        self.add("ART.prg",b"")
        with self.assertRaisesRegex(ValueError,"No usable"):
            self.pack(ignore_warnings=True)
        self.add("DATA.prg",b"\xff\xffAB")
        with self.assertRaisesRegex(ValueError,"wrap"):
            self.pack(ignore_warnings=True)
        self.assertFalse(self.root.with_suffix(".crt").exists())

    def test_disk_import(self):
        for ext in ("d64", "d81"):
            disk = self.disk(ext)
            files, tape, _ = tc.build(disk, self.root, "channels-fast", force=True)
            self.assertEqual(files[0], tc.File(b"DATA", 0, bytes(range(256)), False, 8))
            self.assertEqual(files[1], tc.File(b"DEMO", 2049, b"ABC"))
            self.assertNotIn(b"INDEX IS NOT PAYLOAD", tape.read_bytes())

    def test_disk_corruption(self):
        for ext in ("d64", "d81"):
            disk = self.disk(ext)
            orig = disk.read_bytes()
            for link in (b"\x01\x02", b"\xff\x01", b"\x01\x00", b"\x00\x00"):
                disk.write_bytes(orig[:512] + link + orig[514:])
                with self.assertRaises(ValueError):
                    tc.collect(disk, "channels")
            disk.write_bytes(orig[:-1])
            with self.assertRaisesRegex(ValueError, "geometry"):
                tc.collect(disk, "channels")

    def test_disk_error_map(self):
        disk = self.disk("d64")
        data = disk.read_bytes()
        disk.write_bytes(data + b"\x01"*683)
        self.assertEqual(len(tc.collect(disk, "channels")), 2)
        disk.write_bytes(data + b"\x02" + b"\x01"*682)
        with self.assertRaisesRegex(ValueError, "disk error"):
            tc.collect(disk, "channels")
