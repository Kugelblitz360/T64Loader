"""Run after tests/vice/assemble.mjs with the same arguments as run.py."""
from run import ROOT, monitor, t64cart, Path, tempfile, os

def test_gate():
    for profile in t64cart.CHANNELS:
        prefix = t64cart.read_loader(profile)
        start = prefix.index(bytes.fromhex("087848a50148a9378501a9008d00de4c"))
        code = (ROOT / 'build/test-gate.bin').read_bytes()
        code = code.replace(b'\xaa'*18, prefix[start:start+18])
        folder = Path(profile)
        folder.mkdir()
        (folder / '!1000.prg').write_bytes(b'\x00\x10' + code)
        t64cart.build(folder, folder, profile)
        for machine in ('x64sc', 'x128'):
            monitor(machine, profile, 0x1100, 'bsave "result" 0 3000 3003')
            data = Path('result').read_bytes()
            assert data[1] == 5 and data[3] == 90, (machine, profile, data)
            print(machine, profile, 'entry code, stack and port restored')

if __name__ == '__main__':
    original = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        try:
            os.chdir(tmp)
            test_gate()
        finally:
            os.chdir(original)
