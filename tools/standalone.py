"""Embed the generated ACME template catalogue in a portable Python script."""
import base64
from pathlib import Path
import textwrap

root = Path(__file__).resolve().parents[1]
source = (root / "tools/t64cart.py").read_text(encoding="utf-8")
license_text = (root / "LICENSE").read_text(encoding="utf-8")
source = source.replace("import argparse", textwrap.indent(license_text, "# ") + "\nimport argparse")
source = source.replace("ROOT = Path(__file__).resolve().parents[1]\n", "")
menu = base64.b64encode((root / "bin/T64Menu.bin").read_bytes()).decode("ascii")
source = source.replace('(ROOT / "bin/T64Menu.bin").read_bytes()', f'base64.b64decode("{menu}")')
packed = base64.b64encode((root / "bin/templates.dat").read_bytes()).decode("ascii")
data = "\n".join(f'        "{part}"' for part in textwrap.wrap(packed, 96))
source = source.replace('(ROOT / "bin/templates.dat").read_bytes()', "base64.b64decode(\n"+data+"\n    )")
(root / "build").mkdir(exist_ok=True)
(root / "build/t64cart.py").write_text(source, encoding="utf-8", newline="\n")
# A .pyw also runs without an open console on Windows.
gui = (root / "tools/gui.pyw").read_text(encoding="utf-8")
gui = gui.replace("import t64cart as tc", "tc = sys.modules[__name__]")
combined = source[:source.rindex('if __name__')] + "\n" + gui
(root / "build/T64Loader.pyw").write_text(combined, encoding="utf-8", newline="\n")
