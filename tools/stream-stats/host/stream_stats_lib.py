#!/usr/bin/env python3
"""stream-stats C ABI library from Python.

Loads libstream_stats.so (build: cd ../lib && blood build stream_stats --release --opt 3 --emit cdylib -o libstream_stats.so)
and calls the same fold/mix functions the Blood tools use, in-process.

  stream_stats_lib.py fold <n...>     fold a stream of u64 values from the FNV basis
  stream_stats_lib.py mix <n>         mix one value
"""
import ctypes
import sys
from pathlib import Path

SO = Path(__file__).resolve().parent.parent / "lib" / "libstream_stats.so"
BASIS = 14695981039346656037


def load():
    lib = ctypes.CDLL(str(SO))
    lib.stream_stats_fold.restype = ctypes.c_uint64
    lib.stream_stats_fold.argtypes = [ctypes.c_uint64, ctypes.c_uint64]
    lib.stream_stats_mix.restype = ctypes.c_uint64
    lib.stream_stats_mix.argtypes = [ctypes.c_uint64]
    return lib


if __name__ == "__main__":
    lib = load()
    mask = (1 << 64) - 1
    if len(sys.argv) >= 3 and sys.argv[1] == "fold":
        acc = BASIS
        for tok in sys.argv[2:]:
            acc = lib.stream_stats_fold(acc, int(tok) & mask)
        print(acc)
    elif len(sys.argv) == 3 and sys.argv[1] == "mix":
        print(lib.stream_stats_mix(int(sys.argv[2]) & mask))
    else:
        print(__doc__)
        sys.exit(64)
