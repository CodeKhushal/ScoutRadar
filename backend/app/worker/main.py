import asyncio
import logging
import signal
import socket
import uuid

from app.core.config import get_settings
from app.core.db import dispose_engine, get_session_factory
from app.core.logging import configure_logging
from app.worker.scheduler import run_worker_loop

logger = logging.getLogger(__name__)


def _build_worker_id(configured: str) -> str:
    if configured and configured != "worker-1":
        return configured
    host = socket.gethostname()[:24]
    return f"{host}-{uuid.uuid4().hex[:6]}"


async def _amain() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    worker_id = _build_worker_id(settings.worker_id)
    stop_event = asyncio.Event()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop_event.set)

    try:
        await run_worker_loop(
            get_session_factory(),
            stop_event=stop_event,
            worker_id=worker_id,
            poll_interval_seconds=settings.worker_poll_interval_seconds,
            batch_size=settings.worker_batch_size,
            concurrency=settings.worker_concurrency,
            lease_seconds=settings.worker_lease_seconds,
            allow_private_targets=settings.allow_private_network_targets,
        )
    finally:
        await dispose_engine()


def main() -> None:
    asyncio.run(_amain())


if __name__ == "__main__":
    main()
