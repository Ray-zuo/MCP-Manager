from __future__ import annotations

import json
import re
from pathlib import Path

from .manifest import ServerSpec
from .utils import home_path, resolve_windows_command, run_command, write_text_atomic


class AdapterError(RuntimeError):
    pass


def codex_config_path() -> Path:
    return home_path(".codex", "config.toml")


def claude_project_config_path(project_dir: Path) -> Path:
    return project_dir.joinpath(".mcp.json")


def toml_quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def toml_array(values: list[str]) -> str:
    return "[" + ", ".join(toml_quote(value) for value in values) + "]"


def toml_inline_table(values: dict[str, str]) -> str:
    if not values:
        return "{}"
    return "{ " + ", ".join(f"{key} = {toml_quote(value)}" for key, value in sorted(values.items())) + " }"


def render_codex_block(server: ServerSpec) -> str:
    lines = [f"[mcp_servers.{server.id}]"]
    if server.transport == "stdio":
        if not server.command:
            raise AdapterError(f"{server.id} is missing command")
        lines.append(f"command = {toml_quote(server.command)}")
        if server.args:
            lines.append(f"args = {toml_array(server.args)}")
        if server.env:
            lines.append(f"env = {toml_inline_table(server.env)}")
    elif server.transport == "http":
        if not server.url:
            raise AdapterError(f"{server.id} is missing url")
        lines.append(f"url = {toml_quote(server.url)}")
        if server.bearer_token_env_var:
            lines.append(f"bearer_token_env_var = {toml_quote(server.bearer_token_env_var)}")
    else:
        raise AdapterError(f"Unsupported transport: {server.transport}")
    return "\n".join(lines) + "\n"


def upsert_codex_config(server: ServerSpec) -> Path:
    path = codex_config_path()
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    block = render_codex_block(server)
    pattern = re.compile(rf"(?ms)^\[mcp_servers\.{re.escape(server.id)}\]\n.*?(?=^\[|\Z)")
    if pattern.search(existing):
        updated = pattern.sub(block, existing).rstrip() + "\n"
    else:
        sep = "\n" if existing and not existing.endswith("\n\n") else ""
        updated = existing.rstrip() + sep + block
    write_text_atomic(path, updated)
    return path


def remove_codex_config(server_id: str) -> Path:
    path = codex_config_path()
    if not path.exists():
        return path
    existing = path.read_text(encoding="utf-8")
    pattern = re.compile(rf"(?ms)^\[mcp_servers\.{re.escape(server_id)}\]\n.*?(?=^\[|\Z)")
    updated = pattern.sub("", existing).strip() + "\n"
    write_text_atomic(path, updated)
    return path


def install_codex(server: ServerSpec, use_cli: bool = True, dry_run: bool = False) -> int:
    codex = resolve_windows_command("codex") if use_cli else None
    if codex:
        if server.transport == "stdio":
            args = [codex, "mcp", "add", server.id]
            for key, value in sorted(server.env.items()):
                args.extend(["--env", f"{key}={value}"])
            args.append("--")
            args.append(server.command or "")
            args.extend(server.args)
            return run_command(args, dry_run=dry_run)
        if server.transport == "http":
            args = [codex, "mcp", "add", server.id, "--url", server.url or ""]
            if server.bearer_token_env_var:
                args.extend(["--bearer-token-env-var", server.bearer_token_env_var])
            return run_command(args, dry_run=dry_run)
    if dry_run:
        print(render_codex_block(server))
        return 0
    path = upsert_codex_config(server)
    print(f"Wrote {path}")
    return 0


def remove_codex(server_id: str, use_cli: bool = True, dry_run: bool = False) -> int:
    codex = resolve_windows_command("codex") if use_cli else None
    if codex:
        return run_command([codex, "mcp", "remove", server_id], dry_run=dry_run)
    if dry_run:
        print(f"[dry-run] remove [mcp_servers.{server_id}] from {codex_config_path()}")
        return 0
    path = remove_codex_config(server_id)
    print(f"Updated {path}")
    return 0


def claude_json(server: ServerSpec) -> dict[str, object]:
    if server.transport == "stdio":
        payload: dict[str, object] = {
            "type": "stdio",
            "command": server.command,
            "args": server.args,
        }
        if server.env:
            payload["env"] = server.env
        return payload
    if server.transport == "http":
        payload = {"type": "http", "url": server.url}
        if server.headers:
            payload["headers"] = server.headers
        return payload
    raise AdapterError(f"Unsupported transport: {server.transport}")


def install_claude(server: ServerSpec, scope: str, project_dir: Path, use_cli: bool = True, dry_run: bool = False) -> int:
    claude = resolve_windows_command("claude") if use_cli else None
    payload = claude_json(server)
    if claude:
        raw = json.dumps(payload, ensure_ascii=False)
        cwd = project_dir if scope == "project" else None
        return run_command([claude, "mcp", "add-json", "--scope", scope, server.id, raw], dry_run=dry_run, cwd=cwd)

    if scope != "project":
        raise AdapterError("Claude Code is not on PATH. Without it, only project scope can be written directly.")
    if dry_run:
        print(json.dumps({"mcpServers": {server.id: payload}}, indent=2, ensure_ascii=False))
    else:
        path = upsert_claude_project_config(server, project_dir)
        print(f"Wrote {path}")
    return 0


def upsert_claude_project_config(server: ServerSpec, project_dir: Path) -> Path:
    path = claude_project_config_path(project_dir)
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
    else:
        data = {}
    data.setdefault("mcpServers", {})
    data["mcpServers"][server.id] = claude_json(server)
    write_text_atomic(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return path


def remove_claude(server_id: str, scope: str, project_dir: Path, use_cli: bool = True, dry_run: bool = False) -> int:
    claude = resolve_windows_command("claude") if use_cli else None
    if claude:
        cwd = project_dir if scope == "project" else None
        return run_command([claude, "mcp", "remove", "--scope", scope, server_id], dry_run=dry_run, cwd=cwd)
    if scope != "project":
        raise AdapterError("Claude Code is not on PATH. Without it, only project scope can be edited directly.")
    path = claude_project_config_path(project_dir)
    if not path.exists():
        return 0
    data = json.loads(path.read_text(encoding="utf-8"))
    data.get("mcpServers", {}).pop(server_id, None)
    if dry_run:
        print(f"[dry-run] remove {server_id} from {path}")
    else:
        write_text_atomic(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        print(f"Updated {path}")
    return 0
