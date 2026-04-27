from __future__ import annotations

import importlib.resources
import json
import re
from dataclasses import dataclass, field
from typing import Any


PLACEHOLDER_PATTERN = re.compile(r"\$\{([A-Z0-9_]+)\}")


@dataclass(frozen=True)
class ServerSpec:
    id: str
    name: str
    description: str
    transport: str
    command: str | None = None
    args: list[str] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)
    url: str | None = None
    headers: dict[str, str] = field(default_factory=dict)
    bearer_token_env_var: str | None = None
    requires: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    recommendation: int = 3
    notes: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ServerSpec":
        return cls(
            id=data["id"],
            name=data["name"],
            description=data["description"],
            transport=data["transport"],
            command=data.get("command"),
            args=list(data.get("args", [])),
            env=dict(data.get("env", {})),
            url=data.get("url"),
            headers=dict(data.get("headers", {})),
            bearer_token_env_var=data.get("bearer_token_env_var"),
            requires=list(data.get("requires", [])),
            tags=list(data.get("tags", [])),
            recommendation=int(data.get("recommendation", 3)),
            notes=data.get("notes"),
        )

    def placeholders(self) -> list[str]:
        values: list[str] = []
        for item in [self.command or "", self.url or "", *self.args, *self.env.values(), *self.headers.values()]:
            values.extend(PLACEHOLDER_PATTERN.findall(item))
        return sorted(set(values))

    def resolved(self, values: dict[str, str]) -> "ServerSpec":
        def replace(text: str) -> str:
            return PLACEHOLDER_PATTERN.sub(lambda m: values.get(m.group(1), m.group(0)), text)

        return ServerSpec(
            id=self.id,
            name=self.name,
            description=self.description,
            transport=self.transport,
            command=replace(self.command) if self.command else None,
            args=[replace(arg) for arg in self.args],
            env={key: replace(value) for key, value in self.env.items()},
            url=replace(self.url) if self.url else None,
            headers={key: replace(value) for key, value in self.headers.items()},
            bearer_token_env_var=self.bearer_token_env_var,
            requires=self.requires,
            tags=self.tags,
            recommendation=self.recommendation,
            notes=self.notes,
        )


def load_manifest() -> list[ServerSpec]:
    data = importlib.resources.files("mcp_installer").joinpath("manifest.json").read_text(encoding="utf-8")
    payload = json.loads(data)
    return [ServerSpec.from_dict(item) for item in payload["servers"]]


def find_server(server_id: str) -> ServerSpec:
    for server in load_manifest():
        if server.id == server_id:
            return server
    known = ", ".join(server.id for server in load_manifest())
    raise KeyError(f"Unknown server '{server_id}'. Known servers: {known}")
