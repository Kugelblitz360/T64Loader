# Experimental read-only channels for device 8

Use the [packer](packer.md) with `--profile channels`. This is a separate build, not a change to the ten released V6 binaries. It installs KERNAL-level file operations on a stock C64 ROM. It does not emulate a drive CPU, a DOS filesystem, IEC bus timing or custom fastloaders.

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

The packer places a 2,816-byte prefix, 64-byte tape header and up to 166 directory entries in bank zero. The final 256 prefix bytes contain an eight-byte signature, 216 bytes for slot-indexed record lengths and a synthetic catalogue entry. The linked BASIC directory follows the T64 data in the CRT. No extra entry is added to the independent tape.

The installer copies the service to $C000–$C6FF and reserves $C700–$C7FF for state. V6 retains the cassette buffer. Code in ordinary RAM can select any source bank without losing the running instruction stream. Existing software using that RAM or installing replacement vectors can conflict. The implementation uses self-modifying code, assumes stock ROMs and is not reentrant. Avoid NMI during calls.

A smaller future implementation could leave the parser in ROM, use a small RAM bank-switch trampoline and allocate channel state only when opened. Wider IEC compatibility would need a separate LISTEN/TALK state machine and a plan for applications accessing CIA pins directly. The current prototype intentionally tests the KERNAL approach first.

Build with `node tools/channels.mjs --check`. The script composes the stock-initialization V6 source with [channels.asm](../src/channels.asm) and generates a listing source in build/channels.asm. See [the emulator report](vice-results.md) for what was exercised.
