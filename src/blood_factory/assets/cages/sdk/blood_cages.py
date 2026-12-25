"""Zero-dependency Python (ctypes) host wrapper for the blood-cages shared libraries.

Loads the compiled caps: [] Blood cages (json-depth-guard, spend-cap-guard,
secret-token-scanner, rate-window-guard) and exposes their C ABI exports as
ordinary Python methods. Only the Python standard library is used.

Safety notes:
- Every call checks the Blood trap record afterwards. A refused call (for example a
  NULL slice pointer with a non-zero length) returns a zero sentinel, which would
  otherwise look like ALLOW, so the wrapper raises BloodTrapError instead.
- Integer arguments are range-checked in Python before they reach ctypes, because
  ctypes silently truncates out-of-range integers.
- The wrapper never passes a NULL pointer with a non-zero length itself; empty
  inputs are passed as an empty buffer.
"""
from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path
from typing import Iterable, Optional, Union

__all__ = [
    "BloodCages",
    "BloodTrapError",
    "CAGES",
    "U64_MAX",
    "default_dist_root",
]

U64_MAX = (1 << 64) - 1
U32_MAX = (1 << 32) - 1

# cage directory name -> (shared library file name, exported symbols)
CAGES = {
    "json-depth-guard": ("libjson_depth_guard.so", ("bob_json_max_depth", "bob_json_depth_check")),
    "spend-cap-guard": ("libspend_cap_guard.so", ("bob_spend_check", "bob_spend_batch_check", "bob_spend_remaining")),
    "secret-token-scanner": ("libsecret_token_scanner.so", ("bob_secret_hit_count", "bob_secret_first_class", "bob_secret_class_count")),
    "rate-window-guard": ("librate_window_guard.so", (
        "bob_fw_check", "bob_fw_remaining", "bob_fw_retry_after_ms",
        "bob_tb_check", "bob_tb_remaining", "bob_tb_retry_after_ms")),
    "tool-call-guard": ("libtool_call_guard.so", (
        "bob_tool_url_check", "bob_tool_path_check", "bob_tool_args_check", "bob_tool_call_check")),
    "prompt-guard": ("libprompt_guard.so", (
        "bob_prompt_scan", "bob_prompt_mask", "bob_prompt_score", "bob_prompt_status", "bob_prompt_is_safe")),
}

BytesLike = Union[bytes, bytearray, memoryview]


class BloodTrapError(RuntimeError):
    """Raised when a Blood cage refused a call (non-zero trap record)."""

    def __init__(self, cage: str, symbol: str, code: int, message: str) -> None:
        super().__init__(f"{cage}.{symbol} trapped: code={code} msg={message!r}")
        self.cage = cage
        self.symbol = symbol
        self.code = code
        self.message = message


def default_dist_root() -> Path:
    """Directory that contains <cage>/dist/<lib>.so.

    Resolution order: BLOOD_CAGES_DIR, then <repo>/cages relative to this file.
    """
    env = os.environ.get("BLOOD_CAGES_DIR")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2] / "cages"


def _u64(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if value < 0 or value > U64_MAX:
        raise ValueError(f"{name} must be in 0..2**64-1, got {value}")
    return value


def _u32(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if value < 0 or value > U32_MAX:
        raise ValueError(f"{name} must be in 0..2**32-1, got {value}")
    return value


def _bytes(name: str, data: BytesLike) -> bytes:
    if isinstance(data, str):
        raise TypeError(f"{name} must be bytes-like, not str; encode it first (for example data.encode('utf-8'))")
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError(f"{name} must be bytes-like, got {type(data).__name__}")
    return bytes(data)


class _LoadedCage:
    def __init__(self, cage: str, path: Path) -> None:
        self.cage = cage
        self.path = path
        self.lib = ctypes.CDLL(str(path))
        lib = self.lib
        lib.blood_thread_enter.restype = ctypes.c_int32
        lib.blood_thread_leave.restype = None
        lib.blood_last_trap_code.restype = ctypes.c_int32
        lib.blood_last_trap_msg.restype = ctypes.c_char_p
        if lib.blood_thread_enter() != 0:
            raise RuntimeError(f"{cage}: blood_thread_enter() failed")

    def check_trap(self, symbol: str) -> None:
        code = self.lib.blood_last_trap_code()
        if code != 0:
            raw = self.lib.blood_last_trap_msg() or b""
            raise BloodTrapError(self.cage, symbol, code, raw.decode("utf-8", "replace"))

    def close(self) -> None:
        if self.lib is not None:
            self.lib.blood_thread_leave()
            self.lib = None


class BloodCages:
    """Loads one or more blood-cages libraries and calls them safely.

    Example:

        from blood_cages import BloodCages
        with BloodCages() as cages:
            print(cages.spend_check(250, 500, 1000))   # 0 (ALLOW)
    """

    def __init__(self, dist_root: Optional[Union[str, os.PathLike]] = None,
                 libraries: Optional[dict] = None, cages: Optional[Iterable[str]] = None) -> None:
        """dist_root holds <cage>/dist/<lib>.so. libraries may map a cage name to an
        explicit shared-library path (used by the test suite to load freshly compiled
        builds). cages limits which cages are loaded."""
        root = Path(dist_root) if dist_root is not None else default_dist_root()
        wanted = list(cages) if cages is not None else list(CAGES)
        self._loaded: dict = {}
        for cage in wanted:
            if cage not in CAGES:
                raise KeyError(f"unknown cage {cage!r}; known: {', '.join(CAGES)}")
            libname = CAGES[cage][0]
            path = Path(libraries[cage]) if libraries and cage in libraries else root / cage / "dist" / libname
            if not path.is_file():
                raise FileNotFoundError(f"{cage}: shared library not found (looked for {libname} under {root / cage / 'dist'})")
            self._loaded[cage] = _LoadedCage(cage, path)
        self._bind()

    # ------------------------------------------------------------------ plumbing
    def _bind(self) -> None:
        u8p = ctypes.c_char_p
        u64p = ctypes.POINTER(ctypes.c_uint64)
        size = ctypes.c_size_t
        u64 = ctypes.c_uint64
        u32 = ctypes.c_uint32
        sigs = {
            "bob_json_max_depth": ([u8p, size], ctypes.c_int64),
            "bob_json_depth_check": ([u8p, size, u64], u32),
            "bob_spend_check": ([u64, u64, u64], u32),
            "bob_spend_batch_check": ([u64p, size, u64, u64], u32),
            "bob_spend_remaining": ([u64, u64], u64),
            "bob_secret_hit_count": ([u8p, size], u64),
            "bob_secret_first_class": ([u8p, size], u32),
            "bob_secret_class_count": ([u8p, size, u32], u64),
            "bob_tool_url_check": ([u8p, size], u32),
            "bob_tool_path_check": ([u8p, size], u32),
            "bob_tool_args_check": ([u8p, size, u64], u32),
            "bob_tool_call_check": ([u32, u8p, size, u64], u32),
            "bob_prompt_scan": ([u8p, size], u64),
            "bob_prompt_mask": ([u8p, size], u32),
            "bob_prompt_score": ([u8p, size], u32),
            "bob_prompt_status": ([u8p, size], u32),
            "bob_prompt_is_safe": ([u8p, size], u32),
        }
        fw = [u64] * 6
        tb = [u64] * 7
        sigs["bob_fw_check"] = (fw, u32)
        for n in ("bob_fw_remaining", "bob_fw_retry_after_ms"):
            sigs[n] = (fw, u64)
        sigs["bob_tb_check"] = (tb, u32)
        for n in ("bob_tb_remaining", "bob_tb_retry_after_ms"):
            sigs[n] = (tb, u64)
        for cage, loaded in self._loaded.items():
            for sym in CAGES[cage][1]:
                fn = getattr(loaded.lib, sym)
                fn.argtypes, fn.restype = sigs[sym]

    def _cage(self, cage: str) -> _LoadedCage:
        try:
            loaded = self._loaded[cage]
        except KeyError:
            raise RuntimeError(f"{cage} is not loaded (or already closed)") from None
        if loaded.lib is None:
            raise RuntimeError(f"{cage} is already closed")
        return loaded

    def _call(self, cage: str, symbol: str, *args):
        loaded = self._cage(cage)
        result = getattr(loaded.lib, symbol)(*args)
        loaded.check_trap(symbol)
        return result

    @staticmethod
    def _u8_buf(data: bytes):
        # An empty bytes object is passed as a non-NULL pointer with length 0,
        # which the cage accepts as a valid empty slice.
        return data

    def loaded_cages(self) -> list:
        return sorted(self._loaded)

    def library_path(self, cage: str) -> Path:
        return self._cage(cage).path

    def last_trap_code(self, cage: str) -> int:
        return int(self._cage(cage).lib.blood_last_trap_code())

    def close(self) -> None:
        for loaded in self._loaded.values():
            loaded.close()

    def __enter__(self) -> "BloodCages":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # ---------------------------------------------------------- json-depth-guard
    def json_max_depth(self, data: BytesLike) -> int:
        """Maximum nesting depth, or a negative code: -1 malformed, -2 deeper than 512, -3 larger than 1 MiB."""
        b = _bytes("data", data)
        return int(self._call("json-depth-guard", "bob_json_max_depth", self._u8_buf(b), len(b)))

    def json_depth_check(self, data: BytesLike, max_depth: int) -> int:
        """0 ALLOW, 1 TOO_DEEP, 2 MALFORMED, 3 TOO_LARGE, 4 BAD_LIMIT."""
        b = _bytes("data", data)
        return int(self._call("json-depth-guard", "bob_json_depth_check", self._u8_buf(b), len(b), _u64("max_depth", max_depth)))

    # ----------------------------------------------------------- spend-cap-guard
    def spend_check(self, amount: int, already_spent: int, cap: int) -> int:
        """0 ALLOW, 1 ZERO_AMOUNT, 2 OVER_CAP, 3 OVERFLOW, 4 ZERO_CAP."""
        return int(self._call("spend-cap-guard", "bob_spend_check",
                              _u64("amount", amount), _u64("already_spent", already_spent), _u64("cap", cap)))

    def spend_batch_check(self, amounts: Iterable[int], already_spent: int, cap: int) -> int:
        """Apply spends in order. Adds 5 TOO_MANY for batches longer than 65536."""
        items = [_u64(f"amounts[{i}]", v) for i, v in enumerate(amounts)]
        arr = (ctypes.c_uint64 * len(items))(*items) if items else (ctypes.c_uint64 * 1)()
        return int(self._call("spend-cap-guard", "bob_spend_batch_check", arr, len(items),
                              _u64("already_spent", already_spent), _u64("cap", cap)))

    def spend_remaining(self, already_spent: int, cap: int) -> int:
        return int(self._call("spend-cap-guard", "bob_spend_remaining",
                              _u64("already_spent", already_spent), _u64("cap", cap)))

    # ------------------------------------------------------- secret-token-scanner
    def secret_hit_count(self, data: BytesLike) -> int:
        """Number of known secret prefixes; 2**64-1 when the input exceeds 16 MiB."""
        b = _bytes("data", data)
        return int(self._call("secret-token-scanner", "bob_secret_hit_count", self._u8_buf(b), len(b)))

    def secret_first_class(self, data: BytesLike) -> int:
        """0 NONE, 1 GITHUB_GHP, 2 GITHUB_PAT, 3 SK, 4 AWS_AKIA, 5 PEM_BEGIN, 6 INPUT_TOO_LARGE."""
        b = _bytes("data", data)
        return int(self._call("secret-token-scanner", "bob_secret_first_class", self._u8_buf(b), len(b)))

    def secret_class_count(self, data: BytesLike, secret_class: int) -> int:
        b = _bytes("data", data)
        return int(self._call("secret-token-scanner", "bob_secret_class_count", self._u8_buf(b), len(b),
                              _u32("secret_class", secret_class)))

    # ---------------------------------------------------------- rate-window-guard
    def _fw(self, symbol: str, now_ms, window_start_ms, window_ms, used, limit, cost) -> int:
        vals = [_u64(n, v) for n, v in zip(
            ("now_ms", "window_start_ms", "window_ms", "used", "limit", "cost"),
            (now_ms, window_start_ms, window_ms, used, limit, cost))]
        return int(self._call("rate-window-guard", symbol, *vals))

    def fixed_window_check(self, now_ms: int, window_start_ms: int, window_ms: int, used: int, limit: int, cost: int) -> int:
        """0 ALLOW, 1 LIMIT, 2 BAD_CONFIG, 3 OVERFLOW, 4 CLOCK_REWIND."""
        return self._fw("bob_fw_check", now_ms, window_start_ms, window_ms, used, limit, cost)

    def fixed_window_remaining(self, now_ms: int, window_start_ms: int, window_ms: int, used: int, limit: int, cost: int) -> int:
        return self._fw("bob_fw_remaining", now_ms, window_start_ms, window_ms, used, limit, cost)

    def fixed_window_retry_after_ms(self, now_ms: int, window_start_ms: int, window_ms: int, used: int, limit: int, cost: int) -> int:
        return self._fw("bob_fw_retry_after_ms", now_ms, window_start_ms, window_ms, used, limit, cost)

    def _tb(self, symbol: str, now_ms, last_refill_ms, tokens, capacity, refill_tokens, refill_interval_ms, cost) -> int:
        vals = [_u64(n, v) for n, v in zip(
            ("now_ms", "last_refill_ms", "tokens", "capacity", "refill_tokens", "refill_interval_ms", "cost"),
            (now_ms, last_refill_ms, tokens, capacity, refill_tokens, refill_interval_ms, cost))]
        return int(self._call("rate-window-guard", symbol, *vals))

    def token_bucket_check(self, now_ms: int, last_refill_ms: int, tokens: int, capacity: int,
                           refill_tokens: int, refill_interval_ms: int, cost: int) -> int:
        """0 ALLOW, 1 LIMIT, 2 BAD_CONFIG, 4 CLOCK_REWIND."""
        return self._tb("bob_tb_check", now_ms, last_refill_ms, tokens, capacity, refill_tokens, refill_interval_ms, cost)

    def token_bucket_remaining(self, now_ms: int, last_refill_ms: int, tokens: int, capacity: int,
                               refill_tokens: int, refill_interval_ms: int, cost: int) -> int:
        return self._tb("bob_tb_remaining", now_ms, last_refill_ms, tokens, capacity, refill_tokens, refill_interval_ms, cost)

    def token_bucket_retry_after_ms(self, now_ms: int, last_refill_ms: int, tokens: int, capacity: int,
                                    refill_tokens: int, refill_interval_ms: int, cost: int) -> int:
        """0 when allowed, wait in ms, or 2**64-1 (NEVER) when waiting cannot help."""
        return self._tb("bob_tb_retry_after_ms", now_ms, last_refill_ms, tokens, capacity, refill_tokens, refill_interval_ms, cost)

    # ------------------------------------------------------ raw trap-firewall hook
    def raw_null_slice_call(self, cage: str) -> int:
        """Test hook: call a slice export with a NULL pointer and length 4.

        Returns the trap code recorded by the cage (expected non-zero). This is the
        only place the wrapper deliberately passes an invalid pointer.
        """
        loaded = self._cage(cage)
        if cage == "json-depth-guard":
            sym, args = "bob_json_max_depth", (None, 4)
        elif cage == "spend-cap-guard":
            sym, args = "bob_spend_batch_check", (None, 4, 0, 100)
        elif cage == "secret-token-scanner":
            sym, args = "bob_secret_hit_count", (None, 4)
        elif cage == "prompt-guard":
            sym, args = "bob_prompt_scan", (None, 4)
        else:
            raise ValueError(f"{cage} has no slice parameter")
        getattr(loaded.lib, sym)(*args)
        return int(loaded.lib.blood_last_trap_code())


    # ----------------------------------------------------------- tool-call-guard
    def tool_url_check(self, url: BytesLike) -> int:
        """0 ALLOW, otherwise a URL deny code."""
        b = _bytes("url", url)
        return int(self._call("tool-call-guard", "bob_tool_url_check", self._u8_buf(b), len(b)))

    def tool_path_check(self, path: BytesLike) -> int:
        """0 ALLOW, otherwise a path deny code. Lexical check under /srv/agent."""
        b = _bytes("path", path)
        return int(self._call("tool-call-guard", "bob_tool_path_check", self._u8_buf(b), len(b)))

    def tool_args_check(self, args: BytesLike, max_bytes: int) -> int:
        """0 ALLOW, otherwise an argument deny code. sk- requires a token boundary."""
        b = _bytes("args", args)
        return int(self._call("tool-call-guard", "bob_tool_args_check", self._u8_buf(b), len(b), _u64("max_bytes", max_bytes)))

    def tool_call_check(self, kind: int, data: BytesLike, max_bytes: int) -> int:
        """kind 0 URL, 1 path, 2 args. Unknown kind returns 255."""
        b = _bytes("data", data)
        return int(self._call("tool-call-guard", "bob_tool_call_check", _u32("kind", kind), self._u8_buf(b), len(b), _u64("max_bytes", max_bytes)))

    # -------------------------------------------------------------- prompt-guard
    def prompt_scan(self, data: BytesLike) -> int:
        """Packed result: mask | (score << 32) | (status << 48)."""
        b = _bytes("data", data)
        return int(self._call("prompt-guard", "bob_prompt_scan", self._u8_buf(b), len(b)))

    def prompt_mask(self, data: BytesLike) -> int:
        """Triggered flag bitmask."""
        b = _bytes("data", data)
        return int(self._call("prompt-guard", "bob_prompt_mask", self._u8_buf(b), len(b)))

    def prompt_score(self, data: BytesLike) -> int:
        """Risk score capped at 100."""
        b = _bytes("data", data)
        return int(self._call("prompt-guard", "bob_prompt_score", self._u8_buf(b), len(b)))

    def prompt_status(self, data: BytesLike) -> int:
        """0 ALLOW, 1 FLAG, 2 BLOCK."""
        b = _bytes("data", data)
        return int(self._call("prompt-guard", "bob_prompt_status", self._u8_buf(b), len(b)))

    def prompt_is_safe(self, data: BytesLike) -> bool:
        """True if status is ALLOW."""
        b = _bytes("data", data)
        return int(self._call("prompt-guard", "bob_prompt_is_safe", self._u8_buf(b), len(b))) == 1


if __name__ == "__main__":  # tiny smoke demo
    with BloodCages() as c:
        print("loaded:", ", ".join(c.loaded_cages()))
        print("spend_check(250, 500, 1000) =", c.spend_check(250, 500, 1000))
        print("json_max_depth('[[[[]]]]') =", c.json_max_depth(b"[[[[]]]]"))
        print("secret_hit_count('token=ghp_EXAMPLE') =", c.secret_hit_count(b"token=ghp_EXAMPLE"))
        print("fixed_window_check(1500, 1000, 1000, 9, 10, 1) =", c.fixed_window_check(1500, 1000, 1000, 9, 10, 1))
    sys.exit(0)

