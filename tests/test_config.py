import tempfile
import unittest
from pathlib import Path

from aicq_tts_worker.config import load_config


class ConfigTests(unittest.TestCase):
    def test_load_config_reads_backend_settings(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / "config.yaml"
            config_path.write_text(
                "\n".join([
                    'main_app_uri: "ws://127.0.0.1:8765"',
                    'secret_token: "token"',
                    'plugin_id: "dev.test.tts"',
                    "backend:",
                    '  name: "dummy"',
                    "  config:",
                    "    chunk_count: 2",
                ]),
                encoding="utf-8",
            )
            cfg = load_config(config_path)

        self.assertEqual(cfg.secret_token, "token")
        self.assertEqual(cfg.plugin_id, "dev.test.tts")
        self.assertEqual(cfg.backend_name, "dummy")
        self.assertEqual(cfg.backend_config["chunk_count"], 2)


if __name__ == "__main__":
    unittest.main()
