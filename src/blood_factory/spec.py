"""Load and validate factory.spec.json and package.blood capability declarations."""
from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any


REQUIRED_SPEC_KEYS = (
    "name",
    "template",
    "blood_version",
    "allowed_effects",
    "forbidden_effects",
    "emit",
    "opt",
    "reproducible",
)

VALID_EMITS = {"exe", "cdylib", "dylib", "staticlib", "ir"}
VALID_OPTS = {"0", "1", "2", "3", "s", "z"}

# Map Blood capability atoms in package.blood to std.sys / std.os namespaces.
CAP_TO_MODULE = {
    ".Fs": "std.sys.Fs",
    ".Net": "std.sys.Net",
    ".Process": "std.sys.Process",
    ".Env": "std.sys.Env",
    ".Stdio": "std.sys.Stdio",
    ".Tty": "std.sys.Tty",
    ".Clock": "std.sys.Clock",
    ".Random": "std.sys.Random",
    ".Db": "std.sys.Db",
    ".Scheduler": "std.sys.Scheduler",
}

FORBIDDEN_PATTERNS = {
    "std.Unsafe": re.compile(r"\bstd\.Unsafe\b"),
    "std.os.Libc": re.compile(r"\bstd\.os\.Libc\b"),
    "extern service": re.compile(r"\bextern\s+service\b"),
}


class SpecError(ValueError):
    """Raised when a factory spec or package manifest is invalid."""


def load_spec(project_dir: Path) -> dict[str, Any]:
    spec_path = project_dir / "factory.spec.json"
    if not spec_path.is_file():
        raise SpecError(f"Missing factory.spec.json in {project_dir}")
    data = json.loads(spec_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SpecError("factory.spec.json must be a JSON object")
    missing = [k for k in REQUIRED_SPEC_KEYS if k not in data]
    if missing:
        raise SpecError(f"factory.spec.json missing required keys: {', '.join(missing)}")
    if data["emit"] not in VALID_EMITS:
        raise SpecError(f"Invalid emit target '{data['emit']}'; expected one of {sorted(VALID_EMITS)}")
    if str(data["opt"]) not in VALID_OPTS:
        raise SpecError(f"Invalid opt level '{data['opt']}'; expected one of {sorted(VALID_OPTS)}")
    if not isinstance(data["allowed_effects"], list) or not isinstance(data["forbidden_effects"], list):
        raise SpecError("allowed_effects and forbidden_effects must be JSON arrays")
    if not isinstance(data["reproducible"], bool):
        raise SpecError("reproducible must be a boolean")
    return data


def parse_package_caps(package_blood_path: Path) -> list[str] | None:
    """Parse top-level caps: [...] from package.blood. Returns None if omitted."""
    if not package_blood_path.is_file():
        return None
    text = package_blood_path.read_text(encoding="utf-8")
    # Strip // comments before matching top-level caps.
    cleaned = "\n".join(line.split("//", 1)[0] for line in text.splitlines())
    match = re.search(r"\bcaps\s*:\s*\[([^\]]*)\]", cleaned)
    if not match:
        return None
    inner = match.group(1).strip()
    if not inner:
        return []
    return [tok.strip() for tok in inner.split(",") if tok.strip()]


def parse_package_name(package_blood_path: Path) -> str:
    text = package_blood_path.read_text(encoding="utf-8")
    match = re.search(r'\bname\s*:\s*"([^"]+)"', text)
    if not match:
        raise SpecError(f"Could not find package name in {package_blood_path}")
    return match.group(1)


def parse_package_entry(package_blood_path: Path) -> str | None:
    text = package_blood_path.read_text(encoding="utf-8")
    match = re.search(r'\bentry\s*:\s*"([^"]+)"', text)
    return match.group(1) if match else None


def sanitize_blood_name(name: str) -> str:
    """Convert a project name into a valid Blood package/namespace identifier."""
    out = re.sub(r"[^a-zA-Z0-9_]+", "_", name.strip()).strip("_").lower()
    if not out or out[0].isdigit():
        out = f"pkg_{out}" if out else "blood_pkg"
    return out
