# Drive 8 fallback

Select **Drive 8 fallback** after choosing a profile and before building the cartridge. This is a build-time setting. Existing cartridges and all default profiles keep their original behaviour.

```sh
python tools/t64cart.py Games --profile channels-fast --drive8-fallback --info
```

Use `--no-drive8-fallback` to explicitly disable it. With ACME set `-DDRIVE8_FALLBACK=1` for the appropriate loader. A T64 export alone contains no loader settings.

## Reading from the cartridge and drive

For `LOAD"GAME",8,1`, the loader first checks the cartridge using its normal matching rules, including prefix matching. If there is no match it switches the cartridge off and calls the stock KERNAL LOAD handler with the original filename, device and secondary address. Disk errors propagate normally. A matched cartridge entry rejected by a destination check does not cause a disk retry. The cartridge directory command lists the cartridge only.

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

SAVE uses the stock KERNAL. Explicit write and append modes, replace syntax and secondary address 1 on device 8 go to the disk. Use a writable disk and normal DOS naming and replacement rules. No cartridge data is changed. **Choose names for mutable files that do not match cartridge entries.** A new disk file with the same name as a cartridge entry will be hidden by that entry on subsequent reads.

Opening an existing cartridge stream for reading and then calling CHKOUT does not turn it into a writable file. Close it and reopen for writing. Cartridge REL files remain read-only. For REL positioning, open the cartridge REL file before opening an empty channel 15. Close that command channel before using disk commands. Without an open cartridge REL file, channel 15 goes to the disk. This option uses KERNAL calls, so it cannot intercept custom fastloaders or direct IEC access.

## Implementation and tests

The MDX profiles keep the 125-byte resident footprint with ten slots. Their fallback prefix uses 2,304 ROM bytes, allowing 244 user entries. V6 uses the normal KERNAL cold start to give the drive time to initialize and reuses the 16 boot bytes for the filename after launch. The compact profile grows from 512 to 768 ROM bytes with this option. Check the GUI memory map or CLI `--info` for each build.

Run `node tests/vice/assemble.mjs`, then `python tests/vice/drive8.py <VICE-bin-directory>`. The test creates temporary D64 images using c1541. It checks cartridge priority, disk SAVE and LOAD, missing files, stream writes and appends, mixed file handles and cartridge REL positioning. It never mounts a user disk.
