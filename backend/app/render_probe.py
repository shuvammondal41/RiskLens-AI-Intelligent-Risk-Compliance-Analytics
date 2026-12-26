"""Restricted entry point for a Render connectivity trial. Keep normal API startup separate."""

import os
import re

from starlette.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import Settings
from app.main import create_app

_PROBES = frozenset({"/api/v1/health", "/api/v1/ready"})


def probes_only(app: ASGIApp) -> ASGIApp:
    async def dispatch(scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await app(scope, receive, send)
        elif scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
        elif scope["type"] == "http":
            if (
                scope["method"] == "GET"
                and scope["path"] in _PROBES
                and scope.get("raw_path") == scope["path"].encode("ascii")
                and not scope.get("root_path")
            ):
                await app(scope, receive, send)
            else:
                await Response(status_code=404)(scope, receive, send)
        else:
            raise RuntimeError("Unsupported protocol")

    return dispatch


def create_probe() -> ASGIApp:
    settings = Settings()
    if (
        settings.environment != "production"
        or settings.db_user != "risklens_app"
        or settings.db_name != "risklens"
        or settings.db_port != 5432
        or not re.fullmatch(
            r"ep-[a-z0-9-]+(?<!-pooler)\.(?:c-\d+\.)?ap-southeast-1\.aws\.neon\.tech",
            settings.db_host,
        )
        or settings.migration_password is not None
        or settings.rag_provider != "offline"
        or settings.rag_allow_external
        or os.getenv("PGSSLMODE") != "verify-full"
        or os.getenv("PGSSLROOTCERT") != "/etc/ssl/certs/ca-certificates.crt"
    ):
        raise RuntimeError("Invalid Render probe configuration")
    return probes_only(create_app(settings))
