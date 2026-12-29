import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import t64cart as tc


class MenuTests(unittest.TestCase):
    def test_program_choices(self):
        files = [tc.File(b"!1001 TEST", 4096, b"ab"),
                 tc.File(b"DATA", 0, b"12", False, 2),
                 tc.File(b"NOTES", 0, b"34", False),
                 tc.File(b"T64", 8192, b"56")]
        choices = tc.menu_choices(files)
        self.assertEqual([pc for _, pc, _ in choices], [4097, 8192])
        menu = tc.loader_menu(files, b"MENU")
        self.assertFalse(menu.name.startswith(b"T64"))
        self.assertEqual(tc.basic_sys(menu), 2061)
        self.assertEqual(menu.data[511+224], 2)
        with self.assertRaisesRegex(ValueError, "at least one"):
            tc.loader_menu(files[1:3], b"MENU")

    def test_all_profiles(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)/"source"
            folder.mkdir()
            (folder/"GAME.prg").write_bytes(bytes.fromhex("0010 ea60"))
            for profile in tc.DEFAULTS:
                files, _, outputs, _, ram, *_ = tc.prepare(
                    folder, Path(tmp)/profile, profile, menu=True, format="all",
                    menu_addresses={"GAME": 4097})
                self.assertEqual(len(files), 2)
                self.assertEqual(outputs["menu.prg"], b"\x01\x08"+files[0].data)
                self.assertTrue(outputs["t64"].endswith(files[0].data+b"\xea\x60"))
                self.assertEqual(ram, tc.configure(profile)[1])
            with self.assertRaisesRegex(ValueError, "overlaps"):
                tc.prepare(folder, Path(tmp)/"out", menu=True, ram_start=0x900)
            with self.assertRaisesRegex(ValueError, "either"):
                tc.prepare(folder, Path(tmp)/"out", menu=True, autostart="GAME")
