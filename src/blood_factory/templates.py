"""Template discovery and project scaffolding."""
from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
from typing import Any

from .spec import load_spec, parse_package_name, sanitize_blood_name


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


def templates_dir() -> Path:
    return repo_root() / "templates"


def list_templates() -> list[dict[str, Any]]:
    tdir = templates_dir()
    items: list[dict[str, Any]] = []
    if not tdir.is_dir():
        return items
    for child in sorted(tdir.iterdir()):
        if not child.is_dir() or not (child / "factory.spec.json").is_file():
            continue
        spec = load_spec(child)
        items.append({
            "template": child.name,
            "description": spec.get("description", ""),
            "emit": spec["emit"],
            "opt": spec["opt"],
            "allowed_effects": spec["allowed_effects"],
            "reproducible": spec["reproducible"],
        })
    return items


def init_project(template: str, name: str, out_dir: Path | None = None) -> Path:
    src = templates_dir() / template
    if not src.is_dir() or not (src / "factory.spec.json").is_file():
        available = [t["template"] for t in list_templates()]
        raise ValueError(f"Unknown template '{template}'. Available: {', '.join(available)}")

    dest = (out_dir or Path(name)).resolve()
    if dest.exists() and any(dest.iterdir()):
        raise ValueError(f"Destination directory is not empty: {dest}")

    def _ignore(_dir: str, names: list[str]) -> set[str]:
        return {n for n in names if n in {".blood", "dist", "__pycache__"}}

    shutil.copytree(src, dest, dirs_exist_ok=True, ignore=_ignore)

    old_pkg_name = parse_package_name(dest / "package.blood")
    new_pkg_name = sanitize_blood_name(name)

    # Update factory.spec.json
    spec_path = dest / "factory.spec.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    spec["name"] = name
    spec["template"] = template
    spec_path.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")

    # Update package.blood name and entry namespace.
    pkg_path = dest / "package.blood"
    pkg_text = pkg_path.read_text(encoding="utf-8")
    pkg_text = re.sub(
        rf'(\bname\s*:\s*"){re.escape(old_pkg_name)}(")',
        rf"\g<1>{new_pkg_name}\g<2>",
        pkg_text,
    )
    pkg_text = re.sub(
        rf'(\bentry\s*:\s*"){re.escape(old_pkg_name)}\.',
        rf"\g<1>{new_pkg_name}.",
        pkg_text,
    )
    pkg_path.write_text(pkg_text, encoding="utf-8")

    # Update namespace declaration in src/*.blood.
    for blood_file in sorted((dest / "src").rglob("*.blood")):
        text = blood_file.read_text(encoding="utf-8")
        text = re.sub(
            rf"^(\s*namespace\s+){re.escape(old_pkg_name)}\b",
            rf"\g<1>{new_pkg_name}",
            text,
            flags=re.MULTILINE,
        )
        blood_file.write_text(text, encoding="utf-8")

    return dest
