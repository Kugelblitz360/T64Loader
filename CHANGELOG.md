# Changelog

## V6

- Separate cold autostart from ordinary LOAD returns. Balance SAVE and error paths and preserve the caller's device number and CPU port.
- Handle file-name limits, unused slots, empty ranges and relocated destinations. Return the exclusive end address in X/Y and optionally in zero page.
- Include the physical base bank in T64 offset calculations. Stop on a bank overflow and avoid an extra switch when the final byte is at $9FFF.
- Use Y for the low destination byte. Copy only the resident code into the cassette buffer.
- Correct the VIC initialization bounds, secondary-address handling, directory listing and color RAM boundary at $DC00.
- Add optional C128 2 MHz copying and restore the previous clock setting on exit.
- Supply ten preassembled prefixes including compact and full variants for banks $00, $08, $0A and $0B.

## V5

The Joker's revision corrected source bank calculation at 8 KiB boundaries and added zero-page end-address reporting. See the [original project page](https://www.dreisechzig.net/t64.html).
