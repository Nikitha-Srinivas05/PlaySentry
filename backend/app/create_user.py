import getpass
import sys

from app import models  # noqa: F401
from app.auth import hash_password
from app.database import Base, SessionLocal, engine
from app.models import User


def main():
    if len(sys.argv) != 3 or sys.argv[2] not in ("admin", "analyst"):
        print("Usage: python -m app.create_user <username> <admin|analyst>")
        sys.exit(1)

    username, role = sys.argv[1], sys.argv[2]
    password = getpass.getpass("Password (8-72 characters): ")
    if len(password) < 8 or len(password.encode()) > 72:
        print("Password must be 8-72 characters.")
        sys.exit(1)
    if password != getpass.getpass("Repeat password: "):
        print("Passwords do not match.")
        sys.exit(1)

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if db.query(User).filter_by(username=username).first():
            print(f"User '{username}' already exists.")
            sys.exit(1)
        db.add(User(username=username, password_hash=hash_password(password), role=role))
        db.commit()

    print(f"Created {role} '{username}'.")


if __name__ == "__main__":
    main()