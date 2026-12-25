---
name: blood-capability-gate
description: Design, enforce, and verify fail-closed Blood 0.0.22 capability ceilings (caps: [...], needs {...}, and compile-time negative-control leak tests). Use before claiming a Blood package, policy cage, or C-ABI worker is capability-safe or zero-IO.
---

# Blood Capability Gate

Use this workflow to prove that a Blood `0.0.22` package stays strictly inside its declared effect envelope — verified by the Blood compiler itself, not by text inspection alone.

## When to Use

- Writing or reviewing `package.blood` `caps: [...]` or `test_caps: [...]` declarations.
- Building a zero-capability (`caps: []`) library or `--emit cdylib` worker.
- Building a minimal-IO (`caps: [.Stdio]`) policy evaluator, validator, or sidecar CLI.
- Reviewing a pull request that touches effects, `needs { ... }`, `provide { ... }`, `std.Unsafe`, `std.os.Libc`, or `extern service`.

## Procedure

1. **Declare an explicit `caps: [...]` ceiling in `package.blood`.**
   - Valid capability atoms in Blood `0.0.22`: `.Fs`, `.Net`, `.Process`, `.Env`, `.Stdio`, `.Tty`, `.Clock`, `.Random`, `.Db`, `.Scheduler`.
   - Use `caps: []` for pure libraries / C-ABI shared libraries that perform zero host IO.
   - Use `test_caps: []` whenever tests can inject fakes via `provide`.
   - Treat an omitted `caps` field as a gate failure (fail-closed default).

2. **Keep core logic `needs`-free or behind custom services.**
   - Put evaluators, parsers, and validators in pure functions without `needs { ... }`.
   - For side effects that vary between production and tests, define a custom `service` and `layer`, then wire live layers in `main()` and fake layers in `test "..."` with `provide { ... }`.

3. **Write at least one compile-time negative control (`tests/leak_control*.blood`).**
   - The file must attempt an unauthorized effect (for example, declaring `needs { std.sys.Env, std.sys.Fs }` and calling `std.sys.Env.var("SECRET_KEY")`).
   - Compile it in an isolated temporary package carrying the project's exact `caps` ceiling (or a stricter `caps: []` manifest when proving pure zero-IO isolation).
   - Run `blood check --json` with `cwd` set inside that temp package directory.

4. **Confirm a real compiler rejection (not a setup mistake).**
   - Pass only when exit code is non-zero AND diagnostics contain a real capability/effect error such as `service_wiring`:
     `[check] rejected service_wiring: cannot provide `std.sys.Env`: package does not declare capability `.Env``
   - Fail the gate if the exit comes from `no_project` (wrong `cwd`, exit 2) or `syntax_error`.

5. **Run a static scan for escape hatches.**
   - Check `src/**/*.blood` (after stripping `//` comments) for `std.Unsafe`, `std.os.Libc`, `extern service`, and any forbidden `std.sys.*` module.

## Verified Blood `0.0.22` Gotchas

- **Always run `blood` inside the package directory.** Calling `blood check /path/to/pkg` from outside a workspace fails with exit code 2 (`no_project`).
- **`std.sys.Stdio` has no `println` method.** Use `let _ = try std.sys.Stdio.write_out("$msg\n")` or `std.sys.Stdio.eprintln(...)`.
- **No `/* */` block comments.** Use `//` or `///`; block comments trigger `syntax_error`.
- **Check `caps: []` explicitly.** Without `caps:`, Blood allows whatever `needs` declares; setting `caps: []` turns `service_wiring` into a hard compile-time ceiling even when `main()` explicitly requests `needs { std.sys.Env }`.
- **State honest boundaries.** Blood's capability gate constrains safe Blood code; it does not replace OS-level sandboxing (seccomp/containers) for untrusted host code or arbitrary C FFI.
