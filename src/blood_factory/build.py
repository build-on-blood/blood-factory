"""Reproducible Blood build runner generating SHA256 manifest and build receipt."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from typing import Any

from . import MOTTO, __version__
from .spec import load_spec, parse_package_entry, parse_package_name
from .toolchain import get_blood_version, resolve_blood_bin


class BuildError(RuntimeError):
    """Raised when a build or reproducibility verification fails."""


@dataclass
class BuildReceipt:
    data: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return self.data


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _artifact_filename(pkg_name: str, emit: str) -> str:
    if emit == "cdylib":
        return f"lib{pkg_name}.so"
    if emit == "dylib":
        return f"lib{pkg_name}.dylib"
    if emit == "staticlib":
        return f"lib{pkg_name}.a"
    if emit == "ir":
        return f"{pkg_name}.ll"
    return pkg_name


def _single_build(
    blood_bin: Path,
    project_dir: Path,
    db_dir: Path,
    out_path: Path,
    emit: str,
    opt: str,
    header_path: Path | None,
    target_name: str | None = None,
) -> float:
    cmd = [
        str(blood_bin),
        "build",
    ]
    if target_name is not None:
        cmd.append(target_name)
    cmd.extend([
        "--db",
        str(db_dir),
        "-o",
        str(out_path),
    ])
    if opt != "0":
        cmd.append("--release")
    cmd.extend(["--opt", str(opt)])
    if emit != "exe":
        cmd.extend(["--emit", emit])
    if header_path is not None:
        cmd.extend(["--emit-header", str(header_path)])

    t0 = time.perf_counter()
    proc = subprocess.run(
        cmd,
        cwd=project_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        raise BuildError(f"blood build failed (exit {proc.returncode}):\n{detail}")
    if not out_path.is_file():
        raise BuildError(f"blood build exited 0 but expected artifact was missing: {out_path}")
    return round(elapsed_ms, 2)


def run_build(project_dir: Path) -> BuildReceipt:
    project_dir = project_dir.resolve()
    spec = load_spec(project_dir)
    pkg_blood = project_dir / "package.blood"
    pkg_name = parse_package_name(pkg_blood)
    pkg_entry = parse_package_entry(pkg_blood)
    emit = str(spec["emit"])
    # Blood 0.0.22 requires the package name positional arg for library builds without entry:
    target_name = pkg_name if (pkg_entry is None and emit in {"cdylib", "dylib", "staticlib"}) else None
    opt = str(spec["opt"])
    want_repro = bool(spec["reproducible"])

    blood_bin = resolve_blood_bin(str(spec["blood_version"]))
    blood_version = get_blood_version(blood_bin)
    artifact_name = _artifact_filename(pkg_name, emit)

    dist_dir = project_dir / "dist"
    if dist_dir.exists():
        shutil.rmtree(dist_dir)
    dist_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="blood-factory-build-") as tmp:
        tmp_path = Path(tmp)
        b1_dir = tmp_path / "run1"
        b2_dir = tmp_path / "run2"
        b1_dir.mkdir()
        b2_dir.mkdir()

        out1 = b1_dir / artifact_name
        hdr1 = b1_dir / f"lib{pkg_name}.h" if emit == "cdylib" else None
        build1_ms = _single_build(blood_bin, project_dir, b1_dir / "db", out1, emit, opt, hdr1, target_name)
        sha1 = _sha256_file(out1)
        size_bytes = out1.stat().st_size

        build2_ms: float | None = None
        sha2: str | None = None
        repro_ok = True

        if want_repro:
            out2 = b2_dir / artifact_name
            hdr2 = b2_dir / f"lib{pkg_name}.h" if emit == "cdylib" else None
            build2_ms = _single_build(blood_bin, project_dir, b2_dir / "db", out2, emit, opt, hdr2, target_name)
            sha2 = _sha256_file(out2)
            repro_ok = sha1 == sha2
            if not repro_ok:
                raise BuildError(
                    f"Reproducibility check FAILED for {artifact_name}: "
                    f"build1={sha1} != build2={sha2}"
                )

        dest_artifact = dist_dir / artifact_name
        shutil.copy2(out1, dest_artifact)
        manifest_entries = [(sha1, artifact_name)]

        header_name: str | None = None
        if hdr1 is not None and hdr1.is_file():
            header_name = hdr1.name
            dest_hdr = dist_dir / header_name
            shutil.copy2(hdr1, dest_hdr)
            manifest_entries.append((_sha256_file(dest_hdr), header_name))

    manifest_path = dist_dir / "MANIFEST.sha256"
    manifest_text = "".join(f"{digest}  {fname}\n" for digest, fname in manifest_entries)
    manifest_path.write_text(manifest_text, encoding="utf-8")

    receipt_data: dict[str, Any] = {
        "schema_version": 1,
        "tool": f"blood-factory {__version__}",
        "motto": MOTTO,
        "name": spec["name"],
        "template": spec["template"],
        "package_name": pkg_name,
        "blood_version": blood_version,
        "emit": emit,
        "opt": opt,
        "allowed_effects": spec["allowed_effects"],
        "forbidden_effects": spec["forbidden_effects"],
        "artifact": artifact_name,
        "header": header_name,
        "size_bytes": size_bytes,
        "sha256": sha1,
        "build2_sha256": sha2,
        "reproducible_required": want_repro,
        "reproducible_verified": repro_ok,
        "build_1_ms": build1_ms,
        "build_2_ms": build2_ms,
        "built_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    receipt_path = dist_dir / "build-receipt.json"
    receipt_path.write_text(json.dumps(receipt_data, indent=2) + "\n", encoding="utf-8")
    return BuildReceipt(data=receipt_data)
