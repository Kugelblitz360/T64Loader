# T64Loader V6.2 and V7.2

The shared Windows and Python builders now let you choose which cartridge files should come from drive 8 when a disk copy exists. The first run can use the original high scores. After the game saves them, the next named read uses the disk.

| Family | Current release | Previous releases |
|---|---|---|
| Loader only | [V6.2](https://github.com/Kugelblitz360/T64Loader/releases/tag/V6.2) · [Full ZIP](https://github.com/Kugelblitz360/T64Loader/releases/download/V6.2/T64Loader_V6.2_Full.zip) | [V6.1](https://github.com/Kugelblitz360/T64Loader/releases/tag/V6.1) · [V6.0](https://github.com/Kugelblitz360/T64Loader/releases/tag/V6) |
| Loader + channels | [V7.2](https://github.com/Kugelblitz360/T64Loader/releases/tag/V7.2) · [Full ZIP](https://github.com/Kugelblitz360/T64Loader/releases/download/V7.2/T64Loader_V7.2_Full.zip) | [V7.1](https://github.com/Kugelblitz360/T64Loader/releases/tag/V7.1) · [V7.0](https://github.com/Kugelblitz360/T64Loader/releases/tag/V7) |

## Select a mode

Choose your source and profile first. The builder header shows which behaviour the generated cartridge will use.

| Settings | V6 family | V7 family |
|---|---|---|
| Fallback off (default) | V6.0 compatible | V7.0 compatible |
| Drive 8 fallback, no files selected | V6.1 compatible | V7.1 compatible |
| Drive 8 fallback, one or more files selected | V6.2 disk-first LOAD | V7.2 disk-first LOAD and read OPEN |

**With fallback off, SAVE acknowledges success without writing data.** With fallback on, SAVE uses the KERNAL and MDX routes disk writes and appends to the drive. A matching disk file takes priority for selected names regardless of age. Other names stay cartridge-first. See the [drive 8 guide](drive8.md) for channel usage, naming and limitations.

## Try it in VICE

Open `demo/MenuDemo.crt` from the full ZIP with an empty drive 8 and press **2** for **CHECK SCORE**. The cartridge supplies **001000**. Attach `demo/Scores.d64` to drive 8, reset the machine with the cartridge still inserted, and press **2** again. The same program now reads **009900**. This demo only reads data. The automated tests separately exercise actual SAVE and reload.

## Files and compatibility

Both release tags share one source revision. Each full ZIP includes the Windows app, Python tools, source, tests, documentation, a family-specific demo, prebuilt prefixes and the previous full archive for that family. The original V6 and V7 releases retain their original tag names.

All 512 earlier templates are unchanged. Another 256 templates add disk priority. The V6.2 prefix uses 1,024 ROM bytes and allows 222 entries. V7.2 uses 2,560 ROM bytes and allows 233 user entries. Neither adds resident RAM over the corresponding fallback configuration. MDX uses 125 bytes with ten slots.

The [disk-first prefixes](../bin/disk-first/) have an empty selection mask. Use the GUI or `--disk-first` to set the bits for your final directory. The [older fallback prefixes](../bin/drive8/) remain available. MDX always needs the builder to create its index.

All six profiles were tested with writable D64 images in VICE on C64 and C128 in C64 mode. Tests covered initial cartridge reads, saved copies, unselected names, missing files, append and mixed channels. Additional tests covered disconnected and empty drives and REL positioning. Physical hardware remains untested.
