# Contributing to Blood Factory

Thank you for helping build a clean, neutral, open-source ecosystem for Blood.

## Local Setup

1. Install Blood `0.0.22`, Clang 16+, and Python 3.10+ (see [TOOLCHAIN.md](TOOLCHAIN.md)).
2. Verify everything passes from a clean state:

```sh
make verify
# Or without make:
python3 -m unittest discover -s tests -v
for tpl in policy-cage binary-validator cdylib-worker sidecar-cli; do
  python3 bin/blood-factory verify "templates/$tpl"
done
```

## Adding a Template

New templates belong under `templates/<kebab-name>/` and must include:

- `factory.spec.json` — valid schema with pinned `blood_version`, minimal `allowed_effects`, explicit `forbidden_effects`, and `"reproducible": true`.
- `package.blood` — explicit `caps: [...]` ceiling and `test_caps: []` where practical.
- `src/` — clean Blood source with native `test "..."` blocks.
- `tests/leak_control.blood` — negative control attempting an unauthorized effect, proven compile-blocked by `blood-factory gate`.
- `tests/run_tests.py` — runtime test harness exercising the built artifact in `dist/`.

Templates must pass `python3 bin/blood-factory verify templates/<kebab-name>` and contain zero third-party secrets, personal paths, or external Python dependencies.

## Pull Request Checklist

- All checks pass via `make verify` (attach measured binary size, SHA256 reproducibility result, and leak-control exit code).
- Keep diffs focused and scoped to one template, bugfix, or doc improvement.
- Update `CHANGELOG.md` for user-visible CLI or template changes.
- Keep documentation vendor-neutral and free of personal handles or private environment details.

## Looking for a Starter Task?

Check [docs/GOOD-FIRST-ISSUES.md](docs/GOOD-FIRST-ISSUES.md) for six scoped, beginner-friendly issues.
