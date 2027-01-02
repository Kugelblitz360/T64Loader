# Drive 8 fallback and disk priority in V6.2 and V7.2

Select **Drive 8 fallback** after choosing a profile and before building the cartridge. This is a build-time setting. Existing cartridges and all default profiles keep their original behaviour.

```sh
python tools/t64cart.py Games --profile channels-fast --drive8-fallback --info
```

Use `--no-drive8-fallback` to explicitly disable it. With ACME set `-DDRIVE8_FALLBACK=1` for the appropriate loader. A T64 export alone contains no loader settings.

## Prefer drive 8 for selected files

For high scores, include a default file on the cartridge, such as `HISCORE.prg`. Choose the source and profile, enable **Drive 8 fallback**, then click **HISCORE** in **Prefer drive 8 for selected files** under the memory map. Click additional names to select them, or click a selected name to deselect it. Build the CRT or BIN. Changing the source clears the selection.

```sh
python tools/t64cart.py Games --profile channels-fast --disk-first HISCORE --disk-first "PLAYER DATA" --info
```

Use the cartridge names as displayed, without the host file extensions. Each `--disk-first` enables drive 8 fallback. It cannot be combined with `--no-drive8-fallback`. A T64 file alone stores no priority settings.

1. On the first `LOAD"HISCORE",8,1`, if the drive has no matching file, the loader supplies the factory scores from ROM.
2. The game's normal SAVE writes to drive 8. Normal DOS rules for replacing an existing file still apply.
3. The next named read checks the disk again. A matching disk file takes precedence regardless of age. Remove it or change to a disk without that file to get the cartridge defaults again.

Both loader families handle exact, bare LOAD names. MDX also handles read OPEN, including `0:SCORES,S,R`. V6 OPEN always uses the stock KERNAL. Wildcards, abbreviated cartridge names and the initial nameless autoload do not trigger the check. Use literal filenames without `=` or leading `#` or `@`. Do not select a program if replacing it with a disk copy could invalidate the menu's JMP address.

The loader asks device 8 for a filtered 1541-style directory using secondary address 0. This adds disk access time only to selected reads. An inaccessible directory, empty drive, disconnected device or already open physical channel 0 leaves the cartridge copy in use. Once the directory indicates a match, the KERNAL handles the disk read and its errors. The loader does not compare timestamps, validate file contents or change DOS overwrite behaviour.

With one or more selections the V6 prefix is 1,024 bytes (222 entries) and the MDX prefix is 2,560 bytes (233 entries). The per-file flags and directory check live in ROM, with no additional resident RAM. Without selections, the original templates and sizes apply.

## Building custom prefixes

Run `python tools/drive8_prefixes.py --disk-first` to regenerate the unconfigured V6.2 and V7.2 prefixes. The ACME switch is `-DDISK_FIRST=1` with `diskfirst.asm` alongside the source. The 32 bytes starting 40 bytes before the end of the prefix form a little-endian bit mask. Bit 0 is reserved, bit 1 selects the first file, and so on. The builder applies this mask after inserting the menu or moving the autostart program. Use the builder to avoid selecting the wrong entry.

## Reading from the cartridge and drive

For an unselected file, `LOAD"GAME",8,1` first checks the cartridge using its normal matching rules, including prefix matching. If there is no match it switches the cartridge off and calls the stock KERNAL LOAD handler with the original filename, device and secondary address. Disk errors propagate normally. A matched cartridge entry rejected by a destination check does not cause a disk retry. The cartridge directory command lists the cartridge only.

Use **Loader + channels** for cartridge-first device 8 OPEN and streaming. It distinguishes cartridge handles from KERNAL disk handles, so disk and cartridge files can be open at the same time. Choose distinct logical file numbers and secondary addresses. Cartridge channel slots share the KERNAL file table with disk files. Allow enough slots for the total number of simultaneously open files. The V6 loader-only profiles intercept LOAD and leave OPEN and streaming to the KERNAL.

## Saving and updating files

```basic
SAVE"PROGRESS",8
OPEN2,8,2,"SCORES,S,W"
PRINT#2,12345
CLOSE2
OPEN2,8,2,"SCORES,S,A"
PRINT#2,23456
CLOSE2
```

SAVE uses the stock KERNAL. Explicit write and append modes, replace syntax and secondary address 1 on device 8 go to the disk. Use a writable disk and normal DOS naming and replacement rules. No cartridge data is changed. **Select the name for disk priority if the cartridge contains the default file.** Otherwise the cartridge copy continues to win on reads.

Opening an existing cartridge stream for reading and then calling CHKOUT does not turn it into a writable file. Close it and reopen for writing. Cartridge REL files remain read-only. For REL positioning, open the cartridge REL file before opening an empty channel 15. Close that command channel before using disk commands. Without an open cartridge REL file, channel 15 goes to the disk. This option uses KERNAL calls, so it cannot intercept custom fastloaders or direct IEC access.

## Implementation and tests

The MDX profiles keep the 125-byte resident footprint with ten slots. Without a disk-first selection their fallback prefix uses 2,304 ROM bytes, allowing 244 user entries. V6 uses the normal KERNAL cold start to give the drive time to initialize and reuses the 16 boot bytes for the filename after launch. The compact profile grows from 512 to 768 ROM bytes with this option. Check the GUI memory map or CLI `--info` for each build.

Run `node tests/vice/assemble.mjs`, then `python tests/vice/drive8.py <VICE-bin-directory>`. The test creates temporary D64 images using c1541. It checks cartridge priority, disk SAVE and LOAD, missing files, stream writes and appends, mixed file handles and cartridge REL positioning. It never mounts a user disk.
