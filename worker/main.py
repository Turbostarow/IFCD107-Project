"""Arranque del trabajador RQ conectado a Redis sobre la red interna."""

import logging
from redis import Redis
from rq import Queue, Worker

from app.core.config import get_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [worker] %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> None:
    """Conecta con Redis y escucha la cola de trabajos configurada."""
    settings = get_settings()
    logger.info("Iniciando worker RQ en cola '%s'", settings.rq_queue_name)
    redis_conn = Redis.from_url(settings.redis_url)
    queue = Queue(settings.rq_queue_name, connection=redis_conn)
    worker = Worker([queue], connection=redis_conn)
    worker.work(with_scheduler=False)


if __name__ == "__main__":
    main()
