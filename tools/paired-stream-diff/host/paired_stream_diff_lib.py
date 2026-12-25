#!/usr/bin/env python3
"""paired-stream-diff C ABI library from Python.

Loads libpaired_stream_diff.so (build: cd ../lib && blood build paired_stream_diff --release --opt 3 --emit cdylib -o libpaired_stream_diff.so).

  paired_stream_diff_lib.py score <a> <b>   difference score of one pair (0 when a == b)
  paired_stream_diff_lib.py gap <a> <b>     absolute difference |a - b|
"""
import ctypes
import sys
from pathlib import Path

SO = Path(__file__).resolve().parent.parent / "lib" / "libpaired_stream_diff.so"


def load():
    lib = ctypes.CDLL(str(SO))
    lib.paired_diff_score.restype = ctypes.c_uint64
    lib.paired_diff_score.argtypes = [ctypes.c_int64, ctypes.c_int64]
    lib.paired_abs_gap.restype = ctypes.c_uint64
    lib.paired_abs_gap.argtypes = [ctypes.c_int64, ctypes.c_int64]
    return lib


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] in ("score", "gap"):
        lib = load()
        a, b = int(sys.argv[2]), int(sys.argv[3])
        print(lib.paired_diff_score(a, b) if sys.argv[1] == "score" else lib.paired_abs_gap(a, b))
    else:
        print(__doc__)
        sys.exit(64)
