import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import t64cart as tc


class DiskFirstTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.games=self.root/"games"
        self.games.mkdir()
        for i in range(10):
            (self.games/f"GAME{i}.prg").write_bytes(b"\x00\x20AB")

    def test_mask_follows_final_directory_without_changing_tape(self):
        for profile in tc.DEFAULTS:
            for menu in (False,True):
                shared=dict(profile=profile, format="all", menu=menu,
                            autostart=None if menu else "GAME8",start_bank=11,ram_start=0xc000)
                baseline=tc.prepare(self.games,self.root/"out",drive8_fallback=True,**shared)
                files,_,outputs,size,ram,*_=tc.prepare(self.games,self.root/"out",
                    disk_first=["game0","GAME8","GAME9"],**shared)
                self.assertEqual(baseline[4],ram)
                self.assertEqual(outputs["t64"],baseline[2]["t64"])
                bits=int.from_bytes(outputs["bin"][size-40:size-8],"little")
                self.assertEqual(bits,sum(1<<i for i,f in enumerate(files,1)
                                         if f.name in (b"GAME0",b"GAME8",b"GAME9")))
                self.assertEqual(outputs["crt"][80+11*8208:80+11*8208+size],outputs["bin"][:size])

    def test_invalid_priorities(self):
        for opts in (dict(disk_first=["unknown"]),dict(disk_first=["GAME0"],format="t64"),
                     dict(disk_first=["GAME0"],drive8_fallback=False)):
            with self.assertRaises(ValueError):
                tc.prepare(self.games,self.root/"out",**opts)
