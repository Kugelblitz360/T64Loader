# T64Loader V6.2

V6.2 adds [per-file disk priority](drive8.md#prefer-drive-8-for-selected-files) for named LOAD. With selections, the prefix is 1,024 bytes. OPEN remains a stock KERNAL operation.

Enable [Drive 8 fallback](drive8.md) for disk LOAD on misses and actual SAVE. The sizes and behaviour below describe V6.0 compatibility with fallback off. See the [release guide](releases.md) for V6.1 binaries.

The original V6 package contains four 512-byte and six 768-byte cartridge prefixes. No PRG address or T64 is included. T64Loader_V6.bin uses the source defaults. T64Loader_V6_C128.bin changes only C128_FAST to 1.

## 512-byte builds

| Binary | Starting bank | Byte offset in ROM | Code | RAM including name |
|---|---|---|---|---|
| T64Loader_V6_512_Bank00.bin | $00 | $00000 | 508 bytes | $033C–$03E4 |
| T64Loader_V6_512_Bank08.bin | $08 | $10000 | 512 bytes | $033C–$03E6 |
| T64Loader_V6_512_Bank0A.bin | $0A | $14000 | 512 bytes | $033C–$03E6 |
| T64Loader_V6_512_Bank0B.bin | $0B | $16000 | 512 bytes | $033C–$03E6 |

All four files are exactly 512 bytes. Bank 0 has four bytes of alignment padding. Append the T64 directly to the chosen binary. For a standalone bootable cartridge, use T64Loader_V6_512_Bank00.bin in the copy command below. For other banks use the placement instructions below. The autostart code runs on cold entry. Calling the second header vector only installs the hooks.

To reproduce these builds, start from the supplied source defaults and set COMPILEFORBANK to the desired bank, ALT_CRT_INIT=0 for stock KERNAL initialization and LOAD_UNDER_0400=0 for protection. Keep ENABLEAUTOSTART=1 and ZP_END_ADDRESS=1. Loads starting below $0400 are rejected. Successful loads report the exclusive end in $AE/$AF and X/Y.

These builds use the file address and omit directory display, color RAM redirection, border flicker, secondary-address relocation and C128 acceleration. Both IRQ overrides are off. Choose a full-featured build if you need those optional loader features.

Each 512-byte binary passed 97 synthetic instruction tests at its own bank, including autostart, end-address reporting, the $03FF/$0400 protection boundary and bank transitions. These tests do not cover a full ROM reset, VICE or physical hardware.

## Full-featured 768-byte builds

| Binary | Starting bank | Byte offset in combined ROM | RAM including name |
|---|---|---|---|
| T64Loader_V6_Full_Bank00.bin | $00 | $00000 | $033C–$03F8 |
| T64Loader_V6_Full_Bank08.bin | $08 | $10000 | $033C–$03FA |
| T64Loader_V6_Full_Bank0A.bin | $0A | $14000 | $033C–$03FA |
| T64Loader_V6_Full_Bank0B.bin | $0B | $16000 | $033C–$03FA |

Choose the binary matching the physical start of your loader. Each is an independent alternative. For the nonzero banks, install through the vector at $8002 with the selected bank visible. Do not concatenate the four stubs.

To reproduce the full builds, start with T64Loader_V6.asm, set COMPILEFORBANK to the indicated bank and set ENABLEDIRECTORY, COLORRAMFIX, FLICKER, SECOND_ADDR and C128_FAST to 1. Set LOAD_UNDER_0400 to 0 for low-memory protection. Keep ENABLEAUTOSTART, ALT_CRT_INIT and ZP_END_ADDRESS at 1. Keep both IRQ overrides at 0 to restore the caller's interrupt state. RAMSTART remains $033C.

ACME assembled all four prefixes. Each passed 98 synthetic instruction tests at its own bank, including bank crossings, clock restoration and the end of bank 127. The bank-zero build was also tested in VICE.

## Build and package

Run these commands from the repository root. Use ACME to rebuild after changing switches. The following commands run in Windows Command Prompt with ACME and VICE cartconv on PATH. Skip the first line for the supplied binaries. For a prebuilt loader replace T64Loader_V6.bin in the copy command with the desired path under bin, for example bin\T64Loader_V6_512_Bank00.bin.

```bat
acme -f plain -o T64Loader_V6.bin src\T64Loader_V6.asm
copy /b T64Loader_V6.bin+game.t64 game.bin
cartconv -i game.bin -o game.crt -t md -p
```

Append the tape immediately after the assembled output. For the 512-byte builds the T64 begins at $8200 in the starting bank. For the 768-byte builds it begins at $8300. Never add a second header or manually pad the prefix. For a nonzero COMPILEFORBANK, place the combined image at that bank boundary and call the second header vector with that bank visible. Only bank 0 starts automatically. Leave T64 offsets relative to the T64.

| Build | Bytes before padding | Prefix | RAM including 16-byte name |
|---|---:|---:|---|
| Supplied default | 568 | 768 | $033C–$03E4 (169 bytes) |
| Supplied C128 | 585 | 768 | $033C–$03F5 (186 bytes) |
| Earlier bank 8 stress test with both IRQ overrides enabled | 751 | 768 | $033C–$03FC (193 bytes) |

## Switches and behavior

* RAMSTART and COMPILEFORBANK retain their V5 meanings. Keep the resident code and filename scratch visible with both $37 and $33 at $01. Avoid I/O and any destination that overwrites the active loader. The installer copies only the resident code.
* ENABLEAUTOSTART recognizes ! followed by four uppercase hex digits in slot zero. Invalid syntax or a failed cold load falls back to BASIC. Normal LOAD calls cannot reuse the launch jump. Empty names and a single * select the first active slot. Other names retain prefix matching, so order still matters.
* ENABLEDIRECTORY displays the T64CRT banner at BASIC startup and prints up to seven active 16-character names for LOAD "$". It uses stock screen CHROUT and replaces control characters with spaces. It returns the existing BASIC end pointer in X/Y. It does not construct a directory program.
* ALT_CRT_INIT selects the shortened initialization path with the VIC table. Setting 0 uses the KERNAL RAM test and screen initialization. The alternate path stops at $D02E and supplies the full memory-top address.
* COLORRAMFIX maps I/O only for loads entirely inside $D800–$DBFF, including an exclusive end of $DC00. Each file sets its own mapping. Other writes in the I/O area go to RAM. FLICKER increments the border at an 8 KiB source-bank crossing.
* SECOND_ADDR=1 honors the caller address at $C3/$C4 when SA is zero. Autostart uses the file address. LOAD_UNDER_0400=0 checks the actual destination after relocation. The supplied V5 default of 1 permits potentially destructive low loads. Use only with trusted files.
* ZP_END_ADDRESS controls the exclusive end at $AE/$AF. With it disabled the search uses $C1/$C2 instead. Successful data loads always return X low and Y high. The device byte $BA and CPU port $01 are preserved. SEI_AFTER_EXIT and CLI_AFTER_EXIT override the restored IRQ flag. CLI wins when both are set, matching V5 order.
* SAVE returns carry clear without storing data. VERIFY is rejected to avoid accidentally writing memory. Rejected requests and misses return carry set and A=4. The hook captures all devices. It does not implement OPEN or byte-oriented reads.
* C128_FAST saves $D030 with I/O visible, sets bit 0 for copying, then restores the register on completion or bank overflow. It does not change $D011. Expect 40-column picture disruption. Use with a blank loading screen and verify the actual cartridge can handle faster accesses. Keep the default for timing-sensitive loaders. No speedup has been measured.

## Image constraints

Use valid PRG entries. The directory must fit in the loader bank, at most 230 slots with a 768-byte prefix or 238 with a 512-byte prefix. The search uses the 16-bit capacity field, rejects impossible counts and skips type-zero slots. An end word of zero with a nonzero start means $10000. Empty and other wrapped ranges are rejected. Validate physical size, offsets and destination ranges during packaging. A read past bank 127 returns an error after a possible partial copy. The loader cannot detect a truncated image or protect all live state from overwrites. SEI does not mask NMI.

## Verification

The WebAssembly build of ACME assembled all 2,048 Boolean switch combinations at bank 8 with RAMSTART=$033C, the two original bank-0 binaries, and a relocation example at $C000 in bank 127. Assembly-time guards check the prefix size, bank number, installer length and default cassette-buffer allocation.

The repository test suite runs 972 synthetic cases across the ten binaries. They covered address relocation, deleted slots, names, errors, clock restoration, bank boundaries, color RAM mapping, a directory output stub, and sequences of autostart, SAVE, miss and empty-name LOAD. The harness models the relevant instructions, bank latch and registers. It does not run the complete KERNAL reset, emulate VIC timing or verify real display output. See the [VICE report](vice-results.md) for the bank-zero emulator tests. Physical hardware remains untested.

[Original loader documentation](https://www.dreisechzig.net/t64.html) · [C64 ROM listing](https://www.pagetable.com/c64ref/c64disasm/) · [C128 Programmer’s Reference Guide](https://www.pagetable.com/docs/Commodore%20128%20Programmer%27s%20Reference%20Guide.pdf#page=599)
