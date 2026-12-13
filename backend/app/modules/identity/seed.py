"""Explicit operator command. Never called from startup or a migration."""

import argparse
import getpass
import json
import os
import secrets
from pathlib import Path
from uuid import uuid4

from pydantic import SecretStr
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import create_database
from app.modules.identity.crypto import hash_password
from app.modules.identity.models import Department, Role, User, UserRole
from app.modules.identity.permissions import ROLE_NAMES
from app.modules.identity.service import audit, signing_key


def demo_allowed(environment: str) -> None:
    if environment != "development":
        raise ValueError("Demo users are development-only")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Explicit identity bootstrap; no startup demo users"
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true")
    mode.add_argument("--bootstrap-admin", action="store_true")
    parser.add_argument("--email")
    parser.add_argument("--credentials-file", type=Path, default=Path(".demo-credentials.json"))
    args = parser.parse_args()
    config = Settings()
    signing_key(config)
    if args.demo:
        demo_allowed(config.environment)
    if args.bootstrap_admin and not args.email:
        parser.error("--email is required for bootstrap; the password is read privately")
    # Apply the same email validation as the public API; no password command-line argument.
    from app.modules.identity.api import LoginRequest

    engine = create_database(config)
    output = None
    created_output = False
    output_path = args.credentials_file if args.demo else None
    try:
        with Session(engine) as session:
            roles = {str(role.code): role for role in session.scalars(select(Role))}
            if set(roles) != set(ROLE_NAMES):
                raise ValueError("Apply migrations before seeding")
            if args.demo:
                assert output_path is not None
                output = os.open(output_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                created_output = True
                department = session.scalar(select(Department).where(Department.code == "DEMO"))
                if department is None:
                    department = Department(
                        id=uuid4(), code="DEMO", name="Synthetic demo department"
                    )
                    session.add(department)
                    session.flush()
                credentials = []
                for code, name in ROLE_NAMES.items():
                    email = f"{code}@demo.risklens.invalid"
                    if session.scalar(select(User.id).where(User.email == email)):
                        raise ValueError(
                            "Demo identities already exist; use administrator management"
                        )
                    password = secrets.token_urlsafe(24)
                    user = User(
                        id=uuid4(),
                        email=email,
                        display_name=name + " (synthetic demo)",
                        password_hash=hash_password(password),
                        is_active=True,
                        is_demo=True,
                        department_id=None if code == "admin" else department.id,
                    )
                    session.add(user)
                    session.flush()
                    session.add(UserRole(user_id=user.id, role_id=roles[code].id))
                    audit(session, None, "identity.demo_seeded", user.id)
                    credentials.append({"email": email, "password": password, "role": code})
                os.write(output, (json.dumps(credentials, indent=2) + "\n").encode())
                os.close(output)
                output = None
            else:
                # Bootstrap creates the first real administrator only, never a privilege backdoor.
                session.execute(
                    text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
                    {"key": "identity-admin"},
                )
                existing = session.scalar(
                    select(User.id)
                    .join(UserRole, UserRole.user_id == User.id)
                    .join(Role, Role.id == UserRole.role_id)
                    .where(Role.code == "admin", User.is_active.is_(True), User.is_demo.is_(False))
                )
                if existing:
                    raise ValueError("An active administrator already exists")
                password = getpass.getpass("New administrator password (15–128 characters): ")
                if password != getpass.getpass("Repeat password: "):
                    raise ValueError("Passwords differ")
                body = LoginRequest(email=args.email, password=SecretStr(password))
                user = User(
                    id=uuid4(),
                    email=body.email,
                    display_name="Administrator",
                    password_hash=hash_password(password),
                    is_active=True,
                    is_demo=False,
                )
                session.add(user)
                session.flush()
                session.add(UserRole(user_id=user.id, role_id=roles["admin"].id))
                audit(session, None, "identity.administrator_bootstrapped", user.id)
            session.commit()
        print(
            "Identities created; demo credentials are in the private output file."
            if args.demo
            else "Administrator created."
        )
    except Exception:
        if output is not None:
            os.close(output)
        # Never remove a pre-existing credentials file after O_EXCL failure.
        if output_path is not None and created_output:
            output_path.unlink(missing_ok=True)
        raise SystemExit(
            "Identity bootstrap failed; no credentials printed. "
            "Check configuration and existing identities."
        ) from None
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
