from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import Any


class TTSBackend(ABC):
    def __init__(self, config: dict[str, Any] | None = None) -> None:
        self.config = config or {}

    @property
    def audio_format(self) -> dict[str, int]:
        return {
            "sample_rate": int(self.config.get("sample_rate", 16000)),
            "channels": int(self.config.get("channels", 1)),
            "bit_depth": int(self.config.get("bit_depth", 16)),
        }

    @property
    def llm_schema(self) -> dict[str, Any]:
        return self.config.get("llm_schema") or {
            "properties": {
                "emotion": {
                    "type": "string",
                    "enum": ["neutral", "happy", "sad", "angry"],
                },
            },
        }

    @abstractmethod
    async def synthesize(self, text: str, parameters: dict[str, Any]) -> AsyncIterator[bytes]:
        raise NotImplementedError
