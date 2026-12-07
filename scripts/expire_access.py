from app.db.session import SessionLocal
from app.services.expiration_service import ExpirationService


def main() -> None:
    with SessionLocal() as session:
        count = ExpirationService(session).expire_due()
    print(f"Expired grants: {count}")


if __name__ == "__main__":
    main()
