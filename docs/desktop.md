# T64Loader desktop builder

Run **T64Loader.exe** from the standalone Windows x64 ZIP. For the Python edition, open **T64Loader.pyw**. The single file includes the Python builder and all patchable templates. It needs Python 3.10+ with Tk. No assembler, extra pip packages or network connection are needed. If .pyw has no file association, run `python T64Loader.pyw` from its folder.

## Make a cartridge

1. Choose **Folder** for PRG, SEQ and REL files, or **Image** for a T64, D64 or D81. The scan is nonrecursive. The image picker reads one image per conversion.
2. Set **Cartridge title** and **Output file** separately. The title appears in the CRT header, T64 export and MDX catalogue. The output path supplies the filename stem. The GUI adds the selected extensions. It defaults to a bootable CRT. Choose **All three** for CRT, BIN and T64. A BIN is a segment for use in a compilation.
3. Choose **V6.2 · Loader only** for PRGs or **V7.2 · Loader + channels** for OPEN, CHRIN, SEQ or read-only REL. Select a profile to apply its defaults. The six checkboxes override those defaults individually. **Reset options** restores them. Keep ten channel slots unless you know the program's peak simultaneous open file count, including the command channel.
4. Select a starting bank and ROM size, or leave 0 and Auto. Start banks accept decimal, 0x0A, $0A or A. Choose an autostart PRG if desired. Automatic uses an existing !HHHH entry or starts BASIC. Custom entry addresses in the GUI are hexadecimal. A blank entry field uses the PRG load address. Choose an executable machine-code entry.
5. Check the tape buffer diagram, generated prefix size and bank range. Click **Build cartridge** or press Ctrl+Enter. The GUI rereads the source at build time. Existing outputs require **Overwrite** and confirmation. A source tape cannot be replaced by an export.

## Loader versions

Select **[Drive 8 fallback](drive8.md)** after selecting your profile. The header shows V6.0 or V7.0 compatibility with fallback off, V6.1 or V7.1 compatibility with fallback on, and V6.2 or V7.2 when you select files for disk priority. Fallback is off by default. **SAVE only writes to disk with fallback enabled.** See the [release guide](releases.md) for downloads and original versions.

After enabling fallback, click a filename in **Prefer drive 8 for selected files** under the memory map. Use this for high scores or preferences supplied with cartridge defaults. Click again to deselect. See [disk priority](drive8.md#prefer-drive-8-for-selected-files).

### V6.2 loader only

![V6.2 with SCORES selected and 165 bytes of resident code and state](images/windows-v6.png)

### V7.2 loader and channels

![V7.2 with SCORES selected and 125 bytes of resident code and state](images/windows-builder.png)

## Directory art

Select **Ignore warnings** next to Overwrite to skip entries with names that cannot be converted, PRGs starting below $0400 and files with fewer than two payload bytes. This is off by default. Switching it on rescans the current folder or image and updates the autostart choices. Click the **skipped** count near Build to review the entries and reasons. Omitted entries are excluded from all outputs, including the T64 export. Check the list because a real program might need a skipped file.

With **Ignore warnings** enabled, the first valid file for each normalized name is kept. Later duplicates appear in the skipped list. Disk and tape images use directory order. Folders use case-insensitive filename order. A skipped entry never reserves a name.

Broken disk chains, invalid offsets, memory overlap and an empty result still stop the build.

## Suggested SYS entry address

Choose a specific PRG in **Autostart PRG**. For a program loaded at $0801 the GUI follows linked C64 BASIC lines and looks for the first literal SYS target inside the loaded file. For example, SYS 2061 fills in **$080D** and displays **JMP $080D**. The builder uses that address for cold autostart without changing the PRG. You can edit the hex value or clear it to use the load address.

Changing the input folder or image refreshes the PRG list. If the selected name exists in the new source, the GUI rereads its SYS address and drops the old manual override. Otherwise it returns to Automatic. A blank or unreadable source clears the list and address. Changing unrelated options keeps your manual address.

The scanner skips quoted text, REM comments, DATA and calculated expressions. If the BASIC code sets up the machine before SYS, jumping directly may bypass required initialization. Check the suggestion before building. Selecting Automatic keeps the existing !HHHH behaviour.

## RAM address

The suggested address is **$033C**. Use **Use tape buffer** to restore it. The bar spans the entire 196-byte cassette buffer from $033C through $03FF. Each tick represents a 16-byte interval. Colours correspond to the address ranges below it. An MDX loader with ten slots uses 125 bytes and leaves 71 free. Relocation changes the resident addresses and leaves the tape buffer free after installation. The bank-zero bootstrap of a nonzero-bank CRT still uses eight bytes at $033C temporarily during startup.

The GUI accepts hexadecimal with or without a $ or 0x prefix. The complete loader must fit in $033C–$03FF, $0800–$7FFF or $C000–$CFFF. MDX stub return addresses must share a page, so start at a low byte of $00–$E2. Try $C000 only when the program leaves that range unused. The builder checks known PRG destinations and the enabled MDX catalogue. It cannot predict BASIC growth, decompression, dynamic memory use or run-time SA 0 relocation. Reserve the entire displayed region. Do not call the hooks from interrupts.

## Image compatibility

The importer follows [VICE's T64 file format, section 17.2](https://vice-emu.sourceforge.io/vice_17.html). It accepts normal type-1 PRG and SEQ entries, skips empty slots and checks directory boundaries and payload offsets. Snapshots and raw tape blocks are unsupported. The importer can recover the legacy $C3C6 end marker when the recorded length exceeds the available bytes. A T64 export cannot preserve REL record lengths. Retain the original disk or folder for REL.

See the [builder guide](packer.md) for all switches, input limits and bank placement.

## Development

Run `python tools/gui.pyw` from the repository. Run `python tools/standalone.py` to produce both `build/T64Loader.pyw` and `build/t64cart.py`. The desktop version and CLI share the same preparation, relocation, validation and output logic. Run `python tests/gui_smoke.py` on a desktop with Tk to exercise all four input types using temporary files.

## Create Loader Menu

Check **Create Loader Menu** in place of selecting a single autostart PRG. The builder lists the first seven PRGs in the filtered cartridge directory. SEQ and REL entries take no menu positions. Additional files stay on the cartridge for named loads. The builder reads the directory once and embeds the choices in a normal PRG. The menu works with both V6 and MDX, including builds without the directory command.

Review the **JMP (hex)** column. An explicit `!HHHH` filename takes priority, followed by a recognized BASIC SYS at `$0801`. **Load** means the builder used the load address as a fallback. Edit it if the executable entry point differs. Each address must lie within its PRG. The menu jumps to machine code. A BASIC-only program that needs RUN requires its own machine-code launcher.

Choose an output outside the input folder so the next scan cannot import the generated PRG. **Build cartridge** writes `<output>.menu.prg` and places the same program first in the selected outputs. This consumes one directory slot and 2,815 payload bytes before alignment. The cartridge autostarts it at `$080D`. The T64 is an archive and does not store the cartridge's explicit jump setting. If rebuilding from that tape, select the existing menu as the single autostart PRG.

Use cursor up/down or joystick port 2 to move the highlighted row. Return, Space or fire loads that program. Number keys launch a choice directly. If LOAD fails, the border flashes. Reset to return to the menu.

The menu uses screen RAM, colour RAM and `$0801–$12FF`. A temporary copy of the filename, address and transfer routine at `$02A7–$02CA` lets the chosen program overwrite the menu. The resident loader and channel allocation stay unchanged.

For the same automatic suggestions from the command line, run `python tools/t64cart.py Games --menu --format all`. To regenerate the included template from `src/menu.asm`, run `node tools/menu.mjs`, `node tools/checksums.mjs` and `python tools/standalone.py`. Test with `python tests/vice/menu.py <VICE-bin-directory>`.
