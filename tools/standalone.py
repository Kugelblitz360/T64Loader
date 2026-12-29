"""Bundle the Python packer and all bank-zero profiles in build/."""
import base64
from pathlib import Path
import textwrap
import zlib
import t64cart

root = t64cart.ROOT
source = (root / "tools/t64cart.py").read_text(encoding="utf-8")
license_text = (root / "LICENSE").read_text(encoding="utf-8")
source = source.replace("import argparse", textwrap.indent(license_text, "# ") +
                        "\nimport argparse\nimport base64\nimport zlib")
data = ["# Preassembled bank-zero loader images (zlib + Base64).", "IMAGES = {"]
for name, filename in {**t64cart.LOADERS, "limits": "ChannelLimits.bin"}.items():
    raw = (root / "bin" / filename).read_bytes()
    encoded = base64.b64encode(zlib.compress(raw, 9)).decode("ascii")
    data.append(f"    {name!r}: (")
    data.extend(f"        {part!r}" for part in textwrap.wrap(encoded, 76))
    data.append("    ),")
data.extend(["}", "", "", "def read_loader(profile, max_channels=None):",
             "    if max_channels is not None and max_channels < 10:",
             "        index = 9 * CHANNELS.index(profile) + max_channels - 1",
             "        data = zlib.decompress(base64.b64decode(IMAGES['limits']))",
             "        return data[index*2048:(index+1)*2048]",
             "    return zlib.decompress(base64.b64decode(IMAGES[profile]))", "", "", ""])
source = source[:source.index("def read_loader(")] + "\n".join(data) + source[source.index("def main("):]
source = source.replace("ROOT = Path(__file__).resolve().parents[1]\n", "")
(root / "build").mkdir(exist_ok=True)
(root / "build/t64cart.py").write_text(source, encoding="utf-8", newline="\n")
