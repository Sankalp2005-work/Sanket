"""Make an OFFICER_ACCOUNTS entry with a hashed password (the password is never printed).

    cd backend
    .venv/Scripts/python -m scripts.hash_officer_password officer@example.gov.in "SDM Chinhat"

Paste the printed line into OFFICER_ACCOUNTS; join several officers with ";".
"""

import getpass
import sys

from app.core.officer_auth import hash_password


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    email, name = sys.argv[1].strip().lower(), sys.argv[2].strip()
    if "@" not in email or "|" in name or ";" in name or not name:
        print("Give an email address and a display name without '|' or ';'.")
        return 2
    password = getpass.getpass("Password (at least 10 characters): ")
    if len(password) < 10 or password != getpass.getpass("Again: "):
        print("Passwords differ or are shorter than 10 characters.")
        return 1
    print(f"{email}|{name}|{hash_password(password)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
