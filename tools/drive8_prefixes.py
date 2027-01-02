"""Rebuild fallback or disk-first prefixes from the patchable catalogue."""
from pathlib import Path
import hashlib
import sys
import t64cart as tc

priority = "--disk-first" in sys.argv
folder = Path(__file__).resolve().parents[1] / "bin" / ("disk-first" if priority else "drive8")
folder.mkdir(exist_ok=True)
sums = []
for profile in tc.DEFAULTS:
    version = "V7.1" if profile in tc.CHANNELS else "V6.1"
    if priority:
        version = version[:3] + "2"
    for bank in ([0] if profile in ("standard", "fast") else [0, 8, 10, 11]):
        prefix, ram, _ = tc.configure(profile, start_bank=bank, drive8_fallback=True, disk_first=priority)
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
