import asyncio
import struct
import unittest
from unittest.mock import patch

from aicq_tts_worker import app
from aicq_tts_worker.backends.dummy import DummyBackend
from aicq_tts_worker.backends import create_backend
from aicq_tts_worker.backends.aliyun_cosyvoice import AliyunCosyVoiceBackend
from aicq_tts_worker.protocol import MAX_TASK_ID_BYTES, encode_audio_frame


class ProtocolTests(unittest.TestCase):
    def test_encode_audio_frame_prefixes_task_id(self) -> None:
        frame = encode_audio_frame("task-1", b"pcm")
        id_length = struct.unpack(">I", frame[:4])[0]
        self.assertEqual(id_length, len(b"task-1"))
        self.assertEqual(frame[4:10], b"task-1")
        self.assertEqual(frame[10:], b"pcm")

    def test_encode_audio_frame_rejects_long_task_id(self) -> None:
        with self.assertRaises(ValueError):
            encode_audio_frame("x" * (MAX_TASK_ID_BYTES + 1), b"pcm")


class DummyBackendTests(unittest.IsolatedAsyncioTestCase):
    async def test_dummy_backend_yields_configured_chunks(self) -> None:
        backend = DummyBackend({
            "chunk_count": 2,
            "chunk_samples": 4,
            "channels": 1,
            "bit_depth": 16,
            "delay_seconds": 0,
        })
        chunks = []
        async for chunk in backend.synthesize("hello", {}):
            chunks.append(chunk)
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks, [b"\x00" * 8, b"\x00" * 8])


class AliyunCosyVoiceBackendTests(unittest.TestCase):
    def test_backend_registry_creates_aliyun_cosyvoice(self) -> None:
        backend = create_backend("aliyun_cosyvoice", {"sample_rate": 16000})
        self.assertIsInstance(backend, AliyunCosyVoiceBackend)

    def test_audio_format_is_pcm_contract(self) -> None:
        backend = AliyunCosyVoiceBackend({"sample_rate": 16000})
        self.assertEqual(
            backend.audio_format,
            {"sample_rate": 16000, "channels": 1, "bit_depth": 16},
        )
        self.assertEqual(backend._audio_format_name(), "PCM_16000HZ_MONO_16BIT")


class AppTests(unittest.TestCase):
    def test_main_swallows_keyboard_interrupt(self) -> None:
        def raise_keyboard_interrupt(coro: asyncio.coroutines) -> None:
            coro.close()
            raise KeyboardInterrupt

        with patch("aicq_tts_worker.app.asyncio.run", side_effect=raise_keyboard_interrupt) as run_mock:
            app.main()

        run_mock.assert_called_once()


if __name__ == "__main__":
    unittest.main()
