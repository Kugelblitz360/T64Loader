# Changelog

## [V6.2 and V7.2](docs/releases.md)

- Prefer drive 8 for selected cartridge filenames on LOAD and, with MDX, read OPEN. Fall back to the original cartridge copy when the disk copy is missing.
- Add a multi-select filename list, the repeatable `--disk-first` option and a live compatibility label.
- Keep all 512 existing templates and add 256 disk-first variants without using additional resident RAM.
- Include a score demo, sample disk and updated Windows and VICE screenshots.

## [V6.1 and V7.1](https://github.com/Kugelblitz360/T64Loader/blob/V7.1/docs/releases.md)

- Add optional drive 8 fallback and disk SAVE for both families. V7.1 also supports concurrent cartridge and disk streams, write and append.
- Display the active compatibility mode in the shared builder. Preserve all original fallback-off templates.
- Add real disk-image regression tests in VICE and prebuilt drive 8 prefixes.

## [V7.0](docs/V7.md)

- Build CRT, T64 and raw BIN outputs from folders, tapes and disks with the desktop app or Python CLI.
- Add patchable templates, RAM relocation, bank selection, SYS detection and optional filtering of directory art.
- Add the experimental MDX loader with 1–10 read-only channels, a 125-byte maximum resident footprint and optional C128 acceleration.
- Generate a separate seven-program autostart menu for both loader families.
- Retain the original V6 assembler source and all ten released binaries unchanged.

## [V6.0](https://github.com/Kugelblitz360/T64Loader/releases/tag/V6)

- Separate cold autostart from ordinary LOAD returns. Balance SAVE and error paths and preserve the caller's device number and CPU port.
- Handle file-name limits, unused slots, empty ranges and relocated destinations. Return the exclusive end address in X/Y and optionally in zero page.
- Include the physical base bank in T64 offset calculations. Stop on a bank overflow and avoid an extra switch when the final byte is at $9FFF.
- Use Y for the low destination byte. Copy only the resident code into the cassette buffer.
- Correct the VIC initialization bounds, secondary-address handling, directory listing and color RAM boundary at $DC00.
- Add optional C128 2 MHz copying and restore the previous clock setting on exit.
- Supply ten preassembled prefixes including compact and full variants for banks $00, $08, $0A and $0B.

## V5

The Joker's revision corrected source bank calculation at 8 KiB boundaries and added zero-page end-address reporting. See the [original project page](https://www.dreisechzig.net/t64.html).
