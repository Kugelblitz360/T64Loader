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
        self.assertIn(b"T64REL01\x04", c.read_bytes())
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
        for i in range(175):
            self.add(f"{i}.prg")
        with self.assertRaisesRegex(ValueError, "maximum 174"):
            self.pack("channels")

    def test_cartridge_limit(self):
        with self.assertRaises(ValueError):
            tc.cartridge(bytes(512), bytes(1 << 20))

    def test_address_end(self):
        self.add(data=b"\xfe\xffAB")
        _, t, _ = self.pack()
        self.assertEqual(t.read_bytes()[66:70], b"\xfe\xff\0\0")
