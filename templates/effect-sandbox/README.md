# effect-sandbox template

Zero-capability (`caps: []`) Blood 0.0.22 starter template using algebraic effect handlers (`service`, `layer`, and `provide { ... }`) to virtualize `Clock`, `Env`, and `Tools`.

The exact same `run_agent()` code runs deterministically under every handler:
- **Replay handler** (`Clock.Replay`, `Env.Replay`, `Tools.Replay`): deterministic digest `10087227591975904872`.
- **Fault-injection handlers**: `Tools.Deny` (status `1`), `Env.Malformed` (status `2`), `Clock.Jump` (status `3`) — all fail closed.

## Scaffold & verify

```sh
bin/blood-factory init effect-sandbox my-sandbox
bin/blood-factory verify my-sandbox
```
