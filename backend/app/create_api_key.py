import sys

from app import models  # noqa: F401
from app.database import Base, SessionLocal, engine
from app.models import ApiKey
from app.security import generate_api_key, hash_api_key


def main():
    if len(sys.argv) != 2:
        print('Usage: python -m app.create_api_key "<name>"')
        sys.exit(1)

    Base.metadata.create_all(bind=engine)
    raw_key = generate_api_key()

    with SessionLocal() as db:
        db.add(ApiKey(name=sys.argv[1], key_hash=hash_api_key(raw_key)))
        db.commit()

    print(f"API key for '{sys.argv[1]}':")
    print(raw_key)
    print("Save it now. It cannot be shown again.")


if __name__ == "__main__":
    main()