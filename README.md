# T64Loader V7

[Release notes](docs/V7.md) · [Desktop guide](docs/desktop.md) · [Command line](docs/packer.md) · [Original V6 release](https://github.com/Kugelblitz360/T64Loader/releases/tag/V6)

V6 remains active as **Loader only**. Its [original source tree](https://github.com/Kugelblitz360/T64Loader/tree/V6), [complete binary package](https://github.com/Kugelblitz360/T64Loader/releases/download/V6/T64Loader_V6.zip) and all ten [prebuilt prefixes](bin/) remain available. V7 adds the builder, optional program menu and experimental MDX loader with channels.

Turn a multi-file T64 tape image into a Magic Desk cartridge for the Commodore 64. T64Loader installs a RAM routine at the KERNAL LOAD vector. Programs can keep loading files by name while the cartridge supplies the bytes from 8 KiB ROM banks.

**Start with [the 512-byte bank-0 loader](bin/T64Loader_V6_512_Bank00.bin)** for a standalone cartridge that uses the file's own load address. It supports autostart, protects memory below `$0400` and reports the exclusive end address in X/Y and `$AE/$AF`.

## Desktop builder

Run **T64Loader.exe** from the Windows x64 ZIP, or open **T64Loader.pyw** from the V7 full ZIP with Python 3.10+ and Tk. Choose a directory or T64, D64 or D81 image, set the cartridge title and output filename, and review the live tape buffer map before building. The standalone app includes the builder and all templates. See the [desktop guide](docs/desktop.md).

Select **[Create Loader Menu](docs/desktop.md#create-loader-menu)** or use `--menu` to autostart a separate PETSCII menu PRG with up to seven programs, keyboard controls and joystick port 2 support.

## Make a cartridge

With Python 3.10+ you can build both files from a directory without cartconv.

```sh
python tools/t64cart.py "My Game"
python tools/t64cart.py "Database.d64" --profile channels
python tools/t64cart.py "Database.d81" --profile channels-fast
```

Each command writes a T64 export and a CRT beside its input. Use `--format all --start-bank 0x0A --info` for a raw bank-A segment as well as a bootable CRT with a bank-zero launcher. The standalone `t64cart.py` at the root of the V7 full ZIP includes all templates. Read [the packer guide](docs/packer.md) for filename validation and profiles. The separate [experimental channels build](docs/channels.md) adds device-8 streams, a linked directory and read-only REL positioning. Both default channel builds use a 2 KiB ROM prefix, one shared ROM page per bank and 125 bytes in the cassette buffer with all ten slots. Optionally select `--max-channels 1` through `--max-channels 10` to reserve 85 fixed bytes plus four per slot. Choose `channels-fast` for accelerated C128 LOAD.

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

## Choose a loader

| Profile | Bytes | Bank $00 | Bank $08 | Bank $0A | Bank $0B |
|---|---:|---|---|---|---|
| Compact | 512 | [00](bin/T64Loader_V6_512_Bank00.bin) | [08](bin/T64Loader_V6_512_Bank08.bin) | [0A](bin/T64Loader_V6_512_Bank0A.bin) | [0B](bin/T64Loader_V6_512_Bank0B.bin) |
| Full | 768 | [00](bin/T64Loader_V6_Full_Bank00.bin) | [08](bin/T64Loader_V6_Full_Bank08.bin) | [0A](bin/T64Loader_V6_Full_Bank0A.bin) | [0B](bin/T64Loader_V6_Full_Bank0B.bin) |

The full builds add a seven-entry directory display, color RAM handling, border flicker, secondary-address relocation and temporary C128 2 MHz operation in C64 mode. On a C128 the faster clock can disrupt the 40-column picture during loading.

Two additional bank-0 builds preserve the original source defaults and **allow loads below $0400**. Choose [standard](bin/T64Loader_V6.bin) or [standard with C128 acceleration](bin/T64Loader_V6_C128.bin) only if you need that behavior.

Only bank 0 starts automatically. For a compilation cartridge, place one selected prefix and its T64 together at the matching physical bank. Call the installer through the second header vector with that bank visible. See the [loader guide](docs/loader.md) for offsets, RAM use and assembler switches.

## Compatibility

- Programs must use the KERNAL LOAD vector and leave the resident code intact. Custom disk protocols and byte-oriented file access bypass the loader.
- **SAVE acknowledges success without storing data.** VERIFY returns an error. Use emulator snapshots if you need to preserve progress.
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
