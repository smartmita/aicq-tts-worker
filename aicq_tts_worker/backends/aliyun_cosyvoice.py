from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator
from typing import Any

from .base import TTSBackend


class AliyunCosyVoiceBackend(TTSBackend):
    @property
    def audio_format(self) -> dict[str, int]:
        return {
            "sample_rate": int(self.config.get("sample_rate", 16000)),
            "channels": 1,
            "bit_depth": 16,
        }

    @property
    def llm_schema(self) -> dict[str, Any]:
        return {"properties": {}}

    def _api_key(self) -> str:
        explicit = str(self.config.get("api_key") or "").strip()
        if explicit:
            return explicit
        env_name = str(self.config.get("api_key_env") or "DASHSCOPE_API_KEY").strip()
        return os.getenv(env_name, "").strip()

    def _audio_format_name(self) -> str:
        sample_rate = int(self.audio_format["sample_rate"])
        return str(self.config.get("format") or f"PCM_{sample_rate}HZ_MONO_16BIT")

    def _synthesize_sync(self, text: str) -> bytes:
        try:
            import dashscope
            from dashscope.audio.tts_v2 import AudioFormat, SpeechSynthesizer
        except ImportError as exc:
            raise RuntimeError("dashscope is required for aliyun_cosyvoice backend") from exc

        api_key = self._api_key()
        if not api_key:
            env_name = str(self.config.get("api_key_env") or "DASHSCOPE_API_KEY")
            raise RuntimeError(f"DashScope API key is not configured; set {env_name}")
        dashscope.api_key = api_key

        format_name = self._audio_format_name()
        audio_format = getattr(AudioFormat, format_name, None)
        if audio_format is None:
            raise ValueError(f"Unsupported DashScope audio format: {format_name}")

        kwargs: dict[str, Any] = {
            "model": str(self.config.get("model") or "cosyvoice-v3-flash"),
            "voice": str(self.config.get("voice") or "longanyang"),
            "format": audio_format,
        }
        for key in ("volume", "speech_rate", "pitch_rate", "seed"):
            if key in self.config:
                kwargs[key] = self.config[key]
        if isinstance(self.config.get("language_hints"), list):
            kwargs["language_hints"] = self.config["language_hints"]
        additional_params = self.config.get("additional_params")
        if isinstance(additional_params, dict) and additional_params:
            kwargs["additional_params"] = additional_params

        synthesizer = SpeechSynthesizer(**kwargs)
        timeout_millis = int(self.config.get("timeout_millis", 60000))
        audio = synthesizer.call(text, timeout_millis=timeout_millis)
        if not audio:
            request_id = getattr(synthesizer, "get_last_request_id", lambda: "")()
            raise RuntimeError(f"DashScope returned empty audio request_id={request_id}")
        return bytes(audio)

    async def synthesize(self, text: str, parameters: dict[str, Any]) -> AsyncIterator[bytes]:
        del parameters
        audio = await asyncio.to_thread(self._synthesize_sync, text)
        chunk_size = max(1, int(self.config.get("chunk_size", 32768)))
        for offset in range(0, len(audio), chunk_size):
            yield audio[offset:offset + chunk_size]