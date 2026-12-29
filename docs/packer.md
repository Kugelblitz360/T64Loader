# Build a T64 and Magic Desk cartridge

The downloadable standalone **t64cart.py** needs only Python 3.10 or newer. From the repository, use `tools/t64cart.py` with the included bin folder. To generate a self-contained copy from source, run `python tools/standalone.py`. The output is `build/t64cart.py`.

```sh
python t64cart.py "My Game"
python t64cart.py "My Game" --profile full --title "MY GAME" -o out/game
python t64cart.py "Database" --profile channels -o out/database
```

The first example creates **My Game.t64** and **My Game.crt** next to the input folder. The output option accepts a path stem without the suffix. Existing files are protected unless you pass `--force`. The tool validates inputs, writes and reads back the T64, then builds a standalone bank-zero CRT. You may attach the CRT directly to VICE.

| Profile | Prefix | Slots | Purpose |
|---|---:|---:|---|
| compact (default) | 512 | 238 | Stock startup, file address, protected low memory |
| standard | 768 | 230 | V6 source defaults |
| fast | 768 | 230 | Standard with C128 acceleration |
| full | 768 | 230 | Secondary addresses, directory, color RAM, flicker, C128 speed |
| channels | 2,560 | 174 | ROM-based device-8 streams and read-only relative access |

## Inputs

- The scan is nonrecursive. Only .prg, .seq and .rel extensions are recognized, case-insensitively. Other files are ignored. SEQ and REL require the channels profile.
- Each PRG starts with a two-byte little-endian load address. At least two payload bytes must follow. The packer rejects loads below $0400 and addresses that wrap beyond $10000. The channels profile now permits programs across the entire $C000–$C7FF region. Keep $033C–$03FB available while using the channel hooks.
- Use 1–16 characters after stripping the extension and any REL size suffix. Lowercase ASCII is converted to uppercase. Allowed characters are letters, digits, internal spaces and the punctuation in `!#%&'()+./;= @-`. This conservative portable subset deliberately excludes wildcard, quote, colon, comma, control and ambiguous PETSCII characters. No silent truncation. Duplicate normalized names are errors.
- At most one PRG may start with !HHHH, for example !1000.prg. HHHH is a hexadecimal entry address inside that payload. It sorts first. Other files sort by the PETSCII bytes of their normalized names, shorter prefixes first.
- SEQ files contain exact bytes without a header. Supply PETSCII and carriage returns yourself. A file named PEOPLE.80.rel contains concatenated, already padded 80-byte records and is opened as PEOPLE. Record lengths are 1–254. No partial final record, side sectors or native disk header.
- All payloads must have at least two bytes. A SEQ or REL payload can contain at most 65,535 bytes. The entire image including metadata must fit in 128 banks. Never package untrusted machine code.

## Format choices

The [VICE manual, section 17.2](https://vice-emu.sourceforge.io/vice_17.html) describes the tape header and file records. The packer emits a 64-byte header with the C64S signature, version $0101, equal allocated and used counts, zeroed reserved bytes and a 24-byte space-padded title. Each 32-byte record is type 1, with CBM type $82 or $81, an exclusive end address, a 32-bit file-relative payload offset and a space-padded name. All multibyte T64 fields are little-endian. There are no free slots. A PRG ending exactly at $10000 stores zero as the end word for V6. Older tools can differ on that edge. Above 63 entries the tool warns about the original C64S limit.

T64 lacks a standard REL record-length field. The independent tape stores those bytes as SEQ. Record lengths live only in the channels cartridge. Rebuilding the cartridge by concatenating that tape to an unpatched channels binary loses the index and catalogue. Keep the original .rel files.

The CRT uses the [VICE cartridge format](https://vice-emu.sourceforge.io/vice_17.html) with hardware ID 19, 8 KiB ROM packets at $8000 and big-endian metadata. The packer pads with $FF to a power of two from 64 KiB to 1 MiB. It does not need cartconv.
