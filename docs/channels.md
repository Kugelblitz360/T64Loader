# Experimental read-only channels for device 8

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

The loader uses **192 of the cassette buffer's 196 bytes**. The former $C000–$C7FF allocation is available to the program. The installed KERNAL vectors, normal file tables, CPU stack and ordinary KERNAL workspace still serve their usual roles. No extra application RAM is reserved.

| RAM | Bytes | Purpose |
|---|---:|---|
| $033C–$03B9 | 126 | Entry stubs, bank switching, return to caller, RAM copy loop |
| $03BA–$03E1 | 40 | Ten file entries with one directory index, a two-byte cursor and a record remainder each |
| $03E2–$03EB | 10 | Selected input, command and status |
| $03EC–$03F6 | 11 | Temporary work and saved zero-page pointer |
| $03F7–$03FB | 5 | Current bank, low address, remaining count and PRG header state |
| $03FC–$03FF | 4 | Unused |

The return address of each RAM entry stub selects a handler in bank 0. ROM handles the name search, directory interpretation, channel selection, REL positioning, errors and LOAD scheduling. The RAM routines briefly unmap the cartridge for a caller's filename, switch to another bank for a byte or page, then restore bank 0. On CHKIN or an active seek, ROM rebuilds the selected stream's cache. The high address lives in the RAM fetch instruction. Closing a file moves the last file's four bytes with the KERNAL table entry.

## Native cartridge layout

The PC builder resolves the autostart address, builds the linked BASIC catalogue and converts every source offset to a physical Magic Desk bank and a CPU-visible page. Both variants use a 2,048-byte prefix, ending with the eight-byte signature `MDX1PAGE`. The first directory entry is at $8800 in bank zero. A 24-byte entry has these fields.

| Offset | Bytes | Meaning |
|---:|---:|---|
| 0 | 16 | Uppercase PETSCII name, space padded |
| 16 | 1 | Initial low cursor byte, $FE for PRG with two load-address bytes, zero for streams |
| 17 | 1 | REL record size, zero otherwise |
| 18 | 2 | Little-endian PRG load address |
| 20 | 2 | Little-endian payload length excluding the PRG header |
| 22 | 1 | Physical bank number 0–127 |
| 23 | 1 | Source page $80–$9F, low address always zero |

Slot zero is the virtual directory PRG. Its name field holds the first unused slot number at byte zero and an optional little-endian autostart PC at bytes one and two. Slots 1–254 hold user files. The index must fit in bank zero. The builder can put payloads into the unused end of that bank. It aligns each payload to 256 bytes and puts the file that would waste the most trailing space last. Gaps cost up to 255 bytes per file. This trades cartridge storage for simpler addressing and a shorter inner copy loop.

The LOAD loop uses absolute indexed reads and writes. X counts bytes, with zero meaning 256, while Y starts at zero on each page. The KERNAL stream paths keep their four-byte cursor state per logical file. No T64 header, DOS sector traversal, REL side-sector lookup or hexadecimal launch parser is required in the cartridge.

### Optional C128 clock switch

Choose `--profile channels-fast` or assemble [channels.asm](../src/channels.asm) with `-DC128_FAST=1`. The normal build defaults to zero. The fast version saves $D030 at $03F6, reusing a byte after name parsing. It sets bit zero for bulk LOAD, including autostart and catalogue loads. It restores the original register when copying completes or a bank overflow aborts a transfer. OPEN, CHRIN, GETIN and command handling do not change clock speed. The code does not blank the display. Expect possible disruption of the C128 40-column picture during an accelerated transfer.

Run `node tools/channels.mjs --check` to rebuild both prefixes. Use the matching [packer](packer.md) to create the directory and payload pages. Rebuild previous cartridges from the original files. The implementation assumes stock ROMs, uses self-modifying code and cannot be re-entered. Do not reuse the cassette buffer or call these hooks from interrupt handlers. Code that bypasses the KERNAL and operates the IEC pins directly still bypasses this implementation. See [the emulator report](vice-results.md).
