"""Poll the existing PostgreSQL queues until the process receives a stop signal."""

import argparse
import logging
import signal
from threading import Event
from types import FrameType

from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.core.database import create_database
from app.core.logging import configure_logging
from app.modules.intelligence.anomalies.service import worker_once as score_anomalies
from app.modules.risk.controls.service import worker_once as execute_control

logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("queue", choices=("controls", "anomalies"))
    args = parser.parse_args()
    process = execute_control if args.queue == "controls" else score_anomalies
    settings = Settings()
    configure_logging(settings.log_level)
    stopping = Event()

    def stop(_signal: int, _frame: FrameType | None) -> None:
        stopping.set()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    engine = create_database(settings)
    factory = sessionmaker(engine, expire_on_commit=False)
    logger.info("worker_started", extra={"queue": args.queue})
    try:
        while not stopping.is_set():
            result = process(factory)
            if result is None:
                stopping.wait(1)
            else:
                logger.info(
                    "job_finished",
                    extra={"queue": args.queue, "job_status": result["status"]},
                )
    except Exception as error:
        logger.error("worker_stopped_on_error", extra={"exception_type": type(error).__name__})
        raise SystemExit(1) from None
    finally:
        engine.dispose()
        logger.info("worker_stopped", extra={"queue": args.queue})


if __name__ == "__main__":
    main()
