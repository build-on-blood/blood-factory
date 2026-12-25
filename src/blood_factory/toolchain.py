"""Resolve and inspect the Blood compiler toolchain."""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess


DEFAULT_BLOOD_VERSION = "0.0.22"


class ToolchainError(RuntimeError):
    """Raised when the Blood toolchain cannot be found or queried."""


def resolve_blood_bin(expected_version: str = DEFAULT_BLOOD_VERSION) -> Path:
    """Resolve the Blood compiler binary without hardcoding user-specific paths."""
    env_bin = os.environ.get("BLOOD_BIN")
    if env_bin:
        candidate = Path(env_bin).expanduser()
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate
        raise ToolchainError(f"BLOOD_BIN is set to '{env_bin}', but it is not executable.")

    on_path = shutil.which("blood")
    if on_path:
        return Path(on_path)

    versioned = Path.home() / ".blood" / "toolchains" / f"v{expected_version}" / "blood"
    if versioned.is_file() and os.access(versioned, os.X_OK):
        return versioned

    default_bin = Path.home() / ".blood" / "bin" / "blood"
    if default_bin.is_file() and os.access(default_bin, os.X_OK):
        return default_bin

    raise ToolchainError(
        "Could not locate the Blood compiler. Set BLOOD_BIN, add 'blood' to PATH, "
        f"or install v{expected_version} via the Blood toolchain installer."
    )


def get_blood_version(blood_bin: Path) -> str:
    """Return the version string reported by the Blood compiler."""
    proc = subprocess.run(
        [str(blood_bin), "--version"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        raise ToolchainError(f"Failed to query Blood version from {blood_bin}: {detail}")
    return proc.stdout.strip().splitlines()[0] if proc.stdout.strip() else "unknown"
