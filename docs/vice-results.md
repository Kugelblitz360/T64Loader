# VICE 3.10 verification • MDX2MIR1

GTK3VICE 3.10 for Windows ran the bank-zero cartridges on x64sc and x128, each in PAL and NTSC mode. Magic Desk starts x128 in C64 mode. The test runner made 216 cartridge boots including the separate gate and builder tests and four disk-creation runs. No copyrighted game inputs or machine ROMs are included.

## 32 KiB KERNAL LOAD

The test program at $1000 blanks the display, disables maskable interrupts and uses CIA 2's two timers as one 32-bit down-counter around a LOAD from $FFD5. It checks every byte at $2000–$9FFF, carry clear and the exclusive end in X/Y and $AE/$AF. Startup, autoload and host warp speed are outside the timed interval. Lower emulated timer counts are faster.

| Machine | V6 standard | V6 fast | Channels | Channels fast | Channels speed ratio |
|---|---:|---:|---:|---:|---:|
| x64sc PAL | 921,485 | 921,506 | 456,278 | 456,301 | 1.000× |
| x64sc NTSC | 921,485 | 921,506 | 456,022 | 456,043 | 1.000× |
| x128 PAL | 921,485 | 480,054 | 455,937 | 237,801 | 1.917× |
| x128 NTSC | 921,485 | 479,444 | 456,022 | 237,457 | 1.920× |

The extended copy loop, directory and data placement differ from V6. The difference between the two channels columns isolates the clock option. On x64sc it costs 21–23 timer ticks. On x128 it cuts elapsed LOAD time by about 48%. The V6 compact and full profiles were also checked for correct payloads. These are measurements of one synthetic workload.

The preceding MDX1PAGE benchmark took 535,906 ticks on PAL x64sc and 279,155 ticks on accelerated PAL x128. The new implementation takes about 15% fewer ticks on both. The unrolled copy loop and reduced bank switching changed together, so the timings measure their combined effect.

Against the previous 157-byte mirrored build, the PAL 32 KiB LOAD took 253 additional ticks on normal x64sc and 300 more on accelerated x128. The benchmark excludes byte-at-a-time stream throughput.

## Patchable builder and nonzero banks

The additional 48 boots used both machines and both video standards. At banks 8, 10 and 11 the options test exercised explicit GAME:0x1003 autostart, a 24 KiB SA-zero transfer relocated to $4011, exclusive end $A011, border changes, both ends of colour RAM and clock restoration. It compared each raw segment with the corresponding CRT banks. Compact and accelerated MDX also started a one-bank program in physical bank 127. Bank 10 ran 32 KiB transfers with the four compact, full and MDX defaults, plus three-slot MDX stream and REL reads with both clock profiles. These are representative boot tests. The template checks separately compare patched output to ACME and verify the resident size.

## Register and memory checks

- The limit test exercised every size from one through ten on both machines, clocks and video standards. It opened N files, checked carry and error 1 on the next OPEN, selected and reselected the last channel, verified two consecutive bytes and checked CLALL. Every byte beyond the configured footprint retained its guard value.
- A separate program compared all 18 gate bytes and the CPU port at startup and after stock screen output, a missing-file OPEN, SAVE and CLALL. It also checked the final stack pointer.

- The monitor stopped at the mirrored ROM bank select at $800C with I/O visible. Fast x128 showed $FC before the timed load, $FD at the separate copy-entry breakpoint and $FC afterward. Normal x128 stayed at $FC. Both x64sc variants reported $FF. A deliberately malformed start at bank 127, page $9F forced an error after the first page. Carry was set and the clock was restored.
- Both channel profiles passed the 10 KiB sequential read across a bank boundary, PRG header reads, GETIN, the command channel, REL record 7,937 byte 3 and final-byte status. The tests checked status responses 00, 50, 51 and 26, OPEN, CLOSE, CLALL, BASIC GET#, INPUT#, PRINT# positioning and the linked directory.
- All eight RAM stress runs passed. A program occupying $C000–$C7FF used ten independent file handles, read a name beneath the cartridge, closed a middle handle with the last one selected, and resumed that handle. It loaded a 24 KiB PRG from slot 254 and resumed a stream. The monitor verified the entire payload including the bytes beneath BASIC ROM, the original 2 KiB program and all 71 unused guard bytes at $03B9–$03FF.
- For each video standard VICE created a D64 and D81 using c1541 and BASIC on emulated 1541 and 1581 drives. Both wrote a sequential file and two eight-byte REL records. DOS allocated 31 records. The importer retained all 248 bytes and the record size. Both machines ran the BASIC read test from both converted cartridges.
- The Python tests additionally exercise fragmented data chains, loop and sector checks, disk error maps, alignment, address bounds and filename validation.

There was no physical hardware or game compatibility test. The benchmark does not assess picture disruption, NMI timing, drive-specific fastloaders or physical cartridge ROM timing.

## Desktop builder verification

Twenty further VICE boots covered x64sc and x128 in C64 mode, PAL and NTSC. Four profiles imported a T64, booted at bank A with the loader relocated to $C8D0 and transferred 32 KiB. The monitor checked every payload byte and the LOAD vector. A three-slot accelerated MDX build at $C0DF also passed stream, REL and error checks. ACME comparison builds cover all template families with low-byte changes and page carries. The hidden Tk test drives the bundled GUI through directory, T64, D64 and D81 conversion, checking the title, channel count, overlap handling and source protection.

The GUI SYS test selected a tokenized 10 SYS 2061 stub from a folder and a T64, verified the editable $080D entry, and built V6 and MDX cartridges. All eight PAL and NTSC runs on x64sc and x128 reached $0812 after the code at $080D wrote $5A to $3000.

## Reproduce

Install Python 3.10+, Node 22+, ACME and VICE with x64sc, x128, c1541 and the standard machine and drive ROMs. Run from the repository root with the VICE bin directory as the argument.

```sh
node tools/build.mjs --check
node tools/channels.mjs --check
node tools/templates.mjs --check
node tests/vice/assemble.mjs
python tests/vice/relocate.py /path/to/vice/bin
python tests/vice/relocate.py /path/to/vice/bin --ntsc
python tests/vice/options.py /path/to/vice/bin
python tests/vice/options.py /path/to/vice/bin --ntsc
python tests/vice/run.py /path/to/vice/bin
python tests/vice/run.py /path/to/vice/bin --ntsc
python tests/vice/gate.py /path/to/vice/bin
python tests/vice/gate.py /path/to/vice/bin --ntsc
python -m unittest discover -s tests
```

The runner uses disposable inputs and the VICE monitor. A timeout or failed assertion signals a discrepancy. Exact timer counts can vary between VICE versions.
