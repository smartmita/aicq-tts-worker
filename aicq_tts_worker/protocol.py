from __future__ import annotations

import asyncio
import json
import logging
import struct
from typing import Any

import websockets
from websockets.asyncio.client import ClientConnection

from .backends import TTSBackend

logger = logging.getLogger("aicq_tts_worker.protocol")

MAX_TASK_ID_BYTES = 256

ERROR_UNKNOWN = 1000
ERROR_VENDOR_NETWORK = 1001
ERROR_VENDOR_AUTH = 1002
ERROR_CONTENT_REJECTED = 1003
ERROR_INVALID_PARAMETERS = 1004


def encode_audio_frame(task_id: str, pcm: bytes) -> bytes:
    task_id_bytes = task_id.encode("utf-8")
    if len(task_id_bytes) > MAX_TASK_ID_BYTES:
        raise ValueError(f"task_id is too long: {len(task_id_bytes)} bytes")
    return struct.pack(">I", len(task_id_bytes)) + task_id_bytes + pcm


class WorkerProtocolClient:
    def __init__(
        self,
        *,
        uri: str,
        plugin_id: str,
        secret_token: str,
        protocol_version: str,
        backend: TTSBackend,
        max_concurrent_tasks: int = 8,
        reconnect_delay_seconds: float = 5.0,
    ) -> None:
        self.uri = uri
        self.plugin_id = plugin_id
        self.secret_token = secret_token
        self.protocol_version = protocol_version
        self.backend = backend
        self.max_concurrent_tasks = max(1, int(max_concurrent_tasks))
        self.reconnect_delay_seconds = max(0.5, float(reconnect_delay_seconds))
        self._send_queue: asyncio.Queue[str | bytes | None] = asyncio.Queue()

    async def run_forever(self) -> None:
        while True:
            try:
                await self._run_once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning(
                    "Disconnected from main app: %s. Reconnecting in %.1fs...",
                    exc,
                    self.reconnect_delay_seconds,
                )
                await asyncio.sleep(self.reconnect_delay_seconds)

    async def _run_once(self) -> None:
        async with websockets.connect(self.uri) as ws:
            self._send_queue = asyncio.Queue()
            await self._register(ws)
            sender_task = asyncio.create_task(self._sender_loop(ws), name="tts-worker-sender")
            semaphore = asyncio.Semaphore(self.max_concurrent_tasks)
            try:
                async for raw_message in ws:
                    if not isinstance(raw_message, str):
                        continue
                    message = self._safe_json(raw_message)
                    if not message:
                        continue
                    msg_type = message.get("type")
                    if msg_type == "task":
                        asyncio.create_task(
                            self._handle_task_guarded(message, semaphore),
                            name=f"tts-worker-task:{message.get('task_id', '')}",
                        )
                    elif msg_type == "ping":
                        await self._send_json({
                            "type": "pong",
                            "timestamp": message.get("timestamp"),
                        })
            finally:
                await self._send_queue.put(None)
                try:
                    await asyncio.wait_for(sender_task, timeout=2.0)
                except (asyncio.TimeoutError, asyncio.CancelledError):
                    sender_task.cancel()

    async def _register(self, ws: ClientConnection) -> None:
        await ws.send(json.dumps({
            "type": "register",
            "protocol_version": self.protocol_version,
            "plugin_id": self.plugin_id,
            "secret_token": self.secret_token,
            "audio_format": self.backend.audio_format,
            "llm_schema": self.backend.llm_schema,
        }))
        ack = self._safe_json(await ws.recv())
        if not ack or not ack.get("accepted"):
            reason = ack.get("reason") if ack else "invalid_ack"
            raise RuntimeError(f"Main app rejected worker registration: {reason}")
        logger.info("Registered TTS worker plugin_id=%s", self.plugin_id)

    async def _sender_loop(self, ws: ClientConnection) -> None:
        while True:
            item = await self._send_queue.get()
            if item is None:
                return
            await ws.send(item)

    async def _handle_task_guarded(self, message: dict[str, Any], semaphore: asyncio.Semaphore) -> None:
        async with semaphore:
            await self._handle_task(message)

    async def _handle_task(self, message: dict[str, Any]) -> None:
        task_id = str(message.get("task_id") or "")
        text = str(message.get("text") or "")
        parameters = message.get("parameters") if isinstance(message.get("parameters"), dict) else {}
        if not task_id:
            return

        await self._send_status(task_id, "start")
        try:
            async for pcm_chunk in self.backend.synthesize(text, parameters):
                if not isinstance(pcm_chunk, bytes):
                    raise TypeError("backend yielded a non-bytes audio chunk")
                await self._send_queue.put(encode_audio_frame(task_id, pcm_chunk))
                await self._send_status(task_id, "streaming")
            await self._send_status(task_id, "completed")
        except Exception as exc:
            logger.exception("TTS task %s failed", task_id)
            await self._send_status(
                task_id,
                "error",
                error_code=self._classify_error(exc),
                message=str(exc),
            )

    async def _send_status(
        self,
        task_id: str,
        status: str,
        *,
        error_code: int | None = None,
        message: str | None = None,
    ) -> None:
        await self._send_json({
            "type": "status",
            "task_id": task_id,
            "status": status,
            "error_code": error_code,
            "message": message,
        })

    async def _send_json(self, payload: dict[str, Any]) -> None:
        await self._send_queue.put(json.dumps(payload, ensure_ascii=False))

    @staticmethod
    def _safe_json(raw: str | bytes) -> dict[str, Any] | None:
        if not isinstance(raw, str):
            return None
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return None
        return data if isinstance(data, dict) else None

    @staticmethod
    def _classify_error(exc: Exception) -> int:
        if isinstance(exc, (ValueError, TypeError)):
            return ERROR_INVALID_PARAMETERS
        return ERROR_UNKNOWN
