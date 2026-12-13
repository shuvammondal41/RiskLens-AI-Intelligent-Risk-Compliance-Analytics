"""Create private development credentials without printing or overwriting them."""

import os
import secrets
from pathlib import Path


def create_env(directory: Path) -> None:
    template = (directory / ".env.example").read_text()
    for key in ("POSTGRES_PASSWORD", "DB_PASSWORD", "MIGRATION_PASSWORD", "AUTH_SIGNING_KEY"):
        template = template.replace(f"{key}=\n", f"{key}={secrets.token_hex(32)}\n")
    fd = os.open(directory / ".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as output:
        output.write(template)


def add_auth_key(directory: Path) -> None:
    """Upgrade an existing private .env without replacing any configured secret."""
    import fcntl
    import stat

    fd = os.open(directory / ".env", os.O_RDWR | os.O_NOFOLLOW)
    with os.fdopen(fd, "r+") as output:
        fcntl.flock(output, fcntl.LOCK_EX)
        if stat.S_IMODE(os.fstat(output.fileno()).st_mode) & 0o077:
            raise ValueError("Existing .env must be private (chmod 600 .env)")
        body = output.read(1024 * 1024 + 1)
        if len(body) > 1024 * 1024:
            raise ValueError("Environment file too large")
        if any(
            line.strip().startswith(("AUTH_SIGNING_KEY=", "export AUTH_SIGNING_KEY="))
            for line in body.splitlines()
        ):
            raise ValueError("AUTH_SIGNING_KEY already exists; no secret was changed")
        output.write("\nAUTH_SIGNING_KEY=" + secrets.token_hex(32) + "\n")
        output.flush()
        os.fsync(output.fileno())


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--add-auth-key",
        action="store_true",
        help="Add only a missing signing key to an existing private .env",
    )
    args = parser.parse_args()
    (add_auth_key if args.add_auth_key else create_env)(Path(__file__).resolve().parents[1])
    print("Private development configuration written; no credentials printed or replaced.")
