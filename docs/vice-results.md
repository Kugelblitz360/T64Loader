# VICE 3.10 test report

The four bank-zero V6 binaries were exercised on GTK3VICE 3.10 for Windows with x64sc and x128. The Magic Desk CRT starts x128 in C64 mode. Each case cold-booted a cartridge with an autostart test program at $1000. No user games or third-party ROM images are included in this repository.

## Measured LOAD time

The program blanks the display, disables maskable interrupts, opens the CIA 2 timer pair as a 32-bit down-counter, and calls KERNAL LOAD at $FFD5 for a 32,768-byte payload. The measured interval includes LOAD dispatch, directory search, bank changes, cleanup and a few fixed timer instructions. It excludes boot and first-file autostart. Lower counts are faster. Warp changes the host run time, not this emulated interval.

| Machine | Standard | Fast | Compact | Full | Standard / fast |
|---|---:|---:|---:|---:|---:|
| x64sc PAL | 921,485 | 921,506 | 922,131 | 921,571 | 1.0000× |
| x128 PAL, C64 mode | 921,485 | 480,054 | 921,793 | 480,107 | 1.9195× |
| x64sc NTSC | 921,485 | 921,506 | 921,878 | 921,571 | 1.0000× |
| x128 NTSC, C64 mode | 921,485 | 479,444 | 921,878 | 479,497 | 1.9220× |

Standard and fast differ only in C128_FAST. On x64sc enabling the switch costs 21 timer ticks. On x128 it cuts elapsed LOAD time by about 48%. The full profile also enables fast mode. This is a measurement for a single multi-bank transfer, not a prediction for every file or for boot time.

### What the tests checked

- Compared all 32,768 bytes at $2000–$9FFF to a deterministic pattern. Checked carry clear, X/Y and $AE/$AF equal to $A000 for every profile.
- Sampled $D030 before and after the timed LOAD. A separate boot stops at the fast loader's first bank selection while I/O is still visible. On x128 the observations were $FC → $FD → $FC. On x64sc all three reads returned $FF.
- Ran the ROM-based KERNAL channel test, numbered BASIC test, LOAD "$",8 directory test and resident-memory stress test on both machines and both video standards. Each suite uses nine boots per model, 36 boots in total across PAL and NTSC. The first five boots per model cover V6. The four others exercise the channels profile.
- All four resident-memory runs passed. A 2,048-byte autostart program filled the entire former $C000–$C7FF workspace. The test read a name beneath the cartridge at $8000, opened ten handles with different positions, closed a middle handle with the last one selected, and used the moved handle again. It loaded a 24 KiB PRG from slot 174 while streams remained open and resumed reading. The load crossed 8 KiB and 64 KiB source boundaries. The test exposed RAM under BASIC before checking all 24,576 bytes, the original 2,048-byte program and the four $A5 guard bytes at $03FC–$03FF. All matched.
- The channel harness read a 10 KiB SEQ pattern across a bank boundary, switched between concurrent streams, read PRG address bytes, positioned record 257 byte 3 and checked the final data byte with status $40. It checked channel responses 00, 50, 51 and 26, and the file count after CLOSE and CLALL. BASIC GET#, INPUT# and PRINT# returned the expected values. LIST displayed the linked catalogue.
- A separate comparison with VICE cartconv on the same fast-profile PRG image produced an identical CRT. VICE c1541 imported the two PRGs. Its -tape conversion to D64 reported SEQ data as PRG too, so that conversion is unsuitable for preserving file types or REL metadata.

### Scope

No physical C64, C128, flash cartridge, loader bank other than zero in VICE, or real game compatibility is claimed. The benchmark intentionally blanks the screen. It does not evaluate display artifacts, NMI timing or cartridge ROM timing. The extension tests exercise KERNAL vectors, not physical serial traffic.

## Reproduce from the source tree

Install Python 3.10+, Node 22+, ACME and VICE. Run from the repository root. Supply the directory containing both emulator executables. On Windows use the GTK3VICE bin folder. The runner was exercised on Windows.

```sh
node tools/build.mjs --check
node tools/channels.mjs --check
node tests/vice/assemble.mjs
python tests/vice/run.py /path/to/vice/bin
python tests/vice/run.py /path/to/vice/bin --ntsc
python -m unittest discover -s tests
```

The runner uses temporary synthetic inputs and the VICE monitor. A timeout or failed assertion signals that the observations differ. The exact cycle counts can vary by emulator version. The assertions compare the data and the ratio of the two equivalent profiles.
