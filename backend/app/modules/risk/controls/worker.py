"""Drain queued control runs: python -m app.modules.risk.controls.worker."""

from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.core.database import create_database

from .service import worker_once


def main() -> None:
    engine = create_database(Settings())  # type: ignore[call-arg]
    try:
        while result := worker_once(sessionmaker(engine, expire_on_commit=False)):
            print(result)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
