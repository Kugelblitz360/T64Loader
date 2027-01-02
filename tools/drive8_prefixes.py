"""Rebuild the V6.1 and V7.1 drive 8 prefixes from the patchable catalogue."""
from pathlib import Path
import hashlib
import sys
import t64cart as tc

folder = Path(__file__).resolve().parents[1] / "bin" / "drive8"
folder.mkdir(exist_ok=True)
sums = []
for profile in tc.DEFAULTS:
    version = "V7.1" if profile in tc.CHANNELS else "V6.1"
    for bank in ([0] if profile in ("standard", "fast") else [0, 8, 10, 11]):
        prefix, ram, _ = tc.configure(profile, start_bank=bank, drive8_fallback=True)
        name = f"T64Loader_{version}_{profile}_Bank{bank:02X}.bin"
        path = folder / name
        if "--check" in sys.argv:
            if path.read_bytes() != prefix:
                raise ValueError(f"Incorrect prefix {name}")
        else:
            path.write_bytes(prefix)
        sums.append(f"{hashlib.sha256(prefix).hexdigest()}  {name}\n")
        print(name, len(prefix), "ROM bytes,", ram, "RAM bytes")
manifest = folder / "SHA256SUMS"
if "--check" in sys.argv:
    if manifest.read_text() != "".join(sums):
        raise ValueError("Incorrect drive 8 checksums")
else:
    manifest.write_text("".join(sums), encoding="ascii", newline="\n")
