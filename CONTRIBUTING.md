# Contributing to T64Loader

Work from the repository root. The canonical source is [src/T64Loader_V6.asm](src/T64Loader_V6.asm). Keep the defaults and profile overrides in sync with [the loader guide](docs/loader.md).

## Local checks

1. Install ACME on PATH and Node.js 22 or later. Set `ACME` to an executable path if needed. Alternatively set `ACME_WASM` to a local WASI build of ACME.
2. Run `node tools/build.mjs --check` to compare each rebuilt prefix with the committed bytes. Omit `--check` when deliberately changing those bytes.
3. For an intentional release update, inspect the symbol files under `build/`, copy the reviewed binaries into `bin/`, then run `node tools/checksums.mjs` to regenerate SHA256SUMS.
4. Run both `node tools/build.mjs --check` and `node tests/loader.mjs`. Include size and compatibility changes in the pull request.

For a single custom build, edit a working copy of the source and use `acme -f plain -o custom.bin src/T64Loader_V6.asm`. Keep the tape immediately after the assembled bytes.

## Testing on a machine

The harness implements only the instructions needed by the exercised paths. It intercepts CHROUT, uses logical stack frames and starts with the installer. It cannot verify all status flags, interrupt timing or the KERNAL reset sequence.

Before releasing, try a cold BASIC boot and a !HHHH autostart in VICE. Check a missed name followed by a good load, a file spanning a bank boundary, and a named load from beneath cartridge ROM. For C128 builds check display recovery and the original $D030 value after copying. Report the exact prefix, machine model, emulator version and smallest reproducible case. Use redistributable test data only.
