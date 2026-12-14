"""Reset a user's password by studentId using the application's password hash."""

import argparse
import getpass
import os
import re
import sqlite3
from pathlib import Path

from dotenv import load_dotenv
from passlib.context import CryptContext


PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

PASSWORD_CONTEXT = CryptContext(schemes=["sha256_crypt"], deprecated="auto")
PASSWORD_PATTERN = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)[^\s]{6,10}$")


def main() -> int:
    parser = argparse.ArgumentParser(description="Reset a user's password by studentId.")
    parser.add_argument("--student-id", help="Account studentId; prompted when omitted")
    args = parser.parse_args()
    student_id = (args.student_id or input("Enter studentId to reset: ")).strip()
    if not student_id:
        print("studentId cannot be empty.")
        return 1

    database_path = Path(os.getenv("DB_PATH", str(Path(__file__).with_name("dorm.db"))))
    if not database_path.is_file():
        print(f"Database file does not exist: {database_path}")
        return 1

    try:
        with sqlite3.connect(database_path, timeout=10.0) as connection:
            connection.row_factory = sqlite3.Row
            users = connection.execute(
                "SELECT id, name FROM users WHERE studentId = ?",
                (student_id,),
            ).fetchall()
    except sqlite3.Error as error:
        print(f"Database error: {error}")
        return 1

    if len(users) != 1:
        print(f"Expected one account for studentId={student_id}; found {len(users)}. No changes made.")
        return 1

    user = users[0]
    print(f"Account found: {user['name']} (studentId={student_id})")
    if input("Confirm password reset for this account? [y/N]: ").strip().lower() not in {"y", "yes"}:
        print("Password reset cancelled.")
        return 0

    password = getpass.getpass("New password (6-10 chars, upper/lowercase and number): ")
    confirmation = getpass.getpass("Confirm new password: ")
    if not PASSWORD_PATTERN.fullmatch(password):
        print("Password must be 6-10 characters and include uppercase, lowercase, and a number; spaces are not allowed.")
        return 1
    if password != confirmation:
        print("The passwords do not match.")
        return 1

    try:
        with sqlite3.connect(database_path, timeout=10.0) as connection:
            hashed_password = PASSWORD_CONTEXT.hash(password)
            result = connection.execute(
                "UPDATE users SET password = ? WHERE id = ?",
                (hashed_password, user["id"]),
            )
            if result.rowcount != 1:
                print("Account changed or was removed before the update. No password was reset.")
                return 1

        print(f"Password reset successfully for {user['name']} (studentId={student_id}).")
        return 0
    except sqlite3.Error as error:
        print(f"Database error: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
