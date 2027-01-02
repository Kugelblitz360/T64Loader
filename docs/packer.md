# Building a Magic Desk cartridge on the PC

The standalone `t64cart.py` requires Python 3.10+ and contains all six profiles and every channel-limit variant. Inside the source ZIP it is named `t64cart.py`. The development version at `tools/t64cart.py` reads `bin/` instead. Run `python tools/standalone.py` to regenerate the single-file distribution.

```sh
python t64cart.py "My Game" --profile channels
python t64cart.py "Disk 1.d64" --profile channels-fast
python t64cart.py "Small Game" --profile channels --max-channels 4
python t64cart.py "Database.d81" --title "MY DATABASE" -o out/database
```

By default the program creates a separate **.t64** and **.crt** beside the input or at the selected output stem. It checks both paths before writing. Use `--force` to replace existing regular output files. The tool uses only the Python standard library. VICE and ACME are needed only to rerun emulator tests or build new loader binaries.

| Profile | Prefix | User files | Use |
|---|---:|---:|---|
| compact | 512 B | 238 | Folder default, V6 PRGs |
| standard | 768 B | 230 | Original V6 settings |
| fast | 768 B | 230 | V6 with accelerated C128 LOAD |
| full | 768 B | 230 | V6 directory display, secondary address, color RAM, flicker, C128 acceleration |
| channels | 2,048 B | 254 | Disk-image default, native index and device-8 streams |
| channels-fast | 2,048 B | 254 | Same extended loader with temporary C128 acceleration for LOAD |

The extended builds are separate experiments. Their CRTs contain an [MDX2MIR1 index](channels.md) and aligned payloads. The independent T64 is an interchange export. Concatenating that T64 with an extended prefix will not produce a working cartridge. The four original V6 profiles still use a T64 inside the ROM.

The two channel profiles default to ten file-table slots (125 resident bytes). Use `--max-channels N` only when you know the peak simultaneous KERNAL file count, including other devices and channel 15. Values 1–10 reserve 85 + 4 × N bytes. See the [memory map](channels.md#manual-file-table-limit).

## Output and placement

`input` is a directory, T64, D64 or D81. Use `-o STEM` or `--output STEM` to change the destination without adding an extension. Use `--title` for up to 24 portable PETSCII characters (default T64LOADER). Use `--help` for command syntax.

| Option | Effect |
|---|---|
| `--format both` | Default. Write T64 and CRT. |
| `--format crt` | Bootable Magic Desk cartridge only. |
| `--format bin` | A raw segment starting with the selected loader, rounded up to complete 8 KiB banks. No CRT header, CHIP packets, leading banks or boot menu. |
| `--format t64` | Interchange tape only. The tape carries no cartridge patches. |
| `--format all` | Write T64, BIN and CRT. |
| `--ram-start ADDRESS` | Resident RAM base, default 0x033C. Use 0xC000 for a custom address in hex. See the [desktop memory guide](desktop.md#ram-address). |
| `--start-bank N` | Physical loader bank 0–127, default 0. Decimal 10, 0x0A, A and 0A all select bank ten. Quote '$0A' in PowerShell. |
| `--size N` | Physical capacity in KiB. Choose 64, 128, 256, 512 or 1024. Also accepts 256K and 1MiB. Default is the smallest fitting size. |
| `--info` | Print actual prefix length, resident RAM, directory capacity, used ROM, bank range and insertion offset while building. |
| `--autostart NAME[:ADDRESS]` | Put the named PRG first and jump to the requested machine-code entry on cold start. Default address is the PRG load address. Specify hexadecimal with 0x. |

### Two examples for a compilation

```sh
python t64cart.py "My Game" --profile compact --start-bank 8 --format bin --info
python t64cart.py "Game.d81" --profile channels --start-bank 0x0A --c128-fast --autostart "GAME:0x1003" --size 512 --format all --info
```

Insert the BIN unchanged at byte offset N × 8192 in your own ROM. Bank 8 starts at $10000 and bank A at $14000. Its first byte belongs at the beginning of that bank. The size setting validates the whole allocation including preceding banks and pads the standalone CRT. The raw BIN always occupies just its segment. Leave adjacent segments intact. A menu must switch banks from RAM or identical mirrored code, then jump through ($8000) for cold start or call the installer through ($8002) with the loader bank mapped. Installation alone does not autostart.

For a nonzero starting bank the standalone CRT adds a bank-zero cold launcher. It copies eight bytes to the future loader area at $033C, selects the requested bank and jumps through ($8000). Nothing extra stays resident. Intervening banks are blank. This launcher is absent from the raw segment.

Explicit autostart keeps the selected name and overrides the automatic !HHHH entry point in the cartridge. Choose an address inside the PRG. A BASIC program's first data byte is generally not executable. Avoid ambiguous names because V6 and MDX LOAD retain prefix matching in directory order.

## Feature switches

Each option overrides the profile. The corresponding `--no-` form explicitly disables it, for example `--no-c128-fast`. Unspecified switches retain their profile defaults.

| Switch | V6 and MDX behavior |
|---|---|
| `--c128-fast` | Temporarily enable 2 MHz on C128 in C64 mode during LOAD. May disrupt the picture. |
| `--flicker` | Increment the border colour on ROM bank crossings. |
| `--color-ram` | Write through to colour RAM when the entire destination lies in $D800–$DBFF. |
| `--second-address` | Use the caller's address for secondary address zero. Autostart still uses the stored address. |
| `--drive8-fallback` | [V6.1 and V7.1](drive8.md) try the disk on LOAD misses and restore SAVE. V7.1 also routes stream writes and OPEN misses to disk. Default off. |
| `--disk-first NAME` | [Prefer a disk copy](drive8.md#prefer-drive-8-for-selected-files) for this exact cartridge name. Repeat for multiple files. Enables fallback. |
| `--directory` | V6 displays up to seven names. MDX exposes a linked BASIC catalogue via LOAD or OPEN of "$". |

The profile table gives defaults. Custom flags can grow a compact prefix to 768 bytes or an MDX prefix to 2,304 bytes. That leaves space for 230 or 244 files respectively. MDX directories begin immediately after the prefix. Ten MDX slots always use 125 resident bytes. Use `--info` to check the selected configuration. The V6 standard and fast profiles retain the source's permissive low-memory setting, including for relocated loads. Use compact, full or MDX for low-memory protection.

With `--disk-first`, V6.2 uses 1,024 bytes and permits 222 entries. V7.2 uses 2,560 bytes and permits 233 entries. The selection mask lives in ROM.

## Rebuilding templates

The Python builder reads `bin/templates.dat`. The standalone embeds the same compressed catalogue. The family, disk priority mode and six feature bits select an ACME layout. Zero and nonzero banks have separate templates. The generator compares builds to locate immediate bank operands, derives MDX array and limit adjustments and records V6 autostart symbols. Page-shifted builds identify resident address operands. The builder patches a fresh copy, including split V6 vector bytes and the MDX dispatch offsets. Only that prefix goes into the generated image.

Developers can run `node tools/templates.mjs`, copy `build/templates.dat` to `bin/templates.dat`, then run `node tools/templates.mjs --check`, `node tools/checksums.mjs` and `python tools/standalone.py`. The final command creates `build/t64cart.py`. The earlier published V6 binaries and MDX bank-zero reference builds remain available separately for comparison.

## Ignoring directory art

Use the optional **Ignore warnings** checkbox or run the following command.

```sh
python t64cart.py "Game.d64" --ignore-warnings --format all
```

By default duplicate names, filename conversion failures, load addresses below $0400 and payloads under two bytes stop conversion. With this option the builder reports and excludes those entries before calculating file counts, autostart choices, catalogue entries and payload offsets. The PRG load word does not count towards payload length. The CLI reports skipped entries on standard error. The source remains intact. No output is written if every entry is skipped. Structural image errors, address wrap, invalid requested launch targets and capacity failures remain errors.

With **Ignore warnings** enabled, the first valid file for each normalized name is kept. Later duplicates appear in the skipped list. Disk and tape images use directory order. Folders use case-insensitive filename order. A skipped entry never reserves a name.

## Reading T64 images

Use `python t64cart.py "Games.t64" --format crt --ram-start 0xC000 --info` to build a relocated cartridge. Check that the selected range is unused at run time. The CLI suggests Games-cart as the output stem for a tape source. T64 input supports type-1 PRG and SEQ records. The cartridge title is written to the CRT header as well as the T64 and MDX catalogue.

## Reading disks

The reader follows the directory starting at 18/1 for D64 or 40/3 for D81. It supports 35–42 track D64s and 80 track D81s, including optional per-sector error tables. It follows linked data sectors in DOS order, even when fragmented. Every nonfinal data sector contributes 254 bytes. The last sector's second link byte determines the end of data. Locked but closed files are accepted.

- PRG files supply their own two-byte load address. SEQ files supply a raw byte stream.
- REL files supply the record length from directory offset $17. The normal data chain supplies records in logical order. The builder excludes side sectors and super side sectors, which are indexes for the drive. It keeps whole records, including DOS preallocation and padding. It does not repair broken chains from the side-sector index.
- Deleted entries are skipped. The packer rejects loops, shared data sectors, invalid addresses, sectors with reported errors, unclosed files, unsupported types and partial records. It does not recursively import partitions, emulate disk protection, extract custom sector formats or translate drive code.
- The limit per SEQ or REL stream is 65,535 bytes. Records are 1–254 bytes long. A full-size D81 can exceed the 254-file limit even when its data fits. The entire cartridge must fit in 128 banks, including alignment, the catalogue and the index.
- Disk names are normalized to the same portable character set as folder inputs. Names are sorted for prefix lookup. There is no guess at a disk's boot program. Use `LOAD "NAME",8,1` or name the intended first PRG with an explicit !HHHH entry point.

## Reading folders

The scan is nonrecursive. Only .prg, .seq and .rel extensions are recognized, case-insensitively. SEQ and REL require one of the two channels profiles. Files called PEOPLE.80.rel are opened as PEOPLE, with fixed 80-byte records. No record header or side sectors belong in a folder input. Supply PETSCII bytes and line endings for SEQ files.

Use names of 1–16 characters excluding the suffix. Lowercase ASCII is converted to uppercase. Internal spaces and the punctuation in `!#%&'()+./;= @-` are accepted. Reserved characters, outer spaces, control characters, silent truncation and duplicates after normalization are rejected by default. The optional !HHHH prefix is reserved for one autostart PRG with a hexadecimal entry address inside its payload. Each payload needs at least two bytes. PRGs below $0400 and address ranges extending past $10000 are rejected. Protect the resident cassette buffer during program execution as well.

## Interchange formats

The [VICE manual](https://vice-emu.sourceforge.io/vice_17.html) describes T64 in §17.2, D64 in §17.5, D81 in §17.8 and the CRT packet format. The T64 uses the C64S signature, version $0101, a 64-byte header and packed 32-byte type-1 entries. Fields are little endian, names and the title use space padding, and PRG load addresses are stored in the entries. An exclusive end at $10000 is encoded as zero. Above 63 entries the tool warns about the old C64S limit.

T64 has no standard record-length field. The independent tape exports REL bytes as SEQ, so retain the original disk or .rel files. The extended CRT preserves the record lengths. The Magic Desk CRT uses ID 19, big-endian metadata and 8 KiB ROM packets at $8000. The mirrored profiles reserve the first 256 bytes of each following bank, including padding banks. The remaining unused bytes are $FF, padded to a power of two between 64 KiB and 1 MiB.
