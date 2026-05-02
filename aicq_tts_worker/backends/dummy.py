from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

from .base import TTSBackend


class DummyBackend(TTSBackend):
    async def synthesize(self, text: str, parameters: dict[str, Any]) -> AsyncIterator[bytes]:
        del text, parameters
        chunk_count = int(self.config.get("chunk_count", 3))
        chunk_samples = int(self.config.get("chunk_samples", 1024))
        delay_seconds = float(self.config.get("delay_seconds", 0.25))
        channels = int(self.audio_format.get("channels", 1))
        bytes_per_sample = max(1, int(self.audio_format.get("bit_depth", 16)) // 8)
        chunk = b"\x00" * chunk_samples * channels * bytes_per_sample
        for _ in range(chunk_count):
            await asyncio.sleep(delay_seconds)
            yield chunk
