from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class WorkerConfig:
    main_app_uri: str
    secret_token: str
    plugin_id: str
    protocol_version: str
    reconnect_delay_seconds: float
    max_concurrent_tasks: int
    backend_name: str
    backend_config: dict[str, Any]


def load_config(path: str | Path = "config.yaml") -> WorkerConfig:
    config_path = Path(path)
    if not config_path.exists():
        example_path = Path("config.example.yaml")
        hint = f" Copy {example_path} to {config_path} first." if example_path.exists() else ""
        raise FileNotFoundError(f"Config file not found: {config_path}.{hint}")

    raw = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    backend = raw.get("backend") or {}
    return WorkerConfig(
        main_app_uri=str(raw.get("main_app_uri") or "ws://127.0.0.1:8765"),
        secret_token=str(raw.get("secret_token") or ""),
        plugin_id=str(raw.get("plugin_id") or "dev.aicarus.dummy_tts"),
        protocol_version=str(raw.get("protocol_version") or "1.0"),
        reconnect_delay_seconds=max(0.5, float(raw.get("reconnect_delay_seconds", 5))),
        max_concurrent_tasks=max(1, int(raw.get("max_concurrent_tasks", 8))),
        backend_name=str(backend.get("name") or "dummy"),
        backend_config=backend.get("config") if isinstance(backend.get("config"), dict) else {},
    )
