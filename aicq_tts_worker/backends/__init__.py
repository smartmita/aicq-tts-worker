from .base import TTSBackend
from .dummy import DummyBackend

BACKENDS = {
    "dummy": DummyBackend,
}


def create_backend(name: str, config: dict) -> TTSBackend:
    backend_cls = BACKENDS.get(name)
    if backend_cls is None:
        available = ", ".join(sorted(BACKENDS))
        raise ValueError(f"Unknown backend {name!r}. Available: {available}")
    return backend_cls(config)


__all__ = ["TTSBackend", "DummyBackend", "create_backend"]
