from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Iterable


def is_windows() -> bool:
    return platform.system().lower() == "windows"


def home_path(*parts: str) -> Path:
    return Path.home().joinpath(*parts)


def resolve_windows_command(name: str) -> str | None:
    """Prefer .cmd/.exe over .ps1 so PowerShell execution policy does not block us."""
    found = shutil.which(name)
    if found and not found.lower().endswith(".ps1"):
        return found

    if is_windows():
        try:
            result = subprocess.run(
                ["where.exe", name],
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        except OSError:
            return found
        for line in result.stdout.splitlines():
            path = line.strip()
            if path.lower().endswith((".cmd", ".exe", ".bat")):
                return path
        for line in result.stdout.splitlines():
            path = line.strip()
            if path:
                return path
    return found


def run_command(args: list[str], dry_run: bool = False, cwd: Path | None = None) -> int:
    printable = " ".join(quote_arg(arg) for arg in args)
    prefix = f"(cwd: {cwd}) " if cwd else ""
    if dry_run:
        print(f"[dry-run] {prefix}{printable}", flush=True)
        return 0
    print(f"$ {prefix}{printable}", flush=True)
    completed = subprocess.run(
        args,
        check=False,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if completed.stdout:
        print(completed.stdout.rstrip(), flush=True)
    if completed.stderr:
        print(completed.stderr.rstrip(), flush=True)
    return completed.returncode


def quote_arg(value: str) -> str:
    if not value:
        return '""'
    if any(ch.isspace() for ch in value) or any(ch in value for ch in ['"', "'", "&", "|", ">", "<"]):
        return json.dumps(value)
    return value


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def write_text_atomic(path: Path, text: str) -> None:
    ensure_parent(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def prompt_value(name: str, default: str | None = None) -> str:
    suffix = f" [{default}]" if default else ""
    value = input(f"Value for {name}{suffix}: ").strip()
    if not value and default is not None:
        return default
    return value


def normalize_ids(items: Iterable[str]) -> list[str]:
    return [item.strip().lower() for item in items if item.strip()]
