"""Provision an HR account. Run inside the backend container:

    docker compose exec backend python -m app.scripts.create_hr_user \\
        --email hr@company.com --full-name "Jane Recruiter"

HR accounts can't be self-registered via the API; this script is the only way to create one.
"""
import argparse
import asyncio
import getpass

from app.database.session import AsyncSessionLocal
from app.models.user import UserRole
from app.services.auth_service import EmailAlreadyRegisteredError, create_user


async def _create_hr_user(email: str, password: str, full_name: str) -> None:
    async with AsyncSessionLocal() as db:
        user = await create_user(db, email=email, password=password, full_name=full_name, role=UserRole.HR)
    print(f"Created HR user #{user.id}: {user.email}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--full-name", required=True)
    parser.add_argument("--password", help="If omitted, you'll be prompted for it (hidden input).")
    args = parser.parse_args()

    password = args.password or getpass.getpass("Password: ")
    if len(password) < 8:
        raise SystemExit("Password must be at least 8 characters.")

    try:
        asyncio.run(_create_hr_user(args.email, password, args.full_name))
    except EmailAlreadyRegisteredError as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
