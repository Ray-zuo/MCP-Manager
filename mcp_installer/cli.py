from __future__ import annotations

import argparse
import os
from pathlib import Path

from . import __version__
from .adapters import AdapterError, install_claude, install_codex, remove_claude, remove_codex
from .doctor import print_doctor
from .manifest import ServerSpec, find_server, load_manifest
from .utils import normalize_ids, prompt_value, resolve_windows_command, run_command


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mcp-manager",
        description="Install and manage MCP servers for Codex and Claude Code on Windows.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("list", help="List curated MCP servers.")

    install = sub.add_parser("install", help="Install one or more MCP servers.")
    install.add_argument("servers", nargs="*", help="Server ids, for example: memory filesystem context7")
    install.add_argument("-c", "--client", choices=["codex", "claude", "both"], default="both")
    install.add_argument("--scope", choices=["local", "user", "project"], default="user", help="Claude Code scope.")
    install.add_argument("--project-dir", default=os.getcwd(), help="Project directory for Claude project scope.")
    install.add_argument("--set", dest="values", action="append", default=[], metavar="KEY=VALUE", help="Resolve manifest placeholders.")
    install.add_argument("--no-cli", action="store_true", help="Write files directly where supported instead of calling client CLIs.")
    install.add_argument("--dry-run", action="store_true", help="Print planned changes without applying them.")

    remove = sub.add_parser("remove", help="Remove an MCP server from one or both clients.")
    remove.add_argument("servers", nargs="+")
    remove.add_argument("-c", "--client", choices=["codex", "claude", "both"], default="both")
    remove.add_argument("--scope", choices=["local", "user", "project"], default="user", help="Claude Code scope.")
    remove.add_argument("--project-dir", default=os.getcwd(), help="Project directory for Claude project scope.")
    remove.add_argument("--no-cli", action="store_true")
    remove.add_argument("--dry-run", action="store_true")

    doctor = sub.add_parser("doctor", help="Check required Windows tooling.")
    doctor.add_argument("--fix", action="store_true", help="Install Node.js LTS with winget when missing.")
    doctor.add_argument("--dry-run", action="store_true")

    status = sub.add_parser("status", help="List configured MCP servers through client CLIs.")
    status.add_argument("-c", "--client", choices=["codex", "claude", "both"], default="both")
    status.add_argument("--dry-run", action="store_true")

    sub.add_parser("interactive", help="Open the guided installer.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        from .ui import run_app

        return run_app()
    try:
        if args.command == "list":
            print_servers(load_manifest())
            return 0
        if args.command == "doctor":
            return print_doctor(fix=args.fix, dry_run=args.dry_run)
        if args.command == "status":
            return status_command(args.client, args.dry_run)
        if args.command == "interactive":
            return interactive()
        if args.command == "install":
            return install_command(args)
        if args.command == "remove":
            return remove_command(args)
    except (AdapterError, KeyError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1
    parser.print_help()
    return 1


def print_servers(servers: list[ServerSpec]) -> None:
    print("可用 MCP 服务:")
    for server in servers:
        tags = ", ".join(server.tags)
        stars = "★" * server.recommendation + "☆" * (5 - server.recommendation)
        print(f"  {server.id:20} {server.name:24} {server.transport:6} 推荐 {stars}  {tags}")
        print(f"  {'':20} {server.description}")
        if server.notes:
            print(f"  {'':20} 备注: {server.notes}")


def parse_values(items: list[str]) -> dict[str, str]:
    values: dict[str, str] = {}
    for item in items:
        if "=" not in item:
            raise ValueError(f"--set expects KEY=VALUE, got: {item}")
        key, value = item.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def resolve_server(server: ServerSpec, provided: dict[str, str], interactive_mode: bool) -> ServerSpec:
    values = dict(provided)
    for name in server.placeholders():
        if name not in values:
            env_value = os.environ.get(name)
            if env_value:
                values[name] = env_value
            elif interactive_mode:
                values[name] = prompt_value(name)
            else:
                raise ValueError(f"{server.id} needs {name}. Pass --set {name}=VALUE or set the environment variable.")
    return server.resolved(values)


def install_command(args: argparse.Namespace) -> int:
    server_ids = normalize_ids(args.servers)
    if not server_ids:
        return interactive()
    provided = parse_values(args.values)
    status = 0
    for server_id in server_ids:
        server = resolve_server(find_server(server_id), provided, interactive_mode=False)
        status |= install_for_clients(
            server,
            args.client,
            args.scope,
            Path(args.project_dir),
            use_cli=not args.no_cli,
            dry_run=args.dry_run,
        )
    return status


def install_for_clients(server: ServerSpec, client: str, scope: str, project_dir: Path, use_cli: bool, dry_run: bool) -> int:
    status = 0
    if client in ("codex", "both"):
        print(f"\nInstalling {server.id} for Codex...")
        status |= install_codex(server, use_cli=use_cli, dry_run=dry_run)
    if client in ("claude", "both"):
        print(f"\nInstalling {server.id} for Claude Code ({scope})...")
        status |= install_claude(server, scope=scope, project_dir=project_dir, use_cli=use_cli, dry_run=dry_run)
    return status


def remove_command(args: argparse.Namespace) -> int:
    status = 0
    for server_id in normalize_ids(args.servers):
        if args.client in ("codex", "both"):
            print(f"\nRemoving {server_id} from Codex...")
            status |= remove_codex(server_id, use_cli=not args.no_cli, dry_run=args.dry_run)
        if args.client in ("claude", "both"):
            print(f"\nRemoving {server_id} from Claude Code ({args.scope})...")
            status |= remove_claude(server_id, scope=args.scope, project_dir=Path(args.project_dir), use_cli=not args.no_cli, dry_run=args.dry_run)
    return status


def status_command(client: str, dry_run: bool) -> int:
    status = 0
    if client in ("codex", "both"):
        codex = resolve_windows_command("codex")
        print("\nCodex MCP servers:")
        if codex:
            status |= run_command([codex, "mcp", "list"], dry_run=dry_run)
        else:
            print("Codex CLI not found. Check %USERPROFILE%\\.codex\\config.toml manually.")
            status |= 1
    if client in ("claude", "both"):
        claude = resolve_windows_command("claude")
        print("\nClaude Code MCP servers:")
        if claude:
            status |= run_command([claude, "mcp", "list"], dry_run=dry_run)
        else:
            print("Claude Code CLI not found. Project configs live in .mcp.json.")
            status |= 1
    return status


def interactive() -> int:
    servers = load_manifest()
    print("MCP Manager for Windows")
    print("=======================")
    print_servers(servers)
    raw_client = input("\nClient [both/codex/claude] (default: both): ").strip().lower() or "both"
    if raw_client not in {"both", "codex", "claude"}:
        raise ValueError("Client must be both, codex, or claude")
    scope = "user"
    if raw_client in {"both", "claude"}:
        scope = input("Claude scope [user/local/project] (default: user): ").strip().lower() or "user"
        if scope not in {"user", "local", "project"}:
            raise ValueError("Scope must be user, local, or project")
    raw_ids = input("Server ids to install, separated by spaces: ").strip()
    server_ids = normalize_ids(raw_ids.split())
    if not server_ids:
        print("Nothing selected.")
        return 0
    project_dir = Path(input(f"Project directory (default: {os.getcwd()}): ").strip() or os.getcwd())
    status = 0
    for server_id in server_ids:
        server = resolve_server(find_server(server_id), {}, interactive_mode=True)
        status |= install_for_clients(server, raw_client, scope, project_dir, use_cli=True, dry_run=False)
    return status
