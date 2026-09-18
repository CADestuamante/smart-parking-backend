import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.modules.users.models import User
from app.modules.parking import models as parking_models
from app.modules.reservations import models as reservation_models


def main() -> None:
    parser = argparse.ArgumentParser(description="Reset a user's password safely")
    parser.add_argument("email")
    args = parser.parse_args()

    password = getpass.getpass("New password: ")
    confirmation = getpass.getpass("Confirm password: ")
    if len(password) < 6:
        raise SystemExit("Password must contain at least 6 characters")
    if password != confirmation:
        raise SystemExit("Passwords do not match")

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == args.email).first()
        if user is None:
            raise SystemExit("User not found")
        user.hashed_password = hash_password(password)
        db.commit()
        print("Password reset successfully")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
