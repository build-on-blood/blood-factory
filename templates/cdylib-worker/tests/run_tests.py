"""ctypes integration and trap-firewall tests for cdylib-worker."""
import ctypes
import json
import math
from pathlib import Path


MASK64 = (1 << 64) - 1


def py_fnv1a(b: bytes) -> int:
    h = 14695981039346656037
    for c in b:
        h = ((h ^ c) * 1099511628211) & MASK64
    return h


def py_risk_score(b: bytes) -> int:
    score = 0
    n = len(b)
    for i, c in enumerate(b):
        if c == 0:
            score += 100
        elif c in (59, 124, 96, 36):
            score += 10
        elif c == 46 and i + 1 < n and b[i + 1] == 46:
            score += 25
    return score


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    receipt = json.loads((root / "dist" / "build-receipt.json").read_text(encoding="utf-8"))
    so_path = root / "dist" / receipt["artifact"]

    lib = ctypes.CDLL(str(so_path))
    lib.blood_thread_enter.argtypes = []
    lib.blood_thread_enter.restype = ctypes.c_int32
    lib.blood_thread_leave.argtypes = []
    lib.blood_thread_leave.restype = None
    lib.blood_last_trap_code.argtypes = []
    lib.blood_last_trap_code.restype = ctypes.c_int32
    lib.blood_last_trap_msg.argtypes = []
    lib.blood_last_trap_msg.restype = ctypes.c_char_p

    lib.bf_fnv1a_hash.argtypes = [ctypes.c_char_p, ctypes.c_size_t]
    lib.bf_fnv1a_hash.restype = ctypes.c_uint64
    lib.bf_risk_score.argtypes = [ctypes.c_char_p, ctypes.c_size_t]
    lib.bf_risk_score.restype = ctypes.c_uint64
    lib.bf_dot_f32.argtypes = [
        ctypes.POINTER(ctypes.c_float), ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_float), ctypes.c_size_t,
    ]
    lib.bf_dot_f32.restype = ctypes.c_float
    lib.bf_safe_div.argtypes = [ctypes.c_int64, ctypes.c_int64]
    lib.bf_safe_div.restype = ctypes.c_int64

    assert lib.blood_thread_enter() == 0
    try:
        samples = [b"", b"hello", b"../../etc/passwd", b"ls; echo $(id) | cat", b"a\x00b"]
        for s in samples:
            assert lib.bf_fnv1a_hash(s, len(s)) == py_fnv1a(s), f"fnv1a mismatch for {s!r}"
            assert lib.bf_risk_score(s, len(s)) == py_risk_score(s), f"risk mismatch for {s!r}"

        vec_a = (ctypes.c_float * 4)(1.5, -2.0, 3.0, 4.25)
        vec_b = (ctypes.c_float * 4)(2.0, 5.0, -1.0, 4.0)
        got_dot = lib.bf_dot_f32(vec_a, 4, vec_b, 4)
        exp_dot = 1.5 * 2.0 + (-2.0) * 5.0 + 3.0 * (-1.0) + 4.25 * 4.0
        assert math.isclose(got_dot, exp_dot, rel_tol=1e-6), f"dot mismatch: {got_dot} != {exp_dot}"

        # Boundary: valid division
        assert lib.bf_safe_div(42, 6) == 7

        # Trap firewall 1: div by zero
        assert lib.bf_safe_div(10, 0) == 0
        div_trap = lib.blood_last_trap_code()
        assert div_trap != 0, "expected non-zero trap code on div-by-zero"

        # Trap firewall 2: NULL pointer with non-zero length
        assert lib.bf_fnv1a_hash(None, 8) == 0
        null_trap = lib.blood_last_trap_code()
        assert null_trap != 0, "expected non-zero trap code on NULL slice"

        # Recovery: healthy call succeeds cleanly after traps
        assert lib.bf_fnv1a_hash(b"recovery", 8) == py_fnv1a(b"recovery")
        assert lib.blood_last_trap_code() == 0, "trap code did not clear after valid call"

        print(f"cdylib-worker: {len(samples)*2 + 5} assertions passed (div_trap={div_trap}, null_trap={null_trap}, recovery=OK)")
    finally:
        lib.blood_thread_leave()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
