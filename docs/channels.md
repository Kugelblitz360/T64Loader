# V7.2 MDX channels for device 8

V7.2 can [prefer disk files](drive8.md#prefer-drive-8-for-selected-files) on LOAD and read OPEN. It reserves 2,560 ROM bytes for the prefix and leaves the RAM layout unchanged.

Cartridge files are always read-only. V7.1 adds optional [drive 8 fallback](drive8.md) for disk reads and writes. The original V7.0 behaviour below applies with fallback disabled.

Use the [packer](packer.md) with `--profile channels` or `--profile channels-fast`. This is a separate build, not a change to the ten released V6 binaries. It installs KERNAL-level file operations on a stock C64 ROM. It does not emulate a drive CPU, a DOS filesystem, IEC bus timing or custom fastloaders.

## Working examples

Create HELLO.seq containing the bytes ABCD followed by a carriage return, then ZYX and another carriage return. Create D.8.rel containing exactly the sixteen bytes `RECORD 1RECORD 2`. Package the folder with the channels profile and boot the CRT. Use a numbered program because GET# and INPUT# cannot run in direct mode.

```basic
10 OPEN2,8,2,"HELLO,S,R"
20 GET#2,A$:PRINT A$
30 INPUT#2,B$:PRINT B$
40 CLOSE2
50 OPEN3,8,3,"D"
60 OPEN15,8,15
70 PRINT#15,"P"CHR$(99)CHR$(2)CHR$(0)CHR$(8)
80 GET#3,C$:PRINT C$
90 CLOSE3:CLOSE15
```

The results should be A, BCD and 2. For the last read the secondary address is 3, encoded as 96+3. Record 2, byte 8 selects the last byte of the second record. Both numbers start at 1. The record number is little-endian. See the [1541 user's guide, relative files](https://www.commodore-128.org/Library/Commodore%208%20Bit%20%20Hardware%20Manuals/Disk%20Drives/1541_Users_Guide.pdf#page=44).

Use `LOAD "$",8` followed by `LIST` to replace BASIC memory with the catalogue, or `OPEN2,8,0,"$"` for its PRG stream. The catalogue reports logical 254-byte blocks and zero writable blocks. No disk sectors are allocated.

## Interface and limits

- OPEN, CLOSE, CHKIN, CHKOUT, CLRCHN, CHRIN, CHROUT, GETIN and CLALL hook the KERNAL RAM vectors. Device-8 data channels have independent positions. Other devices use stock ROM entry points for those operations. LOAD still follows V6's all-device interception and skips non-PRG records. V6 SAVE still acknowledges without writing.
- The KERNAL table holds up to ten open files, including channel 15. Use distinct logical and secondary addresses. PRG streams include the two load-address bytes. SEQ streams return the original bytes. READST reports $40 on the final byte. After EOF another read returns CR with $40.
- OPEN matches complete names and accepts an optional 0: prefix and simple comma suffixes. Type hints do not enforce the file type. No globbing, partitions, drive numbers other than 0 or complete DOS grammar. Send uppercase PETSCII.
- The command channel accepts the binary P command at OPEN or via CHKOUT, CHROUT and CLRCHN. Use five bytes plus optional CR. A four-byte command defaults to byte 1. A fifth byte of 13 without a terminator is interpreted as CR, so send a second CR for offset 13. Select the next record explicitly after end-of-record. Data remains fixed-width, including padding. This is read-only random access, without side sectors or automatic resizing.
- Responses include 00, 26, 30, 50, 51 and 62. The I command acknowledges without a physical drive reset. Writes to data channels fail. CLOSE and CLALL release channels. Low-level serial entry points, block commands, raw tracks and disk writes remain outside the implementation.

## Memory and design

The default ten-slot build occupies **125 bytes** at $033C–$03B8. The program can use $03B9–$03FF and the full $C000–$C7FF area. The CPU stack, KERNAL vectors, file tables and working pointers retain their ordinary roles.

| RAM | Bytes | Purpose |
|---|---:|---|
| $033C–$0359 | 30 | Ten JSR entry stubs |
| $035A–$036B | 18 | Entry gate, also temporary workspace while mapped |
| $036C–$0382 | 23 | Exit and return, SAVE and hidden filename reads |
| $0383–$038B | 9 | Selected input, six command bytes, length and status cursor |
| $038C–$0390 | 5 | Stream page, bank, two-byte remaining count and PRG header state |
| $0391–$03B8 | 40 | Four arrays of ten bytes each |
| $03B9–$03FF | 71 | Unused by the loader |

### How the loader frees 32 bytes

Each vector stub pushes a unique return address. The gate saves flags, A and the CPU port before mapping ROM. ROM consumes the stub address to select the service. It saves X and Y and uses the first 13 bytes of the idle gate as workspace. The mirrored exit copies those 13 bytes back before it disables ROM or transfers control to a stock service. The installer generates all ten JSRs from one seed. This design still requires non-reentrant calls. Never invoke the hooks from IRQ or NMI handlers.

Relative to the 157-byte build, resident code shrinks from 91 to 71 bytes. Reusing the gate eliminates 11 separate scratch bytes. Reading the low address directly from the selected file cursor saves one more. Restoration adds work on every intercepted call, including each streamed byte. The LOAD loop itself is unchanged.

Each file-table slot keeps an eight-bit directory index, a 16-bit position and a REL remainder byte. A three-byte record containing just index and position would lose the distinction between end of record and the beginning of the next record at the same offset. A shared bitmap could encode this distinction, but would also require calculating the remaining record length on reselection and moving bits on CLOSE. The 125-byte design keeps constant-time access to the remainder.

### Manual file-table limit

Use `--max-channels N` with either channels profile or assemble with ACME `-DMAX_CHANNELS=N`. The default is 10. The builder never infers a smaller value from the number of files. Resident size is **85 + 4 × N bytes**. The first free address is $0391 + 4 × N.

| Slots | Resident bytes | First free | Free bytes |
|---:|---:|---|---:|
| 10 | 125 | $03B9 | 71 |
| 9 | 121 | $03B5 | 75 |
| 8 | 117 | $03B1 | 79 |
| 7 | 113 | $03AD | 83 |
| 6 | 109 | $03A9 | 87 |
| 5 | 105 | $03A5 | 91 |
| 4 | 101 | $03A1 | 95 |
| 3 | 97 | $039D | 99 |
| 2 | 93 | $0399 | 103 |
| 1 | 89 | $0395 | 107 |

Count simultaneous KERNAL file-table entries, including the command channel, repeated opens of the same file and other devices. Device 8 rejects an OPEN with carry set and error 1 when the table already has N entries. Other devices retain stock handling. An OPEN command on channel 15 used alongside a REL stream needs at least two slots. LOAD does not allocate a slot. The directory limit stays at 254 files.

### Why one shared page

Magic Desk switches the whole $8000–$9FFF window through $DE00. See [VICE manual §17.14.3.20](https://vice-emu.sourceforge.io/vice_17.html). In this design the builder repeats $8000–$80FF at exactly the same address in every bank. Code can therefore continue executing after changing banks. The selected start bank alone contains the full installer, directory, handlers and RAM image. Only enter the reset and install vectors with the start bank selected.

* LOAD selects the starting bank, changes banks only after $9FFF when data remains, then restores the start bank once. A 32 KiB transfer in the timing fixture spans five banks. Counting instructions on that path gives six $DE00 stores versus 256 in MDX1PAGE, excluding entry, filename access and exit. Some stores reselect the same bank.
* A stream read prepares the cursor, selects its data bank and returns via the shared ROM epilogue directly to the RAM exit. That drops one $DE00 write per data byte, from four to three including entry and exit. Each KERNAL call still starts in the selected home bank and returns with the cartridge disabled.
* Two more mirrored pages would cost another 512 bytes per subsequent bank without removing any of the remaining entry, exit or hidden-filename code. Those paths must work while cartridge ROM is absent. The compact error strings share a suffix so the stream page can occupy the former status ID byte.

Each additional bank supplies 31 pages ($8100–$9FFF), or 7,936 bytes. The mirror costs 256 × (banks − 1) bytes relative to MDX1PAGE, including 1,792 bytes on 64 KiB and 32,512 bytes on 1 MiB. A single 60 KiB SEQ named A with title TEST takes 63,820 bytes before padding in MDX1PAGE and 65,868 in MDX2MIR1, so that CRT grows from 64 to 128 KiB of ROM. Keep the earlier builder for capacity-sensitive projects. Rebuild from source files or disk images when switching formats.

## Native cartridge layout

The PC builder resolves the autostart address, builds the linked BASIC catalogue and converts every source offset to a physical Magic Desk bank and a CPU-visible page. Both default variants use a 2,048-byte prefix, ending with the eight-byte signature `MDX2MIR1`. The first directory entry is at $8800 in the starting bank, or $8900 with a 2,304-byte custom prefix. A 24-byte entry has these fields.

| Offset | Bytes | Meaning |
|---:|---:|---|
| 0 | 16 | Uppercase PETSCII name, space padded |
| 16 | 1 | Initial low cursor byte, $FE for PRG with two load-address bytes, zero for streams |
| 17 | 1 | REL record size, zero otherwise |
| 18 | 2 | Little-endian PRG load address |
| 20 | 2 | Little-endian payload length excluding the PRG header |
| 22 | 1 | Physical bank number 0–127 |
| 23 | 1 | Source page $81–$9F, low address always zero |

Slot zero is the virtual directory PRG. Its name field holds the first unused slot number at byte zero and an optional little-endian autostart PC at bytes one and two. Slots 1–254 hold user files (1–244 for the larger prefix). The index must fit in the starting bank. The builder can put payloads into the unused end of that bank. It aligns each payload to 256 bytes and puts the file that would waste the most trailing space last. Gaps cost up to 255 bytes per file. This trades cartridge storage for simpler addressing and a shorter inner copy loop.

LOAD saves $AC/$AD on the stack, uses them for the destination and $AE/$AF for the source, then restores $AC/$AD. The four-way unrolled indirect-indexed loop copies whole pages with Y wrapping and X counting pages. A separate loop handles the tail. Stream seeks divide the starting page relative to $81 plus the logical page offset by 31. The quotient advances the bank and the remainder selects the page. A ninth bit contributes eight banks and eight pages.

### Optional C128 clock switch

Choose `--profile channels-fast` or assemble [channels.asm](../src/channels.asm) with `-DC128_FAST=1`. The normal build defaults to zero. The fast version saves $D030 at $0366, reusing a byte after name parsing. It sets bit zero for bulk LOAD, including autostart and catalogue loads. It restores the original register when copying completes or a bank overflow aborts a transfer. OPEN, CHRIN, GETIN and command handling do not change clock speed. The code does not blank the display. Expect possible disruption of the C128 40-column picture during an accelerated transfer.

Run `node tools/channels.mjs --check` to rebuild both prefixes. Use the matching [packer](packer.md) to create the directory and payload pages. Rebuild previous cartridges from the original files. The implementation assumes stock ROMs, uses self-modifying code and cannot be re-entered. Do not overwrite the resident bytes or call these hooks from interrupt handlers. Code that bypasses the KERNAL and operates the IEC pins directly still bypasses this implementation. See [the emulator report](vice-results.md).
