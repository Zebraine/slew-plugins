# Slew plugins

These seven official WebAssembly modules use the [Slew](https://github.com/Zebraine/Slew)
ABI 5 host. Release 1.0.0 keeps the plugin IDs, versions and tool definitions
used by Slew 0.8.0 projects.

| Module | Components |
| --- | --- |
| `course` | Register file and RISC-V probe |
| `display` | 16×16 and 32×32 framebuffers |
| `input` | Key controller with a queued input stream |
| `lumen-io` | ANSI terminal, pixel array, keyboard, real-time clock and buzzer |
| `ttl` | 7400-series logic gates |
| `ttl-combinational` | 7447 decoder, 7485 comparator, 74125 buffer and 74283 adder |
| `ttl-sequential` | 74165 shift register |

## Install in Slew

In **Project → Manage Libraries… → Repositories**, enter
`Zebraine/slew-plugins` and select **Fetch**. Choose **Download & Install**
for a module, then **Browse libraries → Add to Project** to use it.

With `slew-cli`, list the latest release or install a specific release into a
directory of your choice.

```sh
slew-cli library remote Zebraine/slew-plugins --json
slew-cli library pull Zebraine/slew-plugins@v1.0.0 --all --store ./libraries --json
```

Slew checks the size and SHA-256, rejects imports and validates the ABI and
plugin identity in Wasmtime. To install from a local copy, download the seven
`.wasm` files and `slew-plugins.json` into the same directory and use the
local command below.

## Build and verify

Use Python 3.10+ and rustup. The toolchain file selects Rust 1.101.0 and
`wasm32-unknown-unknown`. The workspace pins the Slew SDK, API and host
to [the same revision](https://github.com/Zebraine/Slew/commit/440745c1e4b12533ce0980cb540fa011e46419ca).

```sh
cargo fmt --all -- --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked
python3 scripts/build_release.py --out dist --check
slew-cli library pull "file://$PWD/dist/slew-plugins.json" --allow-local --all --store ./libraries --json
```

The script builds locked release binaries, reads their `Describe` manifests
through the pinned host and writes the seven modules and a schema 1 manifest
to `dist/`. With `--check`, each module also runs through its dedicated
`*-plugin-check` binary. The local pull requires a separate Slew CLI.

A matching `vX.Y.Z` tag triggers two builds in separate target directories.
The release workflow compares all eight assets byte for byte before publishing.
Relative asset URLs require the modules to be accessible beside the final
manifest URL after redirects.

For a Slew lockfile review, add `--tag v1.0.0 --emit-lock target/plugins.lock.json`
to the build command. The candidate lock pins the release URLs and belongs
in the Slew review, separate from the eight release assets.

## License

[MIT + No Capture License (MITNC-1.1)](LICENSE)
