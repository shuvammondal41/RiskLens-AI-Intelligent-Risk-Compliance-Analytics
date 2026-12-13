"""Explicit operator seeding of original synthetic policies; no startup or external call."""

import argparse
import json
from types import SimpleNamespace
from uuid import UUID, uuid4

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import create_database
from app.modules.intelligence.copilot import service
from app.modules.risk.controls.access import resolve_actor
from rag.demo import COLLECTION
from rag.parsing import parse


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--admin-id", required=True, type=UUID)
    args = parser.parse_args()
    settings = Settings()  # type: ignore[call-arg]
    if settings.environment != "development":
        parser.error("Synthetic collection seeding is development-only")
    engine = create_database(settings)
    request = Request(
        {"type": "http", "app": SimpleNamespace(state=SimpleNamespace(settings=settings))}
    )
    request.state.request_id = str(uuid4())
    try:
        with Session(engine) as session:
            actor = resolve_actor(session, args.admin_id)
            if actor.role != "admin":
                raise PermissionError("Active administrator required")
            for item in json.loads((COLLECTION / "manifest.json").read_text()):
                session.expire_all()
                actor = resolve_actor(session, args.admin_id)
                if actor.role != "admin":
                    raise PermissionError("Administrator authority revoked")
                # Trusted, repository-owned manifest; never a user-supplied server path.
                path = (COLLECTION / item["path"]).resolve()
                if path.parent != COLLECTION.resolve():
                    raise ValueError("Invalid synthetic path")
                data = path.read_bytes()
                doc = service.upload(
                    session,
                    request,
                    actor,
                    data,
                    parse(data, path.name, "text/plain"),
                    path.name,
                    {**item, "department_id": None},
                )
                service.index(session, request, actor, doc.id, False)
        print(
            "Synthetic documents uploaded/indexed offline; no model called. Ex"
            "isting versions are not overwritten."
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
