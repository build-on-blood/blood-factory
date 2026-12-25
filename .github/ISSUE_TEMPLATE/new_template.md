---
name: New template proposal
about: Propose a reusable Blood template for blood-factory
title: "[template] "
labels: template
---

## Template Name

`templates/<kebab-name>/`

## Purpose

What problem does this template solve for Blood builders?

## Capability Profile

- `emit`: (`exe` / `cdylib` / `staticlib` / `ir`)
- `opt`: (`s` / `z` / `2` / `3`)
- `allowed_effects`: (e.g. `[]` or `[".Stdio"]`)
- Negative control planned in `tests/leak_control.blood`:

## Verification Plan

How will `tests/run_tests.py` test valid cases, edge cases, and malformed inputs?
