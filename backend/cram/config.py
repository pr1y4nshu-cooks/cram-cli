"""Config loading + paths."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .agent.providers.base import ProviderConfig


CONFIG_LOCATIONS = [
    lambda: Path(os.environ["CRAM_CONFIG"]) if os.environ.get("CRAM_CONFIG") else None,
    lambda: Path.home() / ".config" / "cram" / "config.yaml",
    lambda: Path("./config.yaml"),
]


def _expand_path(p: str | os.PathLike) -> Path:
    return Path(os.path.expandvars(os.path.expanduser(str(p)))).resolve()


@dataclass
class Paths:
    data_dir: Path
    sessions_dir: Path
    index_dir: Path


@dataclass
class AgentSection:
    system_prompt: str = "You are cram, a local AI study partner for students and researchers."
    max_tokens: int = 2048
    temperature: float = 0.3


@dataclass
class Permissions:
    auto_approve: list[str] = field(default_factory=list)
    ask_each_time: list[str] = field(default_factory=list)


@dataclass
class AppConfig:
    provider: ProviderConfig
    agent: AgentSection
    paths: Paths
    permissions: Permissions
    raw: dict = field(default_factory=dict)

    @property
    def data_dir(self) -> Path:
        return self.paths.data_dir


def find_config(explicit: str | os.PathLike | None = None) -> Path:
    candidates: list[Path | None] = []
    if explicit:
        candidates.append(Path(explicit))
    candidates.extend([loc() for loc in CONFIG_LOCATIONS])
    for c in candidates:
        if c and c.is_file():
            return c
    raise FileNotFoundError(
        "no config.yaml found. copy config.example.yaml to "
        "~/.config/cram/config.yaml and edit it."
    )


def load_config(path: str | os.PathLike | None = None) -> AppConfig:
    p = find_config(path)
    raw = yaml.safe_load(p.read_text()) or {}

    prov_raw = raw.get("provider", {})
    provider = ProviderConfig(
        name=prov_raw.get("name", "ollama_cloud"),
        model=prov_raw.get("model", "qwen2.5:7b-instruct"),
        base_url=prov_raw.get("base_url", "https://ollama.com/v1"),
        api_key=prov_raw.get("api_key", ""),
        extra={k: v for k, v in prov_raw.items() if k not in {"name", "model", "base_url", "api_key"}},
    )

    agent_raw = raw.get("agent", {})
    agent = AgentSection(
        system_prompt=agent_raw.get("system_prompt", AgentSection.system_prompt),
        max_tokens=int(agent_raw.get("max_tokens", 2048)),
        temperature=float(agent_raw.get("temperature", 0.3)),
    )

    paths_raw = raw.get("paths", {})
    paths = Paths(
        data_dir=_expand_path(paths_raw.get("data_dir", "~/.local/share/cram")),
        sessions_dir=_expand_path(paths_raw.get("sessions_dir", "~/.local/share/cram/sessions")),
        index_dir=_expand_path(paths_raw.get("index_dir", "~/.local/share/cram/index")),
    )
    for d in (paths.data_dir, paths.sessions_dir, paths.index_dir):
        d.mkdir(parents=True, exist_ok=True)

    perm_raw = raw.get("permissions", {})
    perms = Permissions(
        auto_approve=list(perm_raw.get("auto_approve", [])),
        ask_each_time=list(perm_raw.get("ask_each_time", [])),
    )

    return AppConfig(provider=provider, agent=agent, paths=paths, permissions=perms, raw=raw)
