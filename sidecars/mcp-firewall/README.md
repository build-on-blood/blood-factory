# mcp-firewall

Capability-gated (`caps: [.Stdio]`) MCP JSON-RPC 2.0 tool-call firewall sidecar written in Blood 0.0.22.

Runs in front of an MCP server over newline-delimited stdin/stdout JSON-RPC 2.0 frames. It declares only `.Stdio`, so network, filesystem, and environment access are rejected at compile time with `service_wiring`.

## Five enforced guards

1. **JSON-RPC framing & depth guard** — rejects malformed JSON and deep nesting bombs.
2. **URL / SSRF allowlist** — HTTPS only, DNS host allowlist, blocks userinfo spoofing, IP literals, localhost, and metadata IPs.
3. **Lexical path guard** — rooted at `/srv/agent`; blocks `..`, NUL, backslash, and `%` encoding.
4. **Secret-egress scanner** — word-boundary `sk-` rule (so `task-list` passes), plus `ghp_`, `AKIA`, and private-key headers.
5. **Spend cap & attempt-window rate limit** — in-memory spend cap (`100`) and fixed attempt window (`8` `tools/call` per `16` attempts; counted in attempts because `caps: [.Stdio]` cannot read a clock).

## Protocol

Reads newline-delimited JSON-RPC 2.0 requests from `stdin` and writes newline-delimited responses to `stdout`:
- Allowed calls return `{"jsonrpc":"2.0","id":<id>,"result":{"allow":true,...}}`.
- Blocked calls return `{"jsonrpc":"2.0","id":<id>,"error":{"code":-32001,"message":"blocked","data":{"reason":"..."}}}`.
- Notifications without `id` emit no response frame.

## Build & verify

```sh
blood check
blood lint
blood test
blood build mcp_firewall --release --opt 3 -o mcp_firewall
python3 test_mcp_firewall.py mcp_firewall
```

## Limits

- Attempt-counted rate window (no wall clock under `caps: [.Stdio]`).
- Lexical path checks (no symlink resolution); URL checks perform no DNS lookup.
- MIT License.
