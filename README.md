# T64Loader V6.2 and V7.2

Build Magic Desk cartridges for the Commodore 64 from a folder, a T64 tape or a D64 or D81 disk image. T64Loader intercepts KERNAL LOAD so programs can load files by name from the cartridge.

**[Download T64Loader.exe for Windows x64](https://github.com/Kugelblitz360/T64Loader/releases/download/V7.2/T64Loader.exe)** · [SHA-256](https://github.com/Kugelblitz360/T64Loader/releases/download/V7.2/T64Loader.exe.sha256) · [V7.2 downloads](https://github.com/Kugelblitz360/T64Loader/releases/tag/V7.2)

Run the standalone executable directly. It includes the builder and all loader templates. No Python installation or assembler is required.

[Desktop guide](docs/desktop.md) · [Command line](docs/packer.md) · [Release notes](docs/releases.md) · [V6.2 downloads](https://github.com/Kugelblitz360/T64Loader/releases/tag/V6.2) · [V6.1](https://github.com/Kugelblitz360/T64Loader/releases/tag/V6.1) · [V7.1](https://github.com/Kugelblitz360/T64Loader/releases/tag/V7.1) · [V7.0 archive](https://github.com/Kugelblitz360/T64Loader/releases/tag/V7) · [V6.0 archive](https://github.com/Kugelblitz360/T64Loader/releases/tag/V6)

## Windows cartridge builder

Choose **V6.2 · Loader only** for KERNAL LOAD or **V7.2 · Loader + channels** for experimental MDX support. See [how V7 trades ROM for RAM](#how-v7-channels-trade-cartridge-rom-for-c64-ram) when choosing a cartridge size. The memory map shows how much of the tape buffer remains available as you change the settings.

![V7.2 Windows builder with SCORES selected for drive 8 priority and ten MDX channels](docs/images/windows-builder.png)

For the Python edition, open **T64Loader.pyw** from the [full V7.2 package](https://github.com/Kugelblitz360/T64Loader/releases/download/V7.2/T64Loader_V7.2_Full.zip) with Python 3.10+ and Tk.

## Use saved high scores from drive 8

Enable **Drive 8 fallback** after selecting the profile. Under **Prefer drive 8 for selected files**, click **SCORES**. Build the cartridge. V6.2 checks the disk for named LOAD requests. V7.2 also checks read OPEN requests. Unselected files remain cartridge-first.

```sh
python tools/t64cart.py ScoreDemo --profile channels-fast --menu --disk-first SCORES
```

Try **2 · CHECK SCORE** in the [full package demo](docs/releases.md#try-it-in-vice). The same cartridge reads its factory score with drive 8 empty and the saved score when you attach `demo/Scores.d64`.

| Cartridge default | Disk copy |
|---|---|
| ![VICE reads 001000 from ROM](docs/images/score-rom.png) | ![VICE reads 009900 from drive 8](docs/images/score-disk.png) |

Any matching disk copy wins, regardless of age. The check adds no resident RAM. It uses a 1,024-byte V6.2 prefix or a 2,560-byte V7.2 prefix. See [drive 8 setup](docs/drive8.md) for naming rules, disk writes and limitations.

## Loader menu in VICE

Select **[Create Loader Menu](docs/desktop.md#create-loader-menu)** or use `--menu` to generate a separate autostart PRG. Review the suggested entry addresses for the first seven programs before building.

<img src="docs/images/vice-menu.png" width="730" alt="C64 loader menu running in VICE with Amber highlighted and six more programs available">

Move the highlight with the cursor keys or a joystick in port 2. Press Return or fire to launch, or press a number key to start a program directly. Try the example by opening `demo/MenuDemo.crt` from the full V7.2 package in VICE.

## V6 loader

[V6.2](docs/releases.md) adds per-file disk priority to V6.1 fallback. See the [V6.2 builder screenshot](docs/images/windows-v6.png). Both families have [disk-first templates](bin/disk-first/) and [fallback prefixes](bin/drive8/). The [V6.0 source tree](https://github.com/Kugelblitz360/T64Loader/tree/V6), [maintenance branch](https://github.com/Kugelblitz360/T64Loader/tree/maintenance/v6), [complete binary package](https://github.com/Kugelblitz360/T64Loader/releases/download/V6/T64Loader_V6.zip) and all ten [prebuilt prefixes](bin/) remain available.

**Start with [the 512-byte bank-0 loader](bin/T64Loader_V6_512_Bank00.bin)** for a standalone cartridge that uses the file's own load address. It supports autostart, protects memory below `$0400` and reports the exclusive end address in X/Y and `$AE/$AF`.

## Make a cartridge

With Python 3.10+ you can build both files from a directory without cartconv.

```sh
python tools/t64cart.py "My Game"
python tools/t64cart.py "Database.d64" --profile channels
python tools/t64cart.py "Database.d81" --profile channels-fast
```

Each command writes a T64 export and a CRT beside its input. Use `--format all --start-bank 0x0A --info` for a raw bank-A segment as well as a bootable CRT with a bank-zero launcher. The standalone `t64cart.py` at the root of the V7.2 full ZIP includes all templates. Read [the packer guide](docs/packer.md) for filename validation and profiles. The separate [experimental channels build](docs/channels.md) adds device-8 streams, a linked directory and read-only REL positioning. Choose `channels-fast` for accelerated C128 LOAD.

### Starting with an existing T64

Use a trusted T64 with valid PRG entries and [VICE](https://vice-emu.sourceforge.io/)'s `cartconv` on your PATH. Run these commands from the repository root. Supply your own `game.t64`.

**Windows Command Prompt**

```bat
copy /b bin\T64Loader_V6_512_Bank00.bin+game.t64 game.bin
cartconv -i game.bin -o game.crt -t md -p
```

**Linux or macOS**

```sh
cat bin/T64Loader_V6_512_Bank00.bin game.t64 > game.bin
cartconv -i game.bin -o game.crt -t md -p
```

Attach `game.crt` as a cartridge. To launch machine code on boot, name the first entry with an exclamation mark followed by a four-digit uppercase hexadecimal entry address. For example, `!1000` jumps to `$1000` after loading. Otherwise the cartridge starts BASIC. Try `LOAD "*",8,1` for the first active entry or `LOAD "LEVEL2",8,1` for a named file. Names match by prefix.

## How V7 channels trade cartridge ROM for C64 RAM

**V7.2 · Loader + channels** keeps most of the device 8 handlers in cartridge ROM. With all ten channels enabled, the resident code and channel state use **125 of the 196 bytes in the cassette buffer**, leaving 71 bytes free. This applies to both `channels` and `channels-fast`.

### How bank switching saves RAM

Magic Desk switches the entire 8 KiB window at `$8000–$9FFF` at once. Normally, a routine that switches banks risks replacing its own next instruction. V7 repeats the same 256 bytes of code at `$8000–$80FF` in every MDX bank. A transfer routine running there can switch banks and continue at the same address. This keeps the transfer code in ROM and avoids a trip back to the starting bank for each byte.

The starting bank holds the full loader and directory. The repeated page is already part of the loader prefix there. Each additional bank devotes **256 bytes (3.125%)** to that code, leaving **7,936 bytes** for data. On a 64 KiB cartridge starting at bank 0, the seven extra copies cost 1,792 bytes. The builder also aligns each file to a 256-byte boundary, which can add up to 255 bytes of padding per file.

### Choosing the channel count

The KERNAL entry and exit code needs 71 bytes and shared state needs 14. Each channel adds four bytes for the directory index, file position and REL record state. At the default address of `$033C`, the allocation is **85 + 4 × channel slots**.

| Channel slots | Resident RAM | Cassette buffer free |
| ---: | ---: | ---: |
| 10 (default) | 125 bytes | 71 bytes |
| 4 | 101 bytes | 95 bytes |
| 1 | 89 bytes | 107 bytes |

Keep ten slots unless you know how many files the program opens at once, including the command channel. Set **Channel slots** in the GUI or use `--max-channels 4` on the command line. Fewer slots save RAM only. The mirrored pages stay the same size.

**Example:** With the default `channels` profile, cartridge title `TEST` and one 60 KiB SEQ file named `A`, the builder uses 65,868 bytes before final padding. That exceeds 64 KiB by 332 bytes, so automatic sizing selects 128 KiB of ROM. Use `--info` to check the layout before choosing a cartridge. If your program only uses KERNAL LOAD, the [V6 loader](#v6-loader) avoids the per-bank copies.

See the [channel implementation notes](docs/channels.md) for the MDX directory format and bank layout.

## Choose a loader

| Profile | Bytes | Bank $00 | Bank $08 | Bank $0A | Bank $0B |
|---|---:|---|---|---|---|
| Compact | 512 | [00](bin/T64Loader_V6_512_Bank00.bin) | [08](bin/T64Loader_V6_512_Bank08.bin) | [0A](bin/T64Loader_V6_512_Bank0A.bin) | [0B](bin/T64Loader_V6_512_Bank0B.bin) |
| Full | 768 | [00](bin/T64Loader_V6_Full_Bank00.bin) | [08](bin/T64Loader_V6_Full_Bank08.bin) | [0A](bin/T64Loader_V6_Full_Bank0A.bin) | [0B](bin/T64Loader_V6_Full_Bank0B.bin) |

The full builds add a seven-entry directory display, color RAM handling, border flicker, secondary-address relocation and temporary C128 2 MHz operation in C64 mode. On a C128 the faster clock can disrupt the 40-column picture during loading.

Two additional bank-0 builds preserve the original source defaults and **allow loads below $0400**. Choose [standard](bin/T64Loader_V6.bin) or [standard with C128 acceleration](bin/T64Loader_V6_C128.bin) only if you need that behavior.

Only bank 0 starts automatically. For a compilation cartridge, place one selected prefix and its T64 together at the matching physical bank. Call the installer through the second header vector with that bank visible. See the [loader guide](docs/loader.md) for offsets, RAM use and assembler switches.

## Compatibility

- Programs must use the KERNAL LOAD vector and leave the resident code intact. Custom IEC protocols bypass these hooks. Use MDX for byte-oriented cartridge access.
- **With fallback off, SAVE reports success without storing data.** Enable Drive 8 fallback to save to disk. VERIFY returns an error.
- Check every destination and file range before packaging. The directory must fit in the first loader bank. The combined cartridge has a 1 MiB maximum.
- [VICE 3.10 tests](docs/vice-results.md) covered the four bank-zero V6 builds and both native channel profiles on PAL and NTSC. The C128 fast profile measured about 1.92× the standard transfer rate. Physical hardware remains untested.

## Build and test

Install [ACME](https://sourceforge.net/projects/acme-crossass/) and Node.js 22 or newer. No npm dependencies are required.

```sh
node tools/build.mjs --check
node tools/templates.mjs --check
node tests/loader.mjs
```

The first command assembles all ten [profiles](tools/profiles.mjs) into `build/` and checks each against `bin/`. The second verifies patchable templates. The last runs the bundled instruction harness against `bin/`. See [Contributing](CONTRIBUTING.md) for custom builds and test coverage.

## Credits and license

Boris Schneider-Johne created [T64 to CRT](https://www.dreisechzig.net/t64.html). The Joker contributed the V5 fixes for bank calculation and end-address reporting. [V6 changes](CHANGELOG.md) build on that work.

[MIT License](LICENSE). No games, machine ROMs or third-party assemblers are bundled.
