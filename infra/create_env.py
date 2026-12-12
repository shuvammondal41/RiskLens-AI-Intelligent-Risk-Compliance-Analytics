"""Create private development credentials without printing or overwriting them."""

import os
import secrets
from pathlib import Path


def create_env(directory: Path) -> None:
    template = (directory / ".env.example").read_text()
    for key in ("POSTGRES_PASSWORD", "DB_PASSWORD", "MIGRATION_PASSWORD"):
        template = template.replace(f"{key}=\n", f"{key}={secrets.token_hex(32)}\n")
    fd = os.open(directory / ".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as output:
        output.write(template)


if __name__ == "__main__":
    create_env(Path(__file__).resolve().parents[1])
    print(
        "Created .env with private development credentials; existing files are never overwritten."
    )
