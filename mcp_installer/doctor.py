from __future__ import annotations

import subprocess

from .utils import is_windows, resolve_windows_command, run_command


def print_doctor(fix: bool = False, dry_run: bool = False) -> int:
    checks = [
        ("Windows", "ok" if is_windows() else "warn", "Designed for Windows; other systems are best-effort."),
        ("Node.js", "ok" if resolve_windows_command("node") else "missing", "Required by npx-based MCP servers."),
        ("npx", "ok" if resolve_windows_command("npx") else "missing", "Required by most curated stdio servers."),
        ("Codex CLI", "ok" if resolve_windows_command("codex") else "missing", "Needed for automatic Codex CLI writes."),
        ("Claude Code", "ok" if resolve_windows_command("claude") else "missing", "Needed for automatic Claude user/local writes."),
    ]
    for name, status, detail in checks:
        print(f"{status.upper():7} {name} - {detail}")

    if fix and (not resolve_windows_command("node") or not resolve_windows_command("npx")):
        winget = resolve_windows_command("winget")
        if not winget:
            print("MISSING winget - install Node.js LTS manually from https://nodejs.org/")
            return 1
        print("Installing Node.js LTS with winget...")
        return run_command(
            [winget, "install", "--id", "OpenJS.NodeJS.LTS", "-e", "--accept-package-agreements", "--accept-source-agreements"],
            dry_run=dry_run,
        )
    return 0


def command_version(command: str) -> str | None:
    resolved = resolve_windows_command(command)
    if not resolved:
        return None
    completed = subprocess.run([resolved, "--version"], capture_output=True, text=True, check=False)
    output = (completed.stdout or completed.stderr).strip()
    return output.splitlines()[0] if output else None
