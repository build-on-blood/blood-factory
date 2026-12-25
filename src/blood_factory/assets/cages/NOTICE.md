# Bundled Blood Cages Assets

The prebuilt WebAssembly modules in `wasm/` and host wrappers in `sdk/` are copied from:

- Repository: https://github.com/build-on-blood/blood-cages
- Source commit: `ac37f10` (branch `bob/blood-cages-v0.5`)
- Compiler: Blood `0.0.22` (`#22a8a91f`, store vintage `#97d9c993`)
- Target: `wasm32-unknown-unknown --release --opt s --emit cdylib`
- License: MIT (see repository `LICENSE`)

All six `.wasm` modules have 0 imports and matching dual-build SHA256 digests recorded in `wasm/MANIFEST.sha256` and `wasm/wasm-build-receipt.json`.

The skill files in `skills/` are copied verbatim from `build-on-blood/blood-skills` (`bob/blood-skills-v0.3`, MIT License).
