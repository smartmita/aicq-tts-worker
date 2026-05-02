from .base import TTSBackend
from .aliyun_cosyvoice import AliyunCosyVoiceBackend
from .dummy import DummyBackend

BACKENDS = {
    "aliyun_cosyvoice": AliyunCosyVoiceBackend,
    "dummy": DummyBackend,
}


def create_backend(name: str, config: dict) -> TTSBackend:
    backend_cls = BACKENDS.get(name)
    if backend_cls is None:
        available = ", ".join(sorted(BACKENDS))
        raise ValueError(f"Unknown backend {name!r}. Available: {available}")
    return backend_cls(config)


__all__ = ["TTSBackend", "AliyunCosyVoiceBackend", "DummyBackend", "create_backend"]
