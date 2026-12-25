// Zero-dependency Node.js (ESM) host wrapper for the blood-cages WebAssembly builds.
//
// Loads the caps: [] Blood cages compiled for wasm32-unknown-unknown with
// --emit cdylib and calls their exports through the built-in WebAssembly API.
// No npm packages are required (Node.js 22+).
//
// Wasm ABI notes (measured with Blood 0.0.22):
// - Modules have 0 imports and are instantiated with an empty import object.
// - __wasm_call_ctors() runs module constructors once after instantiation.
// - u64 arguments and u64/i64 results cross the boundary as BigInt.
// - Pointers and slice lengths are i32 (plain numbers).
// - Slice arguments live in the module's linear memory: blood_alloc(size, align)
//   returns a pointer, blood_free(ptr, size, align) releases it.
// - A refused call (for example a NULL slice pointer with non-zero length) throws
//   a WebAssembly RuntimeError ("unreachable") and records trap code 9 at
//   __blood_last_trap_ptr(). The wrapper converts that into BloodTrapError. The
//   wasm trap record is sticky (later valid calls do not clear it), so traps are
//   detected from the thrown RuntimeError, not from the record.

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const U64_MAX = (1n << 64n) - 1n;
const U32_MAX = (1n << 32n) - 1n;

export const CAGES = Object.freeze({
  "json-depth-guard": "json_depth_guard.wasm",
  "spend-cap-guard": "spend_cap_guard.wasm",
  "secret-token-scanner": "secret_token_scanner.wasm",
  "rate-window-guard": "rate_window_guard.wasm",
  "tool-call-guard": "tool_call_guard.wasm",
  "prompt-guard": "prompt_guard.wasm",
});

export class BloodTrapError extends Error {
  constructor(cage, symbol, code) {
    super(cage + "." + symbol + " trapped: code=" + code);
    this.name = "BloodTrapError";
    this.cage = cage;
    this.symbol = symbol;
    this.code = code;
  }
}

export function defaultWasmDir() {
  if (process.env.BLOOD_CAGES_WASM_DIR) return process.env.BLOOD_CAGES_WASM_DIR;
  return path.join(path.dirname(fileURLToPath(import.meta.url)), "wasm");
}

function u64(name, value) {
  let v;
  if (typeof value === "bigint") v = value;
  else if (typeof value === "number" && Number.isSafeInteger(value)) v = BigInt(value);
  else throw new TypeError(name + " must be a BigInt or a safe integer number");
  if (v < 0n || v > U64_MAX) throw new RangeError(name + " must be in 0..2**64-1, got " + v);
  return v;
}

function u32(name, value) {
  const v = u64(name, value);
  if (v > U32_MAX) throw new RangeError(name + " must be in 0..2**32-1, got " + v);
  return Number(v);
}

function bytes(name, data) {
  if (typeof data === "string") return new TextEncoder().encode(data);
  if (data instanceof Uint8Array) return data;
  if (data instanceof ArrayBuffer) return new ArrayBufferView_(data);
  if (ArrayBuffer.isView(data)) return new Uint8Array(data.buffer, data.byteOffset, data.byteLength);
  throw new TypeError(name + " must be a string, Uint8Array, ArrayBuffer, or typed-array view");
}

function ArrayBufferView_(data) {
  return new Uint8Array(data);
}

class WasmCage {
  constructor(cage, module, instance, imports) {
    this.cage = cage;
    this.module = module;
    this.ex = instance.exports;
    this.imports = imports;
    if (typeof this.ex.__wasm_call_ctors === "function") this.ex.__wasm_call_ctors();
  }

  trapCode() {
    const ptr = this.ex.__blood_last_trap_ptr();
    return new DataView(this.ex.memory.buffer).getInt32(ptr, true);
  }

  call(symbol, ...args) {
    try {
      return this.ex[symbol](...args);
    } catch (err) {
      if (err instanceof WebAssembly.RuntimeError) {
        throw new BloodTrapError(this.cage, symbol, this.trapCode());
      }
      throw err;
    }
  }

  // Copies bytes into linear memory, runs fn(ptr, len), then frees the buffer.
  withBytes(data, fn) {
    const len = data.length;
    const size = len === 0 ? 1 : len;
    const ptr = this.ex.blood_alloc(size, 1);
    try {
      if (len > 0) new Uint8Array(this.ex.memory.buffer, ptr, len).set(data);
      return fn(ptr, len);
    } finally {
      this.ex.blood_free(ptr, size, 1);
    }
  }

  withU64Array(items, fn) {
    const len = items.length;
    const size = Math.max(len, 1) * 8;
    const ptr = this.ex.blood_alloc(size, 8);
    try {
      if (len > 0) new BigUint64Array(this.ex.memory.buffer, ptr, len).set(items);
      return fn(ptr, len);
    } finally {
      this.ex.blood_free(ptr, size, 8);
    }
  }
}

export class BloodCages {
  constructor(loaded) {
    this._cages = loaded;
  }

  /**
   * Load cages from WebAssembly files.
   * options.wasmDir: directory with <pkg>.wasm (default: ./wasm next to this file, or BLOOD_CAGES_WASM_DIR)
   * options.modules: map of cage name -> explicit .wasm path
   * options.cages: subset of cage names to load
   */
  static async load(options = {}) {
    const dir = options.wasmDir ?? defaultWasmDir();
    const wanted = options.cages ?? Object.keys(CAGES);
    const loaded = {};
    for (const cage of wanted) {
      if (!(cage in CAGES)) throw new Error("unknown cage " + cage + "; known: " + Object.keys(CAGES).join(", "));
      const file = options.modules?.[cage] ?? path.join(dir, CAGES[cage]);
      const module = await WebAssembly.compile(fs.readFileSync(file));
      const imports = WebAssembly.Module.imports(module);
      if (imports.length !== 0) {
        throw new Error(cage + ": expected 0 Wasm imports, found " + imports.length);
      }
      const instance = await WebAssembly.instantiate(module, {});
      loaded[cage] = new WasmCage(cage, module, instance, imports.length);
    }
    return new BloodCages(loaded);
  }

  loadedCages() {
    return Object.keys(this._cages).sort();
  }

  importCount(cage) {
    return this._get(cage).imports;
  }

  trapCode(cage) {
    return this._get(cage).trapCode();
  }

  _get(cage) {
    const c = this._cages[cage];
    if (!c) throw new Error(cage + " is not loaded");
    return c;
  }

  // ------------------------------------------------------------ json-depth-guard
  /** Maximum nesting depth, or negative: -1 malformed, -2 deeper than 512, -3 larger than 1 MiB. */
  jsonMaxDepth(data) {
    const c = this._get("json-depth-guard");
    const b = bytes("data", data);
    return c.withBytes(b, (ptr, len) => BigInt.asIntN(64, c.call("bob_json_max_depth", ptr, len)));
  }

  /** 0 ALLOW, 1 TOO_DEEP, 2 MALFORMED, 3 TOO_LARGE, 4 BAD_LIMIT. */
  jsonDepthCheck(data, maxDepth) {
    const c = this._get("json-depth-guard");
    const b = bytes("data", data);
    const limit = u64("maxDepth", maxDepth);
    return c.withBytes(b, (ptr, len) => c.call("bob_json_depth_check", ptr, len, limit));
  }

  // ------------------------------------------------------------- spend-cap-guard
  /** 0 ALLOW, 1 ZERO_AMOUNT, 2 OVER_CAP, 3 OVERFLOW, 4 ZERO_CAP. */
  spendCheck(amount, alreadySpent, cap) {
    const c = this._get("spend-cap-guard");
    return c.call("bob_spend_check", u64("amount", amount), u64("alreadySpent", alreadySpent), u64("cap", cap));
  }

  /** Applies spends in order. Adds 5 TOO_MANY for batches longer than 65536. */
  spendBatchCheck(amounts, alreadySpent, cap) {
    const c = this._get("spend-cap-guard");
    const items = Array.from(amounts, (v, i) => u64("amounts[" + i + "]", v));
    const spent = u64("alreadySpent", alreadySpent);
    const limit = u64("cap", cap);
    return c.withU64Array(items, (ptr, len) => c.call("bob_spend_batch_check", ptr, len, spent, limit));
  }

  spendRemaining(alreadySpent, cap) {
    const c = this._get("spend-cap-guard");
    return BigInt.asUintN(64, c.call("bob_spend_remaining", u64("alreadySpent", alreadySpent), u64("cap", cap)));
  }

  // --------------------------------------------------------- secret-token-scanner
  /** Number of known secret prefixes; 2**64-1 when the input exceeds 16 MiB. */
  secretHitCount(data) {
    const c = this._get("secret-token-scanner");
    const b = bytes("data", data);
    return c.withBytes(b, (ptr, len) => BigInt.asUintN(64, c.call("bob_secret_hit_count", ptr, len)));
  }

  /** 0 NONE, 1 GITHUB_GHP, 2 GITHUB_PAT, 3 SK, 4 AWS_AKIA, 5 PEM_BEGIN, 6 INPUT_TOO_LARGE. */
  secretFirstClass(data) {
    const c = this._get("secret-token-scanner");
    const b = bytes("data", data);
    return c.withBytes(b, (ptr, len) => c.call("bob_secret_first_class", ptr, len));
  }

  secretClassCount(data, secretClass) {
    const c = this._get("secret-token-scanner");
    const b = bytes("data", data);
    const cls = u32("secretClass", secretClass);
    return c.withBytes(b, (ptr, len) => BigInt.asUintN(64, c.call("bob_secret_class_count", ptr, len, cls)));
  }

  // ------------------------------------------------------------ rate-window-guard
  _fw(symbol, nowMs, windowStartMs, windowMs, used, limit, cost) {
    const c = this._get("rate-window-guard");
    return c.call(symbol, u64("nowMs", nowMs), u64("windowStartMs", windowStartMs), u64("windowMs", windowMs),
      u64("used", used), u64("limit", limit), u64("cost", cost));
  }

  /** 0 ALLOW, 1 LIMIT, 2 BAD_CONFIG, 3 OVERFLOW, 4 CLOCK_REWIND. */
  fixedWindowCheck(...a) { return this._fw("bob_fw_check", ...a); }
  fixedWindowRemaining(...a) { return BigInt.asUintN(64, this._fw("bob_fw_remaining", ...a)); }
  fixedWindowRetryAfterMs(...a) { return BigInt.asUintN(64, this._fw("bob_fw_retry_after_ms", ...a)); }

  _tb(symbol, nowMs, lastRefillMs, tokens, capacity, refillTokens, refillIntervalMs, cost) {
    const c = this._get("rate-window-guard");
    return c.call(symbol, u64("nowMs", nowMs), u64("lastRefillMs", lastRefillMs), u64("tokens", tokens),
      u64("capacity", capacity), u64("refillTokens", refillTokens), u64("refillIntervalMs", refillIntervalMs),
      u64("cost", cost));
  }

  /** 0 ALLOW, 1 LIMIT, 2 BAD_CONFIG, 4 CLOCK_REWIND. */
  tokenBucketCheck(...a) { return this._tb("bob_tb_check", ...a); }
  tokenBucketRemaining(...a) { return BigInt.asUintN(64, this._tb("bob_tb_remaining", ...a)); }
  /** 0 when allowed, wait in ms, or 2**64-1 (NEVER) when waiting cannot help. */
  tokenBucketRetryAfterMs(...a) { return BigInt.asUintN(64, this._tb("bob_tb_retry_after_ms", ...a)); }

  // -------------------------------------------------------- raw trap-firewall hook

  // -------------------------------------------------------------- tool-call-guard
  toolUrlCheck(data) {
    const c = this._get("tool-call-guard");
    const b = bytes("url", data);
    return c.withBytes(b, (ptr, len) => c.call("bob_tool_url_check", ptr, len));
  }

  toolPathCheck(data) {
    const c = this._get("tool-call-guard");
    const b = bytes("path", data);
    return c.withBytes(b, (ptr, len) => c.call("bob_tool_path_check", ptr, len));
  }

  toolArgsCheck(data, maxBytes) {
    const c = this._get("tool-call-guard");
    const b = bytes("args", data);
    const limit = u64("maxBytes", maxBytes);
    return c.withBytes(b, (ptr, len) => c.call("bob_tool_args_check", ptr, len, limit));
  }

  toolCallCheck(kind, data, maxBytes) {
    const c = this._get("tool-call-guard");
    const b = bytes("data", data);
    const k = u32("kind", kind);
    const limit = u64("maxBytes", maxBytes);
    return c.withBytes(b, (ptr, len) => c.call("bob_tool_call_check", k, ptr, len, limit));
  }

  promptScan(data) {
    const c = this._get("prompt-guard");
    const b = bytes("data", data);
    return c.withBytes(b, (ptr, len) => c.call("bob_prompt_scan", ptr, len));
  }

  promptMask(data) {
    const c = this._get("prompt-guard");
    const b = bytes("data", data);
    return c.withBytes(b, (ptr, len) => c.call("bob_prompt_mask", ptr, len));
  }

  promptScore(data) {
    const c = this._get("prompt-guard");
    const b = bytes("data", data);
    return c.withBytes(b, (ptr, len) => c.call("bob_prompt_score", ptr, len));
  }

  promptStatus(data) {
    const c = this._get("prompt-guard");
    const b = bytes("data", data);
    return c.withBytes(b, (ptr, len) => c.call("bob_prompt_status", ptr, len));
  }

  promptIsSafe(data) {
    const c = this._get("prompt-guard");
    const b = bytes("data", data);
    return c.withBytes(b, (ptr, len) => c.call("bob_prompt_is_safe", ptr, len)) === 1;
  }

  /** Test hook: call a slice export with pointer 0 and length 4. Throws BloodTrapError. */
  rawNullSliceCall(cage) {
    const c = this._get(cage);
    if (cage === "json-depth-guard") return c.call("bob_json_max_depth", 0, 4);
    if (cage === "spend-cap-guard") return c.call("bob_spend_batch_check", 0, 4, 0n, 100n);
    if (cage === "secret-token-scanner") return c.call("bob_secret_hit_count", 0, 4);
    if (cage === "prompt-guard") return c.call("bob_prompt_scan", 0, 4);
    throw new Error(cage + " has no slice parameter");
  }
}
