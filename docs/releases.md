# T64Loader V6.1 and V7.1

Both releases ship the same Windows x64 builder, Python GUI and CLI. The loader choices identify the two families. **Drive 8 fallback** is a build-time option and defaults to off. The header shows V6.0 or V7.0 compatibility when it is off. Rebuild the cartridge to change the setting.

| Family | Fallback off | Fallback on |
|---|---|---|
| V6.1 · Loader only | V6.0 LOAD hook | Cartridge-first LOAD with disk fallback and stock SAVE. OPEN stays with the KERNAL. |
| V7.1 · Loader + channels | V7.0 MDX channels | Cartridge-first LOAD and OPEN with disk fallback, stock SAVE and disk write and append streams. |

Select the source and profile first, then enable **Drive 8 fallback**. Reset options and profile changes restore the defaults. With fallback disabled, the legacy SAVE hook reports success without writing. Use distinct save filenames because the cartridge wins on reads. See [Drive 8 setup and limitations](drive8.md) for command channels, REL positioning and examples.

## Release downloads

| Version | Full package | Previous release |
|---|---|---|
| [V6.1](https://github.com/Kugelblitz360/T64Loader/releases/tag/V6.1) | [V6.1 full ZIP](https://github.com/Kugelblitz360/T64Loader/releases/download/V6.1/T64Loader_V6.1_Full.zip) | [V6.0 (original V6 tag)](https://github.com/Kugelblitz360/T64Loader/releases/tag/V6) |
| [V7.1](https://github.com/Kugelblitz360/T64Loader/releases/tag/V7.1) | [V7.1 full ZIP](https://github.com/Kugelblitz360/T64Loader/releases/download/V7.1/T64Loader_V7.1_Full.zip) | [V7.0 (original V7 tag)](https://github.com/Kugelblitz360/T64Loader/releases/tag/V7) |

Each full ZIP contains the shared source tree, tests, Windows executable, portable Python tools, documentation, a demo cartridge, the original release archive for that family and preassembled prefixes. The two tags share a source revision so the bundled tools and templates stay in sync. The original V6 and V7 tags and release assets are unchanged.

## Binary layout

- V6.1 prefixes in `bin/drive8/` include compact and full variants for banks 00, 08, 0A and 0B plus standard and fast for bank 00. The protected compact variant is 768 bytes with fallback. The original 512-byte builds in `bin/` disable fallback.
- V7.1 MDX prefixes in `bin/drive8/` use 2,304 ROM bytes and 125 bytes of resident RAM for ten handles. Build MDX images with the matching builder. Appending a T64 directly works only for V6.
- The builder contains 512 patchable templates. The 256 fallback-off templates match the previous release. Run `python t64cart.py --version` to identify the builder and use `--info` to confirm your configuration.

VICE 3.10 tests on C64 and C128 in C64 mode exercised all six profiles with temporary D64 images, including missing files, duplicate-name priority, SAVE, stream writes and appends. MDX tests also covered mixed handles and cartridge REL positioning. Physical hardware remains untested.
