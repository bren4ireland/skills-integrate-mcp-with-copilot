"""Create or update a locally assigned teacher password."""

import getpass
import hashlib
import json
import os
import secrets
import sys

from .auth import ITERATIONS, credentials_path


def main() -> None:
    if len(sys.argv) != 2 or not sys.argv[1].strip():
        raise SystemExit("Usage: python -m src.teacher_credentials USERNAME")
    username = sys.argv[1]
    password = getpass.getpass("Teacher password: ")
    if not password or password != getpass.getpass("Confirm password: "):
        raise SystemExit("Password is empty or does not match")
    if credentials_path.exists():
        with credentials_path.open(encoding="utf-8") as file:
            teachers = json.load(file)
        if not isinstance(teachers, dict):
            raise SystemExit("Teacher credentials file must contain an object")
    else:
        teachers = {}
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    teachers[username] = f"{salt.hex()}:{digest.hex()}"
    fd = os.open(credentials_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as file:
        os.fchmod(file.fileno(), 0o600)
        json.dump(teachers, file, indent=2)
        file.write("\n")
    print(f"Credentials saved for {username}")


if __name__ == "__main__":
    main()
