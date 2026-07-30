"""Administrative commands: ``python -m app.cli <command>``."""

from __future__ import annotations

import argparse
import getpass
import sys

from app.config import get_settings
from app.core.security import MIN_PASSWORD_LENGTH
from app.db import SessionLocal, engine
from app.models import Base
from app.seed import seed_service_types
from app.services import auth as auth_service


def _prompt_password(username: str) -> str:
    while True:
        first = getpass.getpass(f"Password for {username}: ")
        if len(first) < MIN_PASSWORD_LENGTH:
            print(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.", file=sys.stderr)
            continue
        if first != getpass.getpass("Confirm password: "):
            print("Passwords did not match.", file=sys.stderr)
            continue
        return first


def cmd_init_db(_: argparse.Namespace) -> int:
    settings = get_settings()
    settings.ensure_directories()
    Base.metadata.create_all(engine)
    print(f"Database ready at {settings.db_path}")

    with SessionLocal() as db:
        added = seed_service_types(db)
    print(f"Service types seeded ({added} added)")
    return 0


def cmd_seed(_: argparse.Namespace) -> int:
    with SessionLocal() as db:
        added = seed_service_types(db)
    print(f"Service types seeded ({added} added)")
    return 0


def cmd_create_user(args: argparse.Namespace) -> int:
    with SessionLocal() as db:
        if auth_service.get_by_username(db, args.username) is not None:
            print(f"User {args.username!r} already exists.", file=sys.stderr)
            return 1

        display_name = args.display_name or args.username
        password = args.password or _prompt_password(args.username)
        if len(password) < MIN_PASSWORD_LENGTH:
            print(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.", file=sys.stderr)
            return 1

        user = auth_service.create_user(
            db, username=args.username, password=password, display_name=display_name
        )
        print(f"Created user {user.username!r} ({user.display_name}) with id {user.id}")
    return 0


def cmd_list_users(_: argparse.Namespace) -> int:
    with SessionLocal() as db:
        users = auth_service.list_users(db)
    if not users:
        print("No users yet. Run: python -m app.cli create-user <username>")
        return 0
    for user in users:
        print(f"{user.id:>3}  {user.username:<20} {user.display_name}")
    return 0


def cmd_reset_password(args: argparse.Namespace) -> int:
    with SessionLocal() as db:
        user = auth_service.get_by_username(db, args.username)
        if user is None:
            print(f"No such user: {args.username!r}", file=sys.stderr)
            return 1
        auth_service.set_password(db, user, _prompt_password(args.username))
        print(f"Password updated for {user.username!r}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="app.cli", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="Create tables and seed service types").set_defaults(
        func=cmd_init_db
    )
    sub.add_parser("seed", help="Insert any missing built-in service types").set_defaults(
        func=cmd_seed
    )

    create = sub.add_parser("create-user", help="Create a login account")
    create.add_argument("username")
    create.add_argument("--display-name", help="Defaults to the username")
    create.add_argument(
        "--password",
        help="Prompted for interactively if omitted, which keeps it out of shell history",
    )
    create.set_defaults(func=cmd_create_user)

    sub.add_parser("list-users", help="List accounts").set_defaults(func=cmd_list_users)

    reset = sub.add_parser("reset-password", help="Set a new password for an account")
    reset.add_argument("username")
    reset.set_defaults(func=cmd_reset_password)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    # Every one of these commands writes to the database, and the default is the
    # real one. Announce the target first, on stderr so piping `list-users`
    # somewhere still gets just the users. See Settings.database_label.
    print(f"Database: {get_settings().database_label()}", file=sys.stderr)

    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
