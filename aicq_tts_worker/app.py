from __future__ import annotations

import argparse
import asyncio
import logging

from dotenv import load_dotenv

from .backends import create_backend
from .config import load_config
from .protocol import WorkerProtocolClient


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="AIcarusForQQ TTS Worker")
    parser.add_argument("--config", default="config.yaml", help="Path to worker config YAML")
    parser.add_argument("--log-level", default="INFO", help="Python logging level")
    return parser


async def async_main() -> None:
    args = build_parser().parse_args()
    load_dotenv()
    logging.basicConfig(
        level=getattr(logging, str(args.log_level).upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    config = load_config(args.config)
    backend = create_backend(config.backend_name, config.backend_config)
    client = WorkerProtocolClient(
        uri=config.main_app_uri,
        plugin_id=config.plugin_id,
        secret_token=config.secret_token,
        protocol_version=config.protocol_version,
        backend=backend,
        max_concurrent_tasks=config.max_concurrent_tasks,
        reconnect_delay_seconds=config.reconnect_delay_seconds,
    )
    await client.run_forever()


def main() -> None:
    try:
        asyncio.run(async_main())
    except KeyboardInterrupt:
        pass
